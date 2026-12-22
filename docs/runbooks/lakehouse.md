# Delta Lake and Spark tables (Hive, Unity, Glue catalogs)

## 1. Install

```
pip install "privacyhawk[delta,spark]"
```

## 2. Make a read-only account

Give PrivacyHawk its own account that can only read. It never writes, and the reader also opens a read-only session where the database supports one.

```
Read access to the table's storage, or SELECT in the catalog.
```

## 3. Scan

```
privacyhawk scan "delta:/lake/customers"
```

Also accepted: `spark:crm.customers`

## Notes

- Spark: runs in your Spark session; no data is written

If something fails, see [troubleshooting](../troubleshooting.md).
