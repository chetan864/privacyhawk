# Elasticsearch and OpenSearch

## 1. Install

```
pip install privacyhawk
```

## 2. Make a read-only account

Give PrivacyHawk its own account that can only read. It never writes, and the reader also opens a read-only session where the database supports one.

```
A role with read and view_index_metadata on the indices to scan.
```

## 3. Scan

```
privacyhawk scan "elasticsearch://privacyhawk@es.internal:9200/customers-*"
```

## Notes

- Plain REST, works with Elasticsearch 7-9 and OpenSearch

If something fails, see [troubleshooting](../troubleshooting.md).
