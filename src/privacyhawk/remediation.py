"""Suggested fixes. Every finding gets a recommended fix, the reason under the laws switched on, and a
script to review. PrivacyHawk suggests and never enforces: it does not run these scripts. A fix is applied
only if the customer chooses to, by running the script themselves or by opting in to the Enterprise
one-click fix (preview, named approver, backup, undo).

The reasons cite the law; they are guidance to help a compliance team, not legal advice."""
from __future__ import annotations

import re

from .model import ScanResult

DOCS = "https://chetan864.github.io/privacyhawk/docs/fixes.html"

# What to do, by kind of data. action: mask | tokenize | encrypt | minimise | consent | restrict | review
FIXES: dict[str, dict] = {
    "aadhaar": {"action": "tokenize", "keep_last": 4,
                "fix": "Replace the Aadhaar number with a token or reference ID; show at most the last 4 digits.",
                "extra": "UIDAI's Aadhaar rules expect numbers to be masked or kept in an Aadhaar Data Vault."},
    "pan": {"action": "mask", "keep_last": 4, "fix": "Mask PAN to the last 4 characters wherever the full number "
            "isn't needed; restrict who can read the full value."},
    "phone_in": {"action": "mask", "keep_last": 3, "fix": "Mask the mobile number outside the teams that call "
                 "customers; drop it from analytics and exports that don't need it."},
    "phone_intl": {"action": "mask", "keep_last": 3, "fix": "Mask the phone number outside the teams that need it."},
    "phone_us": {"action": "mask", "keep_last": 3, "fix": "Mask the phone number outside the teams that need it."},
    "email": {"action": "mask", "keep_last": 0, "fix": "Mask the email (first letter and domain only) in analytics "
              "and exports; keep the full address only where you contact people."},
    "upi": {"action": "mask", "keep_last": 0, "fix": "Mask the UPI ID; keep it only where payments need it."},
    "gstin": {"action": "restrict", "keep_last": 4, "fix": "Treat as personal when the business is a sole proprietor "
              "(the GSTIN contains their PAN); restrict access."},
    "voter_id": {"action": "tokenize", "keep_last": 3, "fix": "Replace the voter ID with a token; you rarely need "
                 "the number after verification."},
    "passport_in": {"action": "tokenize", "keep_last": 3, "fix": "Replace the passport number with a token after "
                    "verification; keep the original only in the KYC store."},
    "passport": {"action": "tokenize", "keep_last": 3, "fix": "Replace the passport number with a token after "
                 "verification."},
    "card": {"action": "tokenize", "keep_last": 4, "fix": "Never store full card numbers outside your payment "
             "provider: replace with the provider's token and keep the last 4 digits.",
             "extra": "PCI DSS and RBI's card tokenisation rules also apply."},
    "iban": {"action": "encrypt", "keep_last": 4, "fix": "Encrypt the account number at rest and mask it to the "
             "last 4 in screens and exports."},
    "account_number": {"action": "encrypt", "keep_last": 4, "fix": "Encrypt the account number at rest and mask it "
                       "to the last 4 in screens and exports."},
    "ifsc": {"action": "review", "keep_last": 4, "fix": "Not personal alone; check that it isn't stored next to an "
             "unmasked account number."},
    "ssn": {"action": "tokenize", "keep_last": 4, "fix": "Replace the SSN with a token; keep the last 4 at most."},
    "nino": {"action": "tokenize", "keep_last": 2, "fix": "Replace the National Insurance number with a token."},
    "nhs": {"action": "encrypt", "keep_last": 3, "fix": "Encrypt NHS numbers and restrict access to care teams."},
    "nric": {"action": "mask", "keep_last": 4, "fix": "Mask the NRIC/FIN to the last 3 digits and letter, as "
             "Singapore's PDPC advises; don't use it as a customer key."},
    "person_name": {"action": "minimise", "keep_last": 0, "fix": "Keep names only where you deal with the person; "
                    "drop or pseudonymise them in analytics."},
    "dob": {"action": "minimise", "keep_last": 0, "fix": "Store an age band or year where the full date isn't "
            "needed; check for children (see the notes)."},
    "address": {"action": "minimise", "keep_last": 0, "fix": "Keep the full address only for delivery and KYC; "
                "use city or PIN code elsewhere."},
    "gender": {"action": "minimise", "keep_last": 0, "fix": "Collect only if a purpose needs it."},
    "ip_address": {"action": "minimise", "keep_last": 0, "fix": "Truncate IPs or keep device IDs for a short, set "
                   "period."},
    "location": {"action": "minimise", "keep_last": 0, "fix": "Round coordinates or keep precise location only "
                 "with consent and for a short period."},
    "health": {"action": "encrypt", "keep_last": 0, "fix": "Encrypt, restrict to named roles, and confirm consent "
               "for this purpose."},
    "abha": {"action": "tokenize", "keep_last": 4, "fix": "Replace the ABHA number with a token outside the "
             "health record system; keep the full number only where care or claims need it."},
    "abha_address": {"action": "mask", "keep_last": 0, "fix": "Mask the ABHA address in screens and exports; it "
                     "links a person to their health records."},
    "medical_record": {"action": "tokenize", "keep_last": 3, "fix": "Use a separate token for patient or record IDs "
                       "in analytics so data can't be joined back to the medical record."},
    "diagnosis_code": {"action": "encrypt", "keep_last": 0, "fix": "Diagnosis codes are health data: encrypt, "
                       "restrict to named roles, and group them into broad categories for analytics."},
    "icd10": {"action": "encrypt", "keep_last": 0, "fix": "Diagnosis codes are health data: encrypt, restrict to "
              "named roles, and group them into broad categories for analytics."},
    "health_text": {"action": "restrict", "keep_last": 0, "fix": "Move health details out of free-text notes into a "
                    "protected field, or mask the notes before they leave the care system."},
    "npi": {"action": "review", "keep_last": 3, "fix": "Provider numbers are public for businesses but personal for "
            "individual practitioners; restrict them where they sit next to patient data."},
    "belief": {"action": "consent", "keep_last": 0, "fix": "Remove unless a clear purpose and explicit consent "
               "exist."},
    "biometric": {"action": "encrypt", "keep_last": 0, "fix": "Keep templates, not raw images, encrypted and "
                  "separate; confirm consent."},
}
DEFAULT = {"action": "restrict", "keep_last": 2, "fix": "Check why this is kept; mask or restrict it if the "
           "purpose doesn't need the full value."}

WHY = {
    # (law prefix in pack.law) -> {action: reason}
    "DPDP": {
        "_": "DPDP Act 2023 s.8(5): reasonable security safeguards; DPDP Rules 2025 r.6 names masking, "
             "obfuscation, encryption and virtual tokens.",
        "minimise": "DPDP Act 2023 s.4 and s.6: process only what a lawful, stated purpose needs.",
        "consent": "DPDP Act 2023 s.6: consent must be free, specific and for a stated purpose.",
        "retention": "DPDP Act 2023 s.8(7) and DPDP Rules 2025 r.8: erase once the purpose is served.",
        "children": "DPDP Act 2023 s.9 and DPDP Rules 2025 r.10: verifiable parental consent for under-18s.",
    },
    "GDPR": {
        "_": "GDPR Art. 32: security of processing, including pseudonymisation and encryption; Art. 25: data "
             "protection by design.",
        "minimise": "GDPR Art. 5(1)(c): data minimisation.",
        "consent": "GDPR Art. 9: special categories need explicit consent or another Art. 9(2) condition.",
        "retention": "GDPR Art. 5(1)(e): storage limitation; Art. 17: right to erasure.",
        "children": "GDPR Art. 8: a parent's consent for children's online services, under 13 to 16 by country.",
    },
    "other": {
        "_": "Most privacy laws require reasonable security for personal data (for example CCPA 1798.150, "
             "UK GDPR Art. 32, Singapore PDPA s.24).",
        "minimise": "Collect and keep only what a stated purpose needs.",
        "consent": "Sensitive data generally needs explicit consent.",
        "retention": "Don't keep personal data longer than its purpose needs (for example PDPA s.25).",
        "children": "Children's data needs a parent's consent under most laws (for example COPPA in the US).",
    },
}


def _reasons(action: str, laws: list[str], notes: list[str]) -> list[str]:
    out = []
    families = []
    for law in laws:
        u = law.upper()
        fam = "DPDP" if u in ("IN",) or "DPDP" in u else "GDPR" if u in ("EU", "UK") or "GDPR" in u else "other"
        if fam not in families:
            families.append(fam)
    for fam in families or ["other"]:
        w = WHY[fam]
        out.append(w.get(action, w["_"]))
        if any("under" in n and "consent" in n for n in notes):
            out.append(w["children"])
    return list(dict.fromkeys(out))


def _ident(name: str) -> str:
    name = re.sub(r"[\x00-\x1f\x7f]", " ", name)
    return name if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*", name) else '"' + name.replace('"', '""') + '"'


def dialect(source: str) -> str:
    s = source.lower()
    for key, d in (("postgres", "postgres"), ("redshift", "postgres"), ("mysql", "mysql"), ("mariadb", "mysql"),
                   ("sqlserver", "tsql"), ("mssql", "tsql"), ("azuresql", "tsql"), ("synapse", "tsql"),
                   ("fabric", "tsql"), ("oracle", "oracle"), ("snowflake", "snowflake"), ("bigquery", "bigquery"),
                   ("databricks", "spark"), (".db", "sqlite"), (".sqlite", "sqlite")):
        if key in s:
            return d
    return "files"


def _mask_expr(col: str, keep: int, d: str) -> str:
    c = _ident(col)
    if keep <= 0:
        return {"tsql": "'XXXX'", "oracle": "'XXXX'"}.get(d, "'XXXX'")
    right = {"oracle": f"SUBSTR({c}, -{keep})", "sqlite": f"SUBSTR({c}, -{keep})",
             "bigquery": f"RIGHT({c}, {keep})"}.get(d, f"RIGHT({c}, {keep})")
    concat = {"tsql": "+", "oracle": "||", "sqlite": "||", "postgres": "||", "snowflake": "||"}.get(d)
    pad = "'XXXXXXXX'"
    return f"{pad} {concat} {right}" if concat else f"CONCAT({pad}, {right})"


def _token_expr(col: str, d: str) -> str:
    c = _ident(col)
    return {"postgres": f"encode(sha256(convert_to(:salt || {c}, 'UTF8')), 'hex')",
            "mysql": f"SHA2(CONCAT(@salt, {c}), 256)",
            "tsql": f"CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', @salt + {c}), 2)",
            "oracle": f"STANDARD_HASH(:salt || {c}, 'SHA256')",
            "snowflake": f"SHA2($salt || {c}, 256)",
            "bigquery": f"TO_HEX(SHA256(CONCAT(@salt, {c})))",
            "spark": f"sha2(concat(:salt, {c}), 256)",
            "sqlite": f"'TOKEN-' || hex(randomblob(8))"}.get(d, f"sha2(concat(:salt, {c}), 256)")


def scripts(table: str, column: str, action: str, keep: int, source: str, free_text: bool,
            pattern: str = "") -> dict:
    """Review-only SQL and PySpark for one finding. Never run by PrivacyHawk."""
    d = dialect(source)
    tbl = table.rsplit(":", 1)[-1] if ":" in table else table
    if d == "files":
        tbl = tbl.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    t, c = _ident(tbl), _ident(column)
    one = lambda s: " ".join(re.sub(r"[\x00-\x1f\x7f\u0085\u2028\u2029]", " ", s).split())  # noqa: E731  a name can't leave its comment
    head = (f"-- SUGGESTED FIX for {one(table)} . {one(column)}  ({action})\n"
            "-- PrivacyHawk never runs this. Review it, test on a copy, take a backup, then run it yourself\n"
            "-- or opt in to the Enterprise one-click fix (preview, approver, backup, undo).\n")
    if d == "files":
        sql = head + "-- This source is a file or lake table: use the PySpark script below.\n"
    elif free_text:
        sql = head + (f"-- The value sits inside free text. Find the rows first:\n"
                      f"SELECT COUNT(*) FROM {t} WHERE {c} IS NOT NULL;\n"
                      f"-- then redact with your database's regular-expression replace, for example:\n"
                      f"-- UPDATE {t} SET {c} = REGEXP_REPLACE({c}, '<pattern>', '[removed]');\n")
    elif action in ("mask", "restrict", "review"):
        sql = head + (f"-- 1. Backup\nCREATE TABLE {_ident(tbl + '_backup')} AS SELECT * FROM {t};\n"
                      f"-- 2. Mask in place (or create a masked view and restrict the base table instead).\n"
                      f"--    This replaces the whole cell. If cells also hold other words, redact only the value instead.\n"
                      f"UPDATE {t} SET {c} = {_mask_expr(column, keep, d)} WHERE {c} IS NOT NULL;\n")
    elif action in ("tokenize", "encrypt"):
        sql = head + (f"-- 1. Backup\nCREATE TABLE {_ident(tbl + '_backup')} AS SELECT * FROM {t};\n"
                      f"-- 2. Replace with a salted token (set the salt from your secrets store, never inline).\n"
                      f"--    For encryption use your platform's column encryption or KMS instead.\n"
                      f"UPDATE {t} SET {c} = {_token_expr(column, d)} WHERE {c} IS NOT NULL;\n")
    else:  # minimise / consent
        sql = head + (f"-- Check which jobs and people read this column before removing it:\n"
                      f"SELECT COUNT(*) FROM {t} WHERE {c} IS NOT NULL;\n"
                      f"-- If no purpose needs it:\n-- ALTER TABLE {t} DROP COLUMN {c};\n")
    keep_n = max(keep, 0)
    tick = "`" + column.replace("`", "``") + "`"           # inside Spark's quotes, then inside Python's
    spark_expr = (f'F.concat(F.lit("XXXXXXXX"), F.expr({f"right({tick}, {keep_n})"!r}))' if keep_n else 'F.lit("XXXX")')
    if action in ("tokenize", "encrypt"):
        spark_expr = f'F.sha2(F.concat(F.lit(salt), F.col({tick!r}).cast("string")), 256)'
    if free_text:
        spark_expr = f'F.regexp_replace(F.col({tick!r}), {pattern or "<pattern>"!r}, "[removed]")'
    pyspark = ("# SUGGESTED FIX, review only. PrivacyHawk never runs this.\n"
               "# Writes a fixed copy; swap it in yourself once checked.\n"
               "from pyspark.sql import SparkSession, functions as F\n"
               "spark = SparkSession.builder.getOrCreate()\n"
               "salt = spark.conf.get('privacy.salt', '')  # from your secrets store\n"
               f"df = spark.read.table({tbl!r})  # or spark.read.format(...).load(path)\n"
               f"df = df.withColumn({column!r}, {spark_expr})\n"
               f"df.write.mode('overwrite').saveAsTable({(tbl + '_fixed')!r})\n")
    return {"dialect": d, "sql": sql, "pyspark": pyspark}


def suggest(f, source: str) -> dict:
    base = FIXES.get(f.kind, DEFAULT)
    action = base["action"]
    free_text = f.evidence == "free text"
    if free_text:
        action = "redact"
    reasons = _reasons(action if action in ("minimise", "consent") else "_", f.laws, f.notes)
    pattern = ""
    return {"action": action, "summary": ("Remove or redact it from the free text; " + base["fix"][0].lower()
                                          + base["fix"][1:]) if free_text else base["fix"],
            "reasons": reasons + ([base["extra"]] if base.get("extra") else []),
            "docs": f"{DOCS}#{f.kind}",
            "opt_in": "Suggested only. Applied only if you choose to run it or opt in to one-click fixes.",
            **scripts(f.table, f.column, action, base["keep_last"], source, free_text, pattern)}


def attach(result: ScanResult, settings=None) -> None:
    """Add a suggested fix to every finding (and a keep-until fix to every retention result)."""
    for f in result.findings:
        source = f.table.rsplit(":", 1)[0] if ":" in f.table else f.table
        f.fix = suggest(f, source)
    for x in result.retention:
        fams = []
        for p in result.packs:
            fam = "DPDP" if "DPDP" in p.law.upper() else "GDPR" if "GDPR" in p.law.upper() else "other"
            if fam not in fams:
                fams.append(fam)
        tbl = x.table.rsplit(":", 1)[-1]
        x.fix = {"action": "erase", "summary": f"Erase or anonymise the {x.past_due:,} rows past their keep-until "
                 "date, after checking no legal hold applies.",
                 "reasons": [WHY[f]["retention"] for f in fams],
                 "docs": f"{DOCS}#retention",
                 "opt_in": "Suggested only. PrivacyHawk deletes nothing.",
                 "sql": ("-- SUGGESTED FIX, review only. PrivacyHawk never runs this.\n"
                         + (f"-- STOP: these dates are text written as {x.date_format!r}, so this comparison picks the WRONG rows.\n"
                            "-- Turn the column into a real date in both statements first.\n" if x.date_format not in ("", "%Y-%m-%d") else
                            "-- Check first that the column is a real date, or text written like 2026-12-31.\n") +
                         f"CREATE TABLE {_ident(tbl + '_erase_backup')} AS SELECT * FROM {_ident(tbl)} "
                         f"WHERE {_ident(x.date_column)} < '{x.cutoff}';\n"
                         f"DELETE FROM {_ident(tbl)} WHERE {_ident(x.date_column)} < '{x.cutoff}';\n"
                         "-- Drop the backup once you've checked the result, or the erased rows live on in it.\n")}
