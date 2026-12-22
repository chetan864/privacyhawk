# Snowflake

## 1. Install

```
pip install "privacyhawk[snowflake]"
```

## 2. Make a read-only account

Give PrivacyHawk its own account that can only read. It never writes, and the reader also opens a read-only session where the database supports one.

```
CREATE ROLE privacyhawk_ro;
GRANT USAGE ON WAREHOUSE read_wh TO ROLE privacyhawk_ro;
GRANT USAGE ON DATABASE sales TO ROLE privacyhawk_ro;
GRANT USAGE ON ALL SCHEMAS IN DATABASE sales TO ROLE privacyhawk_ro;
GRANT SELECT ON ALL TABLES IN DATABASE sales TO ROLE privacyhawk_ro;
GRANT IMPORTED PRIVILEGES ON DATABASE snowflake TO ROLE privacyhawk_ro;  -- only for Pro lineage
```

## 3. Scan

```
privacyhawk scan "snowflake://PRIVACYHAWK@xy12345.ap-south-1.aws/SALES?warehouse=READ_WH&role=PRIVACYHAWK_RO"
```

## Notes

- Password in SNOWFLAKE_PASSWORD, or ?authenticator=externalbrowser
- Pro lineage: --lineage snowflake-lineage://user@account?warehouse=WH reads ACCESS_HISTORY (Enterprise edition) and OBJECT_DEPENDENCIES
- Tested on fakesnow; not yet on a live account

If something fails, see [troubleshooting](../troubleshooting.md).
