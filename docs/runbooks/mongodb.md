# MongoDB, Atlas, DocumentDB, Cosmos DB for MongoDB

## 1. Install

```
pip install "privacyhawk[mongodb]"
```

## 2. Make a read-only account

Give PrivacyHawk its own account that can only read. It never writes, and the reader also opens a read-only session where the database supports one.

```
db.createUser({user: 'privacyhawk', pwd: '...', roles: [{role: 'read', db: 'app'}]})
```

## 3. Scan

```
privacyhawk scan "mongodb+srv://privacyhawk@cluster0.abcd.mongodb.net/app"
```

## Notes

- Nested fields are flattened (customer.address.city)

If something fails, see [troubleshooting](../troubleshooting.md).
