# Oracle Database, RDS for Oracle, Autonomous Database

## 1. Install

```
pip install "privacyhawk[oracle]"
```

## 2. Make a read-only account

Give PrivacyHawk its own account that can only read. It never writes, and the reader also opens a read-only session where the database supports one.

```
CREATE USER privacyhawk IDENTIFIED BY "...";
GRANT CREATE SESSION TO privacyhawk;
GRANT SELECT ANY TABLE TO privacyhawk;  -- or SELECT on each schema's tables
```

## 3. Scan

```
privacyhawk scan "oracle://privacyhawk@db.internal:1521/ORCLPDB1"
```

## Notes

- Autonomous Database: add ?config_dir=/path/to/wallet
- Thin mode: no Oracle client needed

If something fails, see [troubleshooting](../troubleshooting.md).
