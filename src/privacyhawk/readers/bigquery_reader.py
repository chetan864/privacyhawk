"""Google BigQuery.  bigquery://project/dataset  (or bigquery://project for every dataset).

Reads rows with the table-read API (tabledata.list), not with queries, so a scan bills no query bytes.
Views have no stored rows to read that way; they are listed as skipped rather than queried.
Nested RECORD and REPEATED fields are flattened into dotted columns.
Credentials: Google application default credentials. ?endpoint= points at a BigQuery emulator.
(pip install privacyhawk[bigquery])"""
from ..model import Table
from ._util import Url, docs_to_table, scheme_of


class BigQueryReader:
    name = "bigquery"
    priority = 10

    def can_open(self, target):
        return scheme_of(target) == "bigquery"

    def _client(self, url):
        try:
            from google.cloud import bigquery
        except ImportError as e:
            raise RuntimeError("this reader needs google-cloud-bigquery: pip install privacyhawk[bigquery]") from e
        kw = {"project": url.host}
        if url.param("endpoint"):
            from google.api_core.client_options import ClientOptions
            from google.auth.credentials import AnonymousCredentials
            kw.update(client_options=ClientOptions(api_endpoint=url.param("endpoint")),
                      credentials=AnonymousCredentials())
        if url.param("location"):
            kw["location"] = url.param("location")
        return bigquery.Client(**kw)

    def open(self, target, open_any=None):
        url = Url(target)
        if not url.host:
            raise ValueError("BigQuery targets look like bigquery://project/dataset")
        client = self._client(url)
        datasets = [url.path] if url.path else [d.dataset_id for d in client.list_datasets()]
        label = f"bigquery://{url.host}"
        tables = []
        for ds in datasets:
            for t in client.list_tables(f"{url.host}.{ds}"):
                name = f"{ds}.{t.table_id}"
                if (t.table_type or "TABLE") not in ("TABLE", "EXTERNAL", "SNAPSHOT"):
                    tables.append(Table(label, name, [], lambda limit: iter(()),
                                        f"skipped: a {t.table_type.lower()} has no stored rows to read without a "
                                        "billed query; scan its source tables instead"))
                    continue
                ref = t.reference

                def docs(limit, ref=ref):
                    for r in client.list_rows(ref, max_results=limit):
                        yield dict(r.items())

                tbl = docs_to_table(label, name, docs)

                def query(sql):   # a billed query: used only when you turn on [scale] pushdown
                    return [tuple(r.values()) for r in client.query(sql).result()]

                tbl.meta = {"dialect": "bigquery", "query": query, "relation": f"`{url.host}.{name}`",
                            "quote": ("`", "`")}
                tables.append(tbl)
        return tables
