"""One test per edge case found by Jhon Doe, our AI test agent (Dec 2026). All values are made up."""
import ast
import csv
import json

import pytest

from privacyhawk import cli, registry as registry_mod
from privacyhawk.model import safe_target
from privacyhawk.remediation import scripts

ROW = "asha0@example.in,9876503210,234567890107,ABCPE1230F"
HEAD = "email,mobile,aadhaar,pan"


def scan(tmp_path, target, *extra):
    code = cli.main(["scan", str(target), "--out", str(tmp_path / "out"), *extra])
    return code, json.loads((tmp_path / "out" / "report.json").read_text(encoding="utf-8"))


def kinds(rep):
    return {f["kind"] for f in rep["findings"]}


@pytest.mark.parametrize("name,data", [
    ("a.csv", f"{HEAD}\n{ROW}\n".encode("utf-16")),
    ("b.csv", f"\n\n{HEAD}\n{ROW}\n".encode()),
    ("c.csv", f"Customer list\n{HEAD}\n{ROW}\n".encode()),
    ("d.csv", ("id,city\n" + f"1,Pune,{ROW}\n" * 3).encode()),
    ("e.jsonl", json.dumps(dict(zip(HEAD.split(","), ROW.split(",")))).encode("utf-16")),
    ("f.json", json.dumps({"errors": [], "tags": ["a"], "users": [dict(zip(HEAD.split(","), ROW.split(",")))]}).encode("utf-8-sig")),
])
def test_odd_files_are_read_or_named(tmp_path, name, data):
    (tmp_path / name).write_bytes(data)
    code, rep = scan(tmp_path, tmp_path / name)
    assert code == 0 and {"email", "phone_in", "aadhaar", "pan"} <= kinds(rep)


def test_skipped_json_lines_are_counted(tmp_path):
    (tmp_path / "x.jsonl").write_text('{"email": "asha0@example.in"}\n{broken\n')
    assert "1 line(s)" in scan(tmp_path, tmp_path / "x.jsonl")[1]["not_read"][0]


def test_one_broken_file_does_not_hide_the_folder(tmp_path, capsys):
    d = tmp_path / "mix"
    d.mkdir()
    (d / "good.csv").write_text(f"{HEAD}\n{ROW}\n")
    (d / "zbad.json").write_text('[{"email": "a')
    _, rep = scan(tmp_path, d)
    assert len(rep["findings"]) >= 4 and "zbad.json" in " ".join(rep["errors"])


def test_no_header_never_leaks_the_first_row(tmp_path):
    (tmp_path / "x.csv").write_text(f"{ROW}\n{ROW}\n")
    _, rep = scan(tmp_path, tmp_path / "x.csv")
    assert {"email", "aadhaar"} <= kinds(rep)
    for p in (tmp_path / "out").rglob("*"):
        if p.is_file():
            text = p.name + p.read_text(encoding="utf-8")
            assert not any(v in text for v in ROW.split(",")), p
            assert "asha0_example" not in p.name


@pytest.mark.parametrize("pw", ["12/3secret", "a?bsecret", "a#bsecret", "secret"])
def test_password_is_never_shown(pw):
    assert "secret" not in safe_target(f"postgresql://u:{pw}@h/db")


def test_names_cannot_leave_a_fix_script():
    s = scripts("x.db:p", "email\nDROP TABLE customers; --", "mask", 2, "x.db", False)
    assert not any(line.startswith("DROP") for line in s["sql"].splitlines())
    for free in (True, False):
        for col in ('mobile") ; __import__("os").system("id") #', "a`b", "a'b\"c\\"):
            code = scripts("x.csv", col, "mask", 2, "x.csv", free)["pyspark"]
            assert "__import__" not in {n.id for n in ast.walk(ast.parse(code)) if isinstance(n, ast.Name)}


def test_no_live_formulas_in_csv(tmp_path):
    (tmp_path / "=cmd.csv").write_text(f'"=HYPERLINK(""http://evil/"",""email"")"\nasha0@example.in\n')
    scan(tmp_path, tmp_path / "=cmd.csv")
    with open(tmp_path / "out" / "data-map.csv", encoding="utf-8", newline="") as f:
        cells = [c for r in csv.reader(f) for c in r]
    assert len(cells) > 14 and not any(c[:1] in "=+-@" for c in cells if c)


@pytest.mark.parametrize("text,kind", [
    ("abcpe1234f", "pan"), ("2345\u00a06789\u00a00107", "aadhaar"), ("2345\u200b67890107", "aadhaar"),
    ("2345  6789  0107", "aadhaar"), ("9876 543 210", "phone_in")])
def test_other_ways_of_writing(text, kind):
    assert registry_mod.build().detectors[kind].find(text)


@pytest.mark.parametrize("toml,args,says", [
    ('treshold = 0.9', [], "threshold"), ('region = "India"', [], "region"), ("threshold = 7", [], "threshold"),
    ('[[retention]]\ndate_column = "d"', [], "keep_days"), ("", ["--sample", "-5"], "--sample"),
    ("", ["--as-of", "24-12-2026"], "--as-of"), (None, [], "no settings file")])
def test_mistakes_get_one_plain_line(tmp_path, capsys, toml, args, says):
    (tmp_path / "x.csv").write_text(f"{HEAD}\n{ROW}\n")
    cfg = tmp_path / "s.toml"
    if toml is not None:
        cfg.write_text(toml)
    assert cli.main(["scan", str(tmp_path / "x.csv"), "-c", str(cfg), "--out", str(tmp_path / "o"), *args]) == 1
    err = capsys.readouterr().err
    assert says in err and "Traceback" not in err and len([x for x in err.splitlines() if not x.startswith("  note:")]) == 1


def test_a_rule_that_matches_nothing_is_reported(tmp_path):
    (tmp_path / "x.csv").write_text(f"{HEAD}\n{ROW}\n")
    (tmp_path / "s.toml").write_text('[[retention]]\ntable = "nomatch"\ndate_column = "d"\nkeep_days = 5\n')
    assert "nomatch" in " ".join(scan(tmp_path, tmp_path / "x.csv", "-c", str(tmp_path / "s.toml"))[1]["errors"])


def test_unread_files_and_own_reports(tmp_path, monkeypatch):
    d = tmp_path / "d"
    d.mkdir()
    (d / "x.csv").write_text(f"{HEAD}\n{ROW}\n")
    (d / "notes.txt").write_text(ROW)
    monkeypatch.chdir(d)
    for _ in range(2):
        assert cli.main(["scan", ".", "--out", "rep"]) == 0
        rep = json.loads((d / "rep" / "report.json").read_text(encoding="utf-8"))
        assert rep["summary"]["tables_scanned"] == 1 and "1 txt" in rep["not_read"][0]


def test_columns_with_one_name_are_both_kept(tmp_path):
    (tmp_path / "x.csv").write_text("email,email\n,asha0@example.in\n")
    assert scan(tmp_path, tmp_path / "x.csv")[1]["findings"][0]["column"] == "email (2)"
