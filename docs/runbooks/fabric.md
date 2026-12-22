# Azure Synapse SQL and Microsoft Fabric warehouse

## 1. Install

```
pip install "privacyhawk[fabric]"
```

## 2. Make a read-only account

Signs in with Microsoft Entra (ActiveDirectoryDefault: your az login, a managed identity or environment variables) and opens the connection with ApplicationIntent=ReadOnly.

```
Give the Entra user or service principal the Viewer role on the workspace, or db_datareader on the database.
```

## 3. Scan

```
privacyhawk scan "fabric://xyz.datawarehouse.fabric.microsoft.com/Sales"
```

## Notes

- Needs Microsoft ODBC Driver 18 for SQL Server installed
- Use synapse://host/db for Synapse; ?authentication=ActiveDirectoryInteractive to sign in in a browser
- Tested: the T-SQL on SQL Server 2022 and the connection string; Entra sign-in itself not yet tested

If something fails, see [troubleshooting](../troubleshooting.md).
