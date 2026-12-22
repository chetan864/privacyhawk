# Apache Cassandra, ScyllaDB, Amazon Keyspaces

## 1. Install

```
pip install "privacyhawk[cassandra]"
```

## 2. Make a read-only account

Give PrivacyHawk its own account that can only read. It never writes, and the reader also opens a read-only session where the database supports one.

```
CREATE ROLE privacyhawk WITH PASSWORD = '...' AND LOGIN = true;
GRANT SELECT ON KEYSPACE app TO privacyhawk;
```

## 3. Scan

```
privacyhawk scan "cassandra://privacyhawk@10.0.0.5:9042/app"
```

If something fails, see [troubleshooting](../troubleshooting.md).
