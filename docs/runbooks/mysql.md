# MySQL, MariaDB (and RDS/Aurora MySQL, Azure, Cloud SQL, TiDB)

## 1. Install

```
pip install "privacyhawk[mysql]"
```

## 2. Make a read-only account

Give PrivacyHawk its own account that can only read. It never writes, and the reader also opens a read-only session where the database supports one.

```
CREATE USER 'privacyhawk'@'%' IDENTIFIED BY '...';
GRANT SELECT, SHOW VIEW ON crm.* TO 'privacyhawk'@'%';
```

## 3. Scan

```
privacyhawk scan "mysql://privacyhawk@db.internal:3306/crm"
```

## Notes

- Password: in the address or MYSQL_PASSWORD
- TLS: ?ssl_ca=/path/ca.pem
- Pro lineage: --lineage with the same URL (needs MySQL 8.0.13+)

If something fails, see [troubleshooting](../troubleshooting.md).
