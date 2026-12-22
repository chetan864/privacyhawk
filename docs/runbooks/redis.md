# Redis, Valkey, ElastiCache

## 1. Install

```
pip install "privacyhawk[redis]"
```

## 2. Make a read-only account

Give PrivacyHawk its own account that can only read. It never writes, and the reader also opens a read-only session where the database supports one.

```
ACL SETUSER privacyhawk on >... ~* +@read -@write
```

## 3. Scan

```
privacyhawk scan "redis://privacyhawk@cache.internal:6379/0"
```

## Notes

- Samples keys with SCAN; never runs KEYS *

If something fails, see [troubleshooting](../troubleshooting.md).
