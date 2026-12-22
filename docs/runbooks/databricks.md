# Databricks SQL warehouse and Unity Catalog

## 1. Install

```
pip install "privacyhawk[databricks]"
```

## 2. Make a read-only account

Use a personal access token or service principal token with only these grants, in DATABRICKS_TOKEN.

```
GRANT USE CATALOG ON CATALOG main TO `privacyhawk`;
GRANT USE SCHEMA ON CATALOG main TO `privacyhawk`;
GRANT SELECT ON CATALOG main TO `privacyhawk`;
-- Pro lineage: GRANT SELECT ON system.access.table_lineage and column_lineage
```

## 3. Scan

```
privacyhawk scan "databricks://adb-123.azuredatabricks.net/sql/1.0/warehouses/abc123?catalog=main"
```

## Notes

- Pro lineage: --lineage unity://host/sql/1.0/warehouses/ID?days=30
- Tested with a recording stand-in; not yet on a live workspace

If something fails, see [troubleshooting](../troubleshooting.md).
