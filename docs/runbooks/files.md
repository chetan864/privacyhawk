# Files and folders (CSV, Excel, JSON, Parquet, SQLite)

## 1. Install

```
pip install privacyhawk
```

## 2. Make a read-only account

Run PrivacyHawk as a user that can read the folder. Nothing is written beside your files.

## 3. Scan

```
privacyhawk scan "/data/exports"
```

Also accepted: `customers.xlsx`

## Notes

- `excel` and `parquet` extras for those formats
- Hidden files and folders (starting with a dot) are skipped

If something fails, see [troubleshooting](../troubleshooting.md).
