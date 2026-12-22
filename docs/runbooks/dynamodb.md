# Amazon DynamoDB

## 1. Install

```
pip install "privacyhawk[dynamodb]"
```

## 2. Make a read-only account

Use an IAM role or user with only these read actions.

```
IAM: dynamodb:ListTables, dynamodb:DescribeTable, dynamodb:Scan (on the tables to scan)
```

## 3. Scan

```
privacyhawk scan "dynamodb://ap-south-1"
```

## Notes

- Reads a limited Scan per table

If something fails, see [troubleshooting](../troubleshooting.md).
