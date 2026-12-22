import csv
import datetime as dt
import json
import os
import re
import sqlite3
from pathlib import Path

import pytest

from privacyhawk import checks, cli, config, demo, registry, report, scanner
from privacyhawk import detectors as D
from privacyhawk.model import safe_target as safe_dsn
from privacyhawk.packs import active_packs, scope_label
from privacyhawk.writers import render_html, to_dict

REG = registry.build(entry_points=False)
open_target = REG.open

AS_OF = dt.date(2026, 12, 22)
SRC = Path(__file__).resolve().parents[1] / "src" / "privacyhawk"


def found(text, ids=None):
    dets = [REG.detectors[i] for i in ids] if ids else list(REG.detectors.values())
    return D.find_all(text, dets)


# ---------- check digits ----------

def test_verhoeff_roundtrip():
    for body in ["23456789012", "98765432109", "50000000001"]:
        assert checks.verhoeff_ok(body + checks.verhoeff_digit(body))
        bad = str((int(checks.verhoeff_digit(body)) + 1) % 10)
        assert not checks.verhoeff_ok(body + bad)


def test_gstin_iban_nhs_nric_luhn():
    g = "36ABCCD1234E1Z"
    assert checks.gstin_ok(g + checks.gstin_digit(g))
    assert checks.iban_ok("GB82 WEST 1234 5698 7654 32")
    assert not checks.iban_ok("GB83 WEST 1234 5698 7654 32")
    assert checks.iban_ok(checks.iban_make("DE", "370400440532013000"))
    assert checks.nhs_ok("9434765919")
    assert not checks.nhs_ok("9434765918")
    assert checks.nric_ok("S" + "1234567" + checks.nric_letter("S", "1234567"))
    assert checks.luhn_ok("4111111111111111") and not checks.luhn_ok("4111111111111112")


# ---------- detectors ----------

def test_aadhaar_needs_valid_check_digit():
    body = "23456789012"
    good = body + checks.verhoeff_digit(body)
    assert "aadhaar" in found(f"my aadhaar {good[:4]} {good[4:8]} {good[8:]}")
    bad = body + str((int(good[-1]) + 1) % 10)
    assert "aadhaar" not in found(bad)
    assert "aadhaar" not in found("1234 5678 9012")  # cannot start with 0 or 1


def test_indian_ids():
    assert found("PAN ABCPK1234Z")["pan"] == ["ABCPK1234Z"]
    assert "pan" not in found("ABCQK1234Z")  # 4th letter must be a holder type
    assert found("pay rahul.k@okaxis now")["upi"] == ["rahul.k@okaxis"]
    assert "upi" not in found("rahul@gmail.com") and "email" in found("rahul@gmail.com")
    assert "upi" not in found("team@unknownhandle")
    assert "voter_id" in found("EPIC ABC1234567")
    assert "ifsc" in found("HDFC0001234")
    g = "36ABCPK1234Z1Z"
    assert "gstin" in found(g + checks.gstin_digit(g))
    assert "gstin" not in found(g + ("A" if checks.gstin_digit(g) != "A" else "B"))


@pytest.mark.parametrize("text", ["9876543210", "+91 98765 43210", "098765-43210", "call 7012345678 today"])
def test_indian_mobile(text):
    assert "phone_in" in found(text)


def test_phones_do_not_clash():
    # Indian mobile is not a US number, a +44 number is not Indian
    f = found("9876543210")
    assert "phone_in" in f and "phone_us" not in f
    f = found("+44 7700 900123")
    assert "phone_intl" in f and "phone_in" not in f
    assert "phone_us" in found("415-555-0123")


def test_global_ids():
    assert "ssn" in found("SSN 123-45-6789")
    assert "ssn" not in found("000-12-3456") and "ssn" not in found("666-12-3456")
    assert "nino" in found("NI AB 12 34 56 C")
    assert "nino" not in found("GB123456C")
    assert "nhs" in found("NHS 943 476 5919")
    assert "card" in found("card 4111 1111 1111 1111")
    assert "card" not in found("4111 1111 1111 1112")
    assert "iban" in found("IBAN GB82WEST12345698765432")


def test_mask_never_shows_whole_value():
    assert REG.detectors["aadhaar"].mask("2345 6789 0124") == "XXXX XXXX 0124"
    assert REG.detectors["email"].mask("meera.iyer@example.in") == "m***@example.in"
    assert REG.detectors["upi"].mask("meera@okaxis") == "m***@okaxis"
    assert REG.detectors["pan"].mask("ABCPK1234Z") == "XXXXXXXX4Z"


def test_column_name_hints():
    ids = {h.id for h in D.hints_for("customerDOB", REG.hints.values())} | {h.id for h in D.hints_for("date_of_birth", REG.hints.values())}
    assert "dob" in ids
    assert {h.id for h in D.hints_for("Religion", REG.hints.values())} == {"belief"}
    assert D.hints_for("order_total", REG.hints.values()) == []


# ---------- switch ----------

def test_switch_packs():
    assert [p.id for p in active_packs("local", None, REG.packs)] == ["in"]
    assert [p.id for p in active_packs("global", ["eu", "uk"], REG.packs)] == ["eu", "uk"]
    assert [p.id for p in active_packs("both", None, REG.packs)] == ["in", "eu", "us", "uk"]
    with pytest.raises(ValueError):
        active_packs("mars", None, REG.packs)
    with pytest.raises(ValueError):
        active_packs("global", ["in"], REG.packs)  # India is the Local side


def test_scope_labels():
    both = active_packs("both", ["eu", "us", "uk", "sg"], REG.packs)
    assert scope_label("aadhaar", both) == "Local"
    assert scope_label("ssn", both) == "Global"
    assert scope_label("email", both) == "Both"
    assert scope_label("dob", both) == "Both"


# ---------- full demo scan ----------

@pytest.fixture(scope="module")
def demo_scan(tmp_path_factory):
    d = demo.make(tmp_path_factory.mktemp("data"), as_of=AS_OF)
    s = config.load(d / "privacyhawk.toml", REG)
    r = scanner.scan(open_target(str(d)), s, REG, AS_OF)
    out = tmp_path_factory.mktemp("report")
    files = report.write_all(r, out, REG)
    return d, r, files


def _f(r, column, kind=None):
    return [f for f in r.findings if f.column == column and (kind is None or f.kind == kind)]


def test_demo_finds_expected_columns(demo_scan):
    _, r, _ = demo_scan
    expect = {("aadhaar_no", "aadhaar"), ("pan", "pan"), ("mobile", "phone_in"), ("upi_id", "upi"),
              ("email", "email"), ("card_number", "card"), ("merchant_gstin", "gstin"), ("ssn", "ssn"),
              ("ni_number", "nino"), ("nhs_number", "nhs"), ("iban", "iban"), ("nric", "nric"),
              ("phone", "phone_intl"), ("gstin", "gstin"), ("owner_pan", "pan")}
    got = {(f.column, f.kind) for f in r.findings if f.evidence == "values"}
    assert expect <= got


def test_free_text_is_found(demo_scan):
    _, r, _ = demo_scan
    kinds = {f.kind for f in _f(r, "message")}
    assert {"aadhaar", "phone_in", "email"} <= kinds
    assert all(f.evidence == "free text" for f in _f(r, "message"))


def test_chance_check_digit_passes_are_dropped(demo_scan):
    _, r, _ = demo_scan
    # random 12-digit account numbers pass Verhoeff about 1 in 10 times; that is not Aadhaar
    assert not _f(r, "account_no", "aadhaar")
    assert _f(r, "account_no", "account_number")  # still flagged by its name


def test_children_dob(demo_scan):
    _, r, _ = demo_scan
    dob = _f(r, "dob", "dob")[0]
    assert dob.sensitivity == "high"
    assert any("under 18" in n for n in dob.notes)


def test_custom_rule_and_skip(demo_scan):
    _, r, _ = demo_scan
    ref = _f(r, "customer_ref")
    assert [f.evidence for f in ref] == ["your rule"] and ref[0].kind == "phone_in"
    assert not _f(r, "signup_channel")


def test_retention(demo_scan):
    _, r, files = demo_scan
    cust = next(x for x in r.retention if x.table == "customers.csv")
    assert cust.cutoff == (AS_OF - dt.timedelta(days=1095)).isoformat()
    # recount independently
    rows = list(csv.DictReader(open(demo_scan[0] / "customers.csv", encoding="utf-8")))
    cutoff = dt.date.fromisoformat(cust.cutoff)
    assert cust.past_due == sum(dt.date.fromisoformat(x["last_active"]) < cutoff for x in rows) > 0
    lines = files["retention"].read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1 + sum(x.past_due for x in r.retention)


def test_reports_hold_no_raw_identifiers(demo_scan):
    d, _, files = demo_scan
    text = "".join(p.read_text(encoding="utf-8") for p in files.values())
    raws = []
    for row in csv.DictReader(open(d / "customers.csv", encoding="utf-8")):
        raws += [row["aadhaar_no"], row["aadhaar_no"].replace(" ", ""), row["pan"], row["mobile"][-10:],
                 row["email"], row["upi_id"], row["full_name"]]
    con = sqlite3.connect(d / "core_banking.db")
    for row in con.execute("select ssn, ni_number, nhs_number, iban, nric, card_number from intl_customers "
                           "join payments on payments.payment_id = intl_customers.id"):
        raws += [v for v in row if v]
    for line in open(d / "support_tickets.jsonl", encoding="utf-8"):
        msg = json.loads(line)["message"]
        raws += re.findall(r"\d{4} \d{4} \d{4}|[6-9]\d{9}|\S+@example\.com", msg)
    leaked = [x for x in raws if x and x in text]
    assert not leaked, f"{len(leaked)} raw values leaked, e.g. {leaked[:1] and '(hidden)'}"


def test_html_report(demo_scan):
    _, _, files = demo_scan
    html = files["html"].read_text(encoding="utf-8")
    assert 'data-v="Local"' in html and 'data-v="Global"' in html and 'data-v="Both"' in html
    assert "Content-Security-Policy" in html and "default-src 'none'" in html
    assert "<script src" not in html  # no outside scripts


def test_html_escapes_column_names(tmp_path):
    p = tmp_path / "evil.csv"
    p.write_text('"<img src=x onerror=alert(1)> email"\nraj@example.in\n', encoding="utf-8")
    r = scanner.scan(open_target(str(p)), config.Settings(), REG, AS_OF)
    html = render_html(r)
    assert "<img src=x" not in html and "&lt;img" in html


def test_local_only_ignores_global_ids(tmp_path):
    p = tmp_path / "t.csv"
    p.write_text("ssn,pan\n123-45-6789,ABCPK1234Z\n234-56-7890,BCDPK2345Y\n", encoding="utf-8")
    loc = scanner.scan(open_target(str(p)), config.Settings(region="local"), REG, AS_OF)
    glo = scanner.scan(open_target(str(p)), config.Settings(region="global"), REG, AS_OF)
    assert {f.kind for f in loc.findings} == {"pan"}
    assert {f.kind for f in glo.findings} == {"ssn"}


def test_config_rejects_bad_values(tmp_path):
    p = tmp_path / "c.toml"
    p.write_text('[[columns]]\ncolumn = "x"\ntreat_as = "nonsense"\n', encoding="utf-8")
    with pytest.raises(ValueError):
        config.load(p, REG)
    p.write_text('region = "everywhere"\n', encoding="utf-8")
    with pytest.raises(ValueError):
        config.load(p, REG)
    p.write_text('[[retention]]\ndate_column = "d"\nkeep_days = 0\n', encoding="utf-8")
    with pytest.raises(ValueError):
        config.load(p, REG)


def test_sqlite_is_read_only(tmp_path):
    db = tmp_path / "a.db"
    con = sqlite3.connect(db)
    con.execute("create table t (email text)")
    con.execute("insert into t values ('a@example.in')")
    con.commit()
    con.close()
    before = db.read_bytes()
    r = scanner.scan(open_target(str(db)), config.Settings(), REG, AS_OF)
    assert r.findings and db.read_bytes() == before


def test_safe_dsn_hides_password():
    assert safe_dsn("postgresql://user:p%40ss@db.internal:5432/bank") == "postgresql://db.internal:5432/bank"


@pytest.mark.skipif(not os.environ.get("PRIVACYHAWK_TEST_PG"), reason="set PRIVACYHAWK_TEST_PG to a test database")
def test_postgres():
    dsn = os.environ["PRIVACYHAWK_TEST_PG"]
    tables = open_target(dsn)
    r = scanner.scan(tables, config.Settings(region="local"), REG, AS_OF)
    assert any(f.kind == "pan" for f in r.findings)
    pw = re.search(r"://[^:/@]+:([^@]+)@", dsn)
    if pw:
        assert pw.group(1) not in json.dumps(to_dict(r))


def test_cli_fail_on(tmp_path, capsys):
    p = tmp_path / "t.csv"
    p.write_text("pan\nABCPK1234Z\n", encoding="utf-8")
    assert cli.main(["scan", str(p), "-o", str(tmp_path / "r"), "--fail-on", "high"]) == 2
    assert cli.main(["scan", str(p), "-o", str(tmp_path / "r2")]) == 0
    assert "ABCPK1234Z" not in capsys.readouterr().out


def test_offline_by_design():
    # The core never touches the network, and no AI client is used anywhere (so nothing can leak to a model and
    # there is no prompt to inject into). Only readers talk to your own systems, read-only.
    core = ["model.py", "registry.py", "scanner.py", "config.py", "packs.py", "detectors.py", "checks.py",
            "report.py", "cli.py", "demo.py"]
    net = re.compile(r"^\s*(import|from)\s+(socket|urllib\.request|http\.client|requests|httpx|aiohttp)\b", re.M)
    ai = re.compile(r"^\s*(import|from)\s+(openai|anthropic|google\.generativeai|cohere|mistralai|langchain)", re.M)
    for name in core:
        assert not net.search((SRC / name).read_text(encoding="utf-8")), name
    for p in SRC.rglob("*.py"):
        assert not ai.search(p.read_text(encoding="utf-8")), p.name


def test_targets_never_print_secrets():
    from privacyhawk.model import safe_target
    assert safe_target("snowflake://me:p%40ss@acct/db?warehouse=WH") == "snowflake://acct/db"
    assert safe_target("az://acct/c/p?sig=SECRETSAS") == "az://acct/c/p"
    assert safe_target("databricks://token:dapiSECRET@host/sql/1.0/warehouses/1") == \
        "databricks://host/sql/1.0/warehouses/1"
    assert safe_target("/data/customers.csv") == "/data/customers.csv"


def test_adls_url_forms():
    az = REG.readers["azure_blob"]
    u = az.parse("abfss://raw@mystore.dfs.core.windows.net/crm/2026")
    assert (u.account, u.container, u.prefix) == ("mystore", "raw", "crm/2026")
    u = az.parse("az://mystore/raw/crm")
    assert (u.account, u.container, u.prefix) == ("mystore", "raw", "crm")


def test_every_reader_is_routed():
    routes = {"postgresql://h/db": "postgres", "mysql://h/db": "mysql", "mariadb://h/db": "mysql",
              "sqlserver://h/db": "sqlserver", "fabric://h/db": "sqlserver", "synapse://h/db": "sqlserver",
              "oracle://h/s": "oracle", "snowflake://acct/db": "snowflake", "redshift://h/db": "redshift",
              "databricks://h/sql/1.0/warehouses/x": "databricks", "bigquery://proj/ds": "bigquery",
              "mongodb+srv://h/db": "mongodb", "dynamodb://ap-south-1": "dynamodb", "cassandra://h/ks": "cassandra",
              "elasticsearch://h/i": "search", "opensearch://h/i": "search", "redis://h/0": "redis",
              "cosmos://a.documents.azure.com/db": "cosmos", "firestore://proj": "firestore",
              "s3://b/p": "s3", "az://a/c": "azure_blob", "abfss://c@a.dfs.core.windows.net/p": "azure_blob",
              "gs://b/p": "gcs", "delta:s3://b/t": "delta", "spark:db.*": "spark"}
    for target, name in routes.items():
        r = min((r for r in REG.readers.values() if r.can_open(target)), key=lambda r: (r.priority, r.name))
        assert r.name == name, target
