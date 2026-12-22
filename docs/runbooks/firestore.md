# Google Firestore

## 1. Install

```
pip install "privacyhawk[firestore]"
```

## 2. Make a read-only account

Give PrivacyHawk its own account that can only read. It never writes, and the reader also opens a read-only session where the database supports one.

```
Grant roles/datastore.viewer to the service account.
```

## 3. Scan

```
privacyhawk scan "firestore://my-project?collections=users,orders"
```

## Notes

- Tested on the Firestore emulator

If something fails, see [troubleshooting](../troubleshooting.md).
