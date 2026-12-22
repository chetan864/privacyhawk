# Troubleshooting

Each problem, what it usually means, and how to fix it. PrivacyHawk never prints passwords: error messages
show the source with the user name and password removed.

## "this reader needs X: pip install privacyhawk[extra]"

The driver for that source isn't installed. Run the command the message gives, for example
`pip install "privacyhawk[snowflake]"`. For Synapse and Fabric you also need Microsoft's ODBC Driver 18 for SQL
Server on the machine.

## "no reader can open ..."

The address isn't in a form PrivacyHawk knows. Check the scheme at the start (`postgresql://`, `mysql://`,
`s3://` ...) against the [runbooks](runbooks/index.md). A file path must exist; a folder is scanned file by file.

## Sign-in fails (authentication, password, token)

- Check the user name and that the password or token is in the right place: in the address, or in the
  environment variable the runbook names (`SNOWFLAKE_PASSWORD`, `DATABRICKS_TOKEN`, `MSSQL_PASSWORD`...).
- A password with `@`, `:` or `/` in it must be URL-encoded in the address (`@` is `%40`). Better: use the
  environment variable.
- Cloud stores use your normal cloud sign-in: `aws configure` or a role for S3, `az login` for Azure,
  `gcloud auth application-default login` for Google.

## Network: timeout, connection refused, host not found

- Run PrivacyHawk from a machine that can reach the database (a jump host or the same network).
- Check the port and any firewall or security group. Managed databases often need your IP on an allow list.
- For SSL errors on MySQL add `?ssl_ca=/path/to/ca.pem`; for Oracle Autonomous add `?config_dir=/path/to/wallet`.

## "could not read: permission denied" on some tables

The account can see the table but not read it. Grant SELECT (see the runbook), or leave it: the report lists
every table it could not read under "Could not scan", so the map is honest about its gaps.

## Large tables are slow

PrivacyHawk reads the first `sample_rows` rows of each table (1,000 by default) to recognise columns, so table
size matters little. What can be slow:

- Keep-until checks read every row of the tables you name. Narrow the rule to the tables that need it.
- Cloud folders: limit with `?max_files=200&sample_mb=16`. Add `?full=1` only when you need every byte.
- Pro value matching reads up to `match_rows` rows (10,000 by default); lower it with `--match-rows`.

## A finding looks wrong (false positive)

- Numbers that happen to pass a check digit: if most values in a column only look like Aadhaar or a card and
  few pass the check, PrivacyHawk drops the column already. If one still slips through, add a `[[skip]]` rule.
- Mark it Not right in the report or the app so we can improve the detector (feedback stays on your machine
  unless you choose to send it).

## Something wasn't found (false negative)

- Values glued to other text (for example `ref9876543210`) can't be seen by a pattern. Add a `[[columns]]`
  rule with `treat_as`.
- A column flagged "by column name" was recognised only by its name: check what it holds.
- Only the first rows are sampled. If personal data appears only deep in a table, raise `sample_rows`.

## Dates in keep-until checks aren't read

Add `date_format = "%d/%m/%Y"` (or your format) at the top of `privacyhawk.toml`. The report counts the dates it
could not read.

## Pro or Enterprise doesn't switch on

Run `privacyhawk licence show`. It says why: no key, a key that isn't valid, or one that has expired. Add a key
with `privacyhawk licence add KEY`.

## The app says "Open PrivacyHawk from the link it printed"

The app only answers pages opened with the secret link it prints when it starts. Use that link, or start it
again with `privacyhawk app`.
