# Azure Blob Storage and ADLS Gen2

## 1. Install

```
pip install "privacyhawk[azure]"
```

## 2. Make a read-only account

Signs in with DefaultAzureCredential (az login, managed identity).

```
Assign Storage Blob Data Reader on the container.
```

## 3. Scan

```
privacyhawk scan "az://account/container/prefix"
```

Also accepted: `abfss://container@account.dfs.core.windows.net/prefix`

If something fails, see [troubleshooting](../troubleshooting.md).
