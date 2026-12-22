# Google BigQuery

## 1. Install

```
pip install "privacyhawk[bigquery]"
```

## 2. Make a read-only account

Reads tables with tabledata.list, which BigQuery doesn't bill as a query. Views are skipped (reading them would run a query).

```
Grant the service account roles/bigquery.dataViewer on the dataset (and roles/bigquery.readSessionUser is not needed).
```

## 3. Scan

```
privacyhawk scan "bigquery://my-project/crm_dataset"
```

## Notes

- Sign-in: gcloud auth application-default login, or GOOGLE_APPLICATION_CREDENTIALS
- Pro lineage: --lineage bigquery-lineage://project?region=asia-south1 runs one small billed query on INFORMATION_SCHEMA.JOBS (needs roles/bigquery.resourceViewer)
- Tested with the real client against BigQuery's documented responses

If something fails, see [troubleshooting](../troubleshooting.md).
