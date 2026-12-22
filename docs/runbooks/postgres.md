# PostgreSQL (and RDS, Aurora, Azure, Cloud SQL, AlloyDB, Supabase, Neon)

## 1. Install

```
pip install "privacyhawk[postgres]"
```

## 2. Make a read-only account

Give PrivacyHawk its own account that can only read. It never writes, and the reader also opens a read-only session where the database supports one.

```
CREATE ROLE privacyhawk LOGIN PASSWORD '...';
GRANT CONNECT ON DATABASE crm TO privacyhawk;
GRANT USAGE ON SCHEMA public TO privacyhawk;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO privacyhawk;
ALTER ROLE privacyhawk SET default_transaction_read_only = on;
```

## 3. Scan

```
privacyhawk scan "postgresql://privacyhawk@db.internal:5432/crm?sslmode=require"
```

## Notes

- Password: in the address, or a ~/.pgpass file
- Pro lineage: add the same URL with --lineage to read views and foreign keys

If something fails, see [troubleshooting](../troubleshooting.md).
