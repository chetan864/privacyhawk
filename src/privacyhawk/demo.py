"""Made-up sample data for trying PrivacyHawk. Every person, number and company here is invented."""
from __future__ import annotations

import csv
import datetime as dt
import json
import random
import sqlite3
from pathlib import Path

from . import checks

FIRST = ["Aarav", "Diya", "Kabir", "Meera", "Rohan", "Sana", "Vikram", "Ishita", "Arjun", "Nisha", "Emma", "Liam",
         "Olivia", "Noah", "Amelia", "Wei Ling", "Hiroshi", "Sofia"]
LAST = ["Rao", "Sharma", "Reddy", "Iyer", "Khan", "Das", "Mehta", "Patel", "Smith", "Brown", "Tan", "Garcia"]
CITIES = ["Hyderabad", "Pune", "Chennai", "Bengaluru", "Kolkata", "Jaipur"]
PSPS = ["okaxis", "ybl", "paytm", "oksbi", "ibl"]
L = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def aadhaar(r):
    body = str(r.randint(2, 9)) + "".join(str(r.randint(0, 9)) for _ in range(10))
    d = body + checks.verhoeff_digit(body)
    return f"{d[:4]} {d[4:8]} {d[8:]}"


def pan(r, kind="P"):
    return "".join(r.choice(L) for _ in range(3)) + kind + r.choice(L) + f"{r.randint(1, 9999):04d}" + r.choice(L)


def gstin(r, p=None):
    first = f"{r.choice([36, 27, 29, 33, 7]):02d}" + (p or pan(r, "C")) + "1Z"
    return first + checks.gstin_digit(first)


def mobile(r):
    return str(r.choice([6, 7, 8, 9])) + "".join(str(r.randint(0, 9)) for _ in range(9))


def card(r):
    body = "4" + "".join(str(r.randint(0, 9)) for _ in range(14))
    d = body + checks.luhn_digit(body)
    return " ".join(d[i:i + 4] for i in range(0, 16, 4))


def ssn(r):
    return f"{r.randint(100, 665):03d}-{r.randint(10, 99):02d}-{r.randint(1000, 9999):04d}"


def nino(r):
    return r.choice("ABCEHJKLMPRSTWXY") + r.choice("ABCEHJKLMPRSTWXY") + f"{r.randint(0, 999999):06d}" + r.choice("ABCD")


def nhs(r):
    while True:
        nine = "".join(str(r.randint(0, 9)) for _ in range(9))
        c = checks.nhs_digit(nine)
        if c is not None:
            d = nine + c
            return f"{d[:3]} {d[3:6]} {d[6:]}"


def iban(r):
    bban = "".join(r.choice(L) for _ in range(4)) + "".join(str(r.randint(0, 9)) for _ in range(14))
    return checks.iban_make("GB", bban)


def nric(r):
    p = r.choice("ST")
    digits = f"{r.randint(0, 9999999):07d}"
    return p + digits + checks.nric_letter(p, digits)


def name(r):
    return f"{r.choice(FIRST)} {r.choice(LAST)}"


def make(out: Path, seed: int = 7, rows: int = 300, as_of: dt.date | None = None) -> Path:
    r = random.Random(seed)
    as_of = as_of or dt.date(2026, 12, 22)
    out.mkdir(parents=True, exist_ok=True)

    with open(out / "customers.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["customer_id", "full_name", "mobile", "email", "aadhaar_no", "pan", "upi_id", "dob", "city",
                    "customer_ref", "signup_channel", "last_active"])
        for i in range(rows):
            n = name(r)
            age_days = r.randint(14 * 365, 70 * 365)
            dob = as_of - dt.timedelta(days=age_days)
            last = as_of - dt.timedelta(days=r.randint(0, 6 * 365))
            ph = mobile(r)
            w.writerow([f"C{10000 + i}", n, ("+91 " if i % 3 == 0 else "") + ph,
                        n.lower().replace(" ", ".") + f"{i}@example.in", aadhaar(r), pan(r),
                        n.split()[0].lower() + f"{i}@{r.choice(PSPS)}", dob.strftime("%d/%m/%Y"), r.choice(CITIES),
                        f"ref{ph}", r.choice(["app", "web", "branch"]), last.isoformat()])

    with open(out / "support_tickets.jsonl", "w", encoding="utf-8") as f:
        for i in range(rows):
            n = name(r)
            msg = r.choice([
                "App crashes on login screen after update.",
                f"Please call me back on {mobile(r)}, payment failed twice.",
                f"KYC stuck. My Aadhaar is {aadhaar(r)}, please verify.",
                f"Refund not received, mail me at {n.split()[0].lower()}@example.com",
                "How do I change my nominee?",
                "Cashback not credited for last order.",
            ])
            f.write(json.dumps({"ticket_id": 5000 + i, "created_at": (as_of - dt.timedelta(days=r.randint(0, 900))).isoformat(),
                                "message": msg, "customer": {"name": n, "country": "IN"}}) + "\n")

    db = out / "core_banking.db"
    if db.exists():
        db.unlink()
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE payments (payment_id INTEGER, card_number TEXT, ifsc TEXT, account_no TEXT, "
                "amount REAL, merchant_gstin TEXT, paid_on TEXT)")
    con.execute("CREATE TABLE intl_customers (id INTEGER, name TEXT, country TEXT, ssn TEXT, ni_number TEXT, "
                "nhs_number TEXT, iban TEXT, nric TEXT, phone TEXT, email TEXT)")
    for i in range(rows):
        con.execute("INSERT INTO payments VALUES (?,?,?,?,?,?,?)",
                    (i + 1, card(r), "HDFC0" + f"{r.randint(0, 999999):06d}",
                     "".join(str(r.randint(0, 9)) for _ in range(12)), round(r.uniform(100, 90000), 2), gstin(r),
                     (as_of - dt.timedelta(days=r.randint(0, 3000))).isoformat()))
        country = r.choice(["US", "UK", "SG", "DE"])
        con.execute("INSERT INTO intl_customers VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (i + 1, name(r), country,
                     ssn(r) if country == "US" else None, nino(r) if country == "UK" else None,
                     nhs(r) if country == "UK" else None, iban(r) if country in ("UK", "DE") else None,
                     nric(r) if country == "SG" else None,
                     {"US": f"+1 415-{r.randint(200, 999)}-{r.randint(1000, 9999)}",
                      "UK": f"+44 7700 {r.randint(100000, 999999)}",
                      "SG": f"+65 {r.choice('689')}{r.randint(1000000, 9999999)}",
                      "DE": f"+49 30 {r.randint(1000000, 9999999)}"}[country],
                     f"user{i}@example.org"))
    con.commit()
    con.close()

    try:
        import openpyxl
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "vendors"
        ws.append(["vendor_name", "gstin", "owner_pan", "contact_email", "state", "msme_udyam"])
        for i in range(60):
            p = pan(r, "P")
            ws.append([f"{r.choice(LAST)} Traders {i}", gstin(r, p), p, f"accounts{i}@vendor.example",
                       r.choice(["Telangana", "Maharashtra"]), f"UDYAM-TS-{r.randint(1, 99):02d}-{r.randint(1, 9999999):07d}"])
        wb.save(out / "vendors.xlsx")
    except ImportError:
        pass

    (out / "privacyhawk.toml").write_text(DEMO_CONFIG, encoding="utf-8")
    return out


DEMO_CONFIG = """# PrivacyHawk settings for the made-up demo data.
region = "both"                 # local (India, DPDP) | global | both
global_packs = ["eu", "us", "uk", "sg"]
sample_rows = 1000

# customer_ref holds phone numbers glued to "ref", which no pattern can see. Tell PrivacyHawk.
[[columns]]
table = "customers.csv"
column = "customer_ref"
treat_as = "phone_in"

# signup_channel holds no personal data. Skip it.
[[skip]]
table = "*"
column = "signup_channel"

[[retention]]
table = "customers.csv"
date_column = "last_active"
keep_days = 1095
key_column = "customer_id"
why = "Erase after 3 years of inactivity (company policy, modelled on the DPDP Rules for large platforms)."

[[retention]]
table = "*payments"
date_column = "paid_on"
keep_days = 2920
key_column = "payment_id"
why = "Keep payment records 8 years (books of account), then erase."
"""
