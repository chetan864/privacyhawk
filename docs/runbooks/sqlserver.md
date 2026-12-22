# SQL Server, Azure SQL Database and Managed Instance, RDS for SQL Server

## 1. Install

```
pip install "privacyhawk[sqlserver]"
```

## 2. Make a read-only account

Give PrivacyHawk its own account that can only read. It never writes, and the reader also opens a read-only session where the database supports one.

```
CREATE LOGIN privacyhawk WITH PASSWORD = '...';
USE crm; CREATE USER privacyhawk FOR LOGIN privacyhawk;
ALTER ROLE db_datareader ADD MEMBER privacyhawk;
GRANT VIEW DEFINITION TO privacyhawk;  -- for Pro lineage of views
```

## 3. Scan

```
privacyhawk scan "sqlserver://privacyhawk@db.internal:1433/crm"
```

## Notes

- Password: in the address or MSSQL_PASSWORD

If something fails, see [troubleshooting](../troubleshooting.md).
