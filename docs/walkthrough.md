# Walkthrough: your first scan

PrivacyHawk finds personal data in your files, databases and cloud stores, maps it to the laws you pick, and
suggests a fix for each finding. It only reads. It suggests and never enforces: nothing changes unless you
choose to apply a fix.

## 1. Install

```
pip install privacyhawk
```

Add the extra for each kind of source you have, for example `pip install "privacyhawk[postgres,excel]"`, or
`pip install "privacyhawk[all]"` for everything. The [runbooks](runbooks/index.md) list the extra for each source.

## 2. Try it on made-up data

```
privacyhawk demo
```

This makes invented sample data, scans it, and writes a report to `privacyhawk-demo-report/`. Open
`report.html` in your browser.

## 3. Use the app, or the command line

**The app (no command line needed):**

```
privacyhawk app
```

It opens in your browser and runs on your computer only. It walks you through five steps: where your data is,
a read-only connection test, which laws to check, the scan, and what to do next.

**The command line:**

```
privacyhawk scan /data/exports postgresql://reader@db.internal:5432/crm --region both
```

Give as many sources as you like. Each [runbook](runbooks/index.md) shows the address format and how to make a
read-only account.

## 4. Pick the laws: Local, Global or Both

| Switch | What it checks |
|---|---|
| `--region local` | India: DPDP Act 2023 and DPDP Rules 2025 (Aadhaar, PAN, UPI, Indian mobile, voter ID, passport, GSTIN, IFSC) |
| `--region global` | EU GDPR, US, UK GDPR and Singapore PDPA (SSN, NI number, NHS number, IBAN, NRIC, cards, international phones) |
| `--region both` | Both of the above (the default) |

Choose which global laws with `--global-packs eu,us,uk,sg`.

## 5. Read the report

The report folder holds:

| File | What it is |
|---|---|
| `report.html` | The data map: an at-a-glance summary in red, amber and green, then every column that holds personal data, with masked examples, the laws it falls under and a suggested fix |
| `summary.html` | One page for leaders: risk score, what it means, the top five suggested fixes and the DPDP timeline. Print it to make a PDF |
| `data-map.csv`, `report.json` | The same map for spreadsheets and other tools |
| `fix-scripts/` | A review-only SQL and PySpark script for each suggested fix. PrivacyHawk never runs them |
| `past-keep-until.csv` | Rows past a keep-until date you set (PrivacyHawk deletes nothing) |
| `dashboard.html`, `data-flows.csv` | Pro: the triage dashboard and where each identifier travels |

**Reading a finding.** Each row says where (table and column), what (for example "Aadhaar number"), how it was
found (by its values with a check digit, inside free text, by the column's name, or by your own rule), masked
examples, and a suggested fix with its reason. Mark each one Right or Not right; your marks stay on your
computer.

**The risk score** (0 to 100) shows its working under the summary. It's a guide to what to fix first, not a
rating.

## 6. Tell PrivacyHawk what it can't see

Run `privacyhawk init` to write a starter `privacyhawk.toml`, then add:

- `[[columns]]` to mark a column it can't recognise (for example phone numbers glued to text)
- `[[skip]]` to leave a column out
- `[[retention]]` to list rows older than a keep-until date

Scan with `-c privacyhawk.toml`.

## 7. Next steps

- Fix what the report suggests: review each script in `fix-scripts/`, test it on a copy, and run it yourself.
  The [fix guide](fixes.md) explains each fix and the law behind it.
- Scan regularly. With Pro, `--compare-to` shows what changed since last time, and `privacyhawk schedule`
  prints a cron or Task Scheduler line for you to add.
- If something goes wrong, see [troubleshooting](troubleshooting.md).

PrivacyHawk supports your compliance work. It is not legal advice.
