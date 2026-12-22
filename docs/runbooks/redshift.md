# Amazon Redshift

## 1. Install

```
pip install "privacyhawk[redshift]"
```

## 2. Make a read-only account

Give PrivacyHawk its own account that can only read. It never writes, and the reader also opens a read-only session where the database supports one.

```
CREATE USER privacyhawk PASSWORD '...';
GRANT USAGE ON SCHEMA public TO privacyhawk;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO privacyhawk;
```

## 3. Scan

```
privacyhawk scan "redshift://privacyhawk@cluster.abc.ap-south-1.redshift.amazonaws.com:5439/dev"
```

## Notes

- Tested through the Postgres protocol, not on Redshift itself

If something fails, see [troubleshooting](../troubleshooting.md).
