# Google Cloud Storage

## 1. Install

```
pip install "privacyhawk[gcs]"
```

## 2. Make a read-only account

Uses your Google sign-in.

```
Grant roles/storage.objectViewer on the bucket.
```

## 3. Scan

```
privacyhawk scan "gs://bucket/prefix"
```

If something fails, see [troubleshooting](../troubleshooting.md).
