# Azure Cosmos DB (NoSQL API)

## 1. Install

```
pip install "privacyhawk[cosmos]"
```

## 2. Make a read-only account

Give PrivacyHawk its own account that can only read. It never writes, and the reader also opens a read-only session where the database supports one.

```
Use a read-only key or the Cosmos DB Built-in Data Reader role.
```

## 3. Scan

```
privacyhawk scan "cosmos://account.documents.azure.com/appdb"
```

If something fails, see [troubleshooting](../troubleshooting.md).
