"""Cloud object storage. Lists data files under a bucket prefix, downloads a sample of each into a private
temp folder (deleted when PrivacyHawk exits) and hands it to the file readers, so every file type a reader
supports works here too. Read-only: only list and get calls are made.

  s3://bucket/prefix                Amazon S3. S3-compatible stores with ?endpoint=https://...: Cloudflare R2,
                                    Oracle Cloud Object Storage, MinIO, Wasabi, DigitalOcean Spaces, Backblaze B2,
                                    IBM Cloud Object Storage, Linode, and Indian clouds that offer S3-compatible
                                    storage. Credentials from the usual AWS chain.     (privacyhawk[s3])
  az://account/container/prefix     Azure Blob Storage and ADLS Gen2 (abfss://container@account.dfs.core.windows.net/
                                    prefix works too). AZURE_STORAGE_CONNECTION_STRING, or Microsoft Entra sign-in.
                                                                                     (privacyhawk[azure])
  gs://bucket/prefix                Google Cloud Storage. Application default credentials.  (privacyhawk[gcs])

Options: ?max_files=200 (files per target), ?sample_mb=16 (bytes read from CSV/JSONL files; Parquet and Excel
are read whole up to ?max_mb=200), ?full=1 to read text files whole (for exact keep-until counts).
"""
import os
from pathlib import Path

from ._util import DATA_EXTS, TEXT_EXTS, Url, scheme_of, scratch_dir


def _need(module, extra):
    try:
        return __import__(module, fromlist=["_"])
    except ImportError as e:
        raise RuntimeError(f"this reader needs {module}: pip install privacyhawk[{extra}]") from e


class _ObjectStore:
    priority = 10
    schemes: tuple[str, ...] = ()

    def can_open(self, target):
        return scheme_of(target) in self.schemes

    # subclass: list(url) -> iterable of (key, size); fetch(url, key, max_bytes) -> bytes; label(url, key)
    def open(self, target, open_any):
        url = self.parse(target)
        max_files = int(url.param("max_files", "200"))
        sample = int(float(url.param("sample_mb", "16")) * 1024 * 1024)
        max_bytes = int(float(url.param("max_mb", "200")) * 1024 * 1024)
        full = url.param("full") in ("1", "true", "yes")
        tables, n = [], 0
        folder = Path(scratch_dir())
        for key, size in self.list(url):
            low = key.lower()
            if not low.endswith(DATA_EXTS) or "/_delta_log/" in low or low.rsplit("/", 1)[-1].startswith("."):
                continue
            if n >= max_files:
                break
            n += 1
            text = low.endswith(TEXT_EXTS)
            if not text and size and size > max_bytes:
                continue
            data = self.fetch(url, key, None if (full or not text) else sample)
            local = folder / f"{n:05d}{Path(low).suffix}"
            local.write_bytes(data)
            os.chmod(local, 0o600)
            for t in open_any(str(local), quiet=True):
                t.source = self.label(url, key)
                tables.append(t)
        return tables


class S3Reader(_ObjectStore):
    name = "s3"
    schemes = ("s3", "s3a")

    def parse(self, target):
        url = Url(target)
        url.bucket, url.prefix = url.host, url.path
        return url

    def _client(self, url):
        boto3 = _need("boto3", "s3")
        kw = {}
        if url.param("endpoint"):
            kw["endpoint_url"] = url.param("endpoint")
        if url.param("region"):
            kw["region_name"] = url.param("region")
        return boto3.client("s3", **kw)

    def list(self, url):
        c = self._client(url)
        url._c = c
        for page in c.get_paginator("list_objects_v2").paginate(Bucket=url.bucket, Prefix=url.prefix):
            for o in page.get("Contents", []):
                yield o["Key"], o.get("Size", 0)

    def fetch(self, url, key, max_bytes):
        kw = {"Range": f"bytes=0-{max_bytes - 1}"} if max_bytes else {}
        return url._c.get_object(Bucket=url.bucket, Key=key, **kw)["Body"].read()

    def label(self, url, key):
        return f"s3://{url.bucket}/{key}"


class AzureBlobReader(_ObjectStore):
    name = "azure_blob"
    schemes = ("az", "azure", "abfs", "abfss", "wasb", "wasbs")

    def parse(self, target):
        url = Url(target)
        if url.scheme in ("abfs", "abfss", "wasb", "wasbs"):
            # abfss://container@account.dfs.core.windows.net/prefix
            url.container = url.user
            url.account = (url.host or "").split(".")[0]
            url.prefix = url.path
        else:
            url.account = url.host
            url.container, _, url.prefix = url.path.partition("/")
        return url

    def _client(self, url):
        blob = _need("azure.storage.blob", "azure")
        conn = os.environ.get("AZURE_STORAGE_CONNECTION_STRING")
        if conn:
            svc = blob.BlobServiceClient.from_connection_string(conn)
        else:
            endpoint = url.param("endpoint", f"https://{url.account}.blob.core.windows.net")
            cred = os.environ.get("AZURE_STORAGE_KEY")
            if not cred:
                cred = _need("azure.identity", "azure").DefaultAzureCredential()
            svc = blob.BlobServiceClient(account_url=endpoint, credential=cred)
        return svc.get_container_client(url.container)

    def list(self, url):
        c = self._client(url)
        url._c = c
        for b in c.list_blobs(name_starts_with=url.prefix or None):
            yield b.name, b.size

    def fetch(self, url, key, max_bytes):
        return url._c.download_blob(key, offset=0, length=max_bytes).readall() if max_bytes else \
            url._c.download_blob(key).readall()

    def label(self, url, key):
        return f"az://{url.account}/{url.container}/{key}"


class GcsReader(_ObjectStore):
    name = "gcs"
    schemes = ("gs", "gcs")

    def parse(self, target):
        url = Url(target)
        url.bucket, url.prefix = url.host, url.path
        return url

    def list(self, url):
        storage = _need("google.cloud.storage", "gcs")
        kw = {}
        if url.param("endpoint"):
            from google.auth.credentials import AnonymousCredentials
            kw = {"client_options": {"api_endpoint": url.param("endpoint")}, "credentials": AnonymousCredentials(),
                  "project": url.param("project", "test")}
        c = storage.Client(**kw)
        url._b = c.bucket(url.bucket)
        for b in c.list_blobs(url.bucket, prefix=url.prefix or None):
            yield b.name, b.size

    def fetch(self, url, key, max_bytes):
        blob = url._b.blob(key)
        return blob.download_as_bytes(start=0, end=max_bytes - 1) if max_bytes else blob.download_as_bytes()

    def label(self, url, key):
        return f"gs://{url.bucket}/{key}"
