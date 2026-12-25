from privacyhawk.likelihood import LEVELS, at_least, rate


def test_scale_is_googles():
    assert LEVELS == ("VERY_UNLIKELY", "UNLIKELY", "POSSIBLE", "LIKELY", "VERY_LIKELY")


def test_hotword_raises_and_coldword_lowers():
    up, why = rate("aadhaar", "customer_aadhaar_no", "values", 0.7, 0.6)
    plain, _ = rate("aadhaar", "col_7", "values", 0.7, 0.6)
    down, why_d = rate("aadhaar", "order_ref", "values", 0.7, 0.6)
    assert plain == "LIKELY" and up == "VERY_LIKELY" and down == "POSSIBLE"
    assert "up" in why and "down" in why_d


def test_rules_and_names_and_free_text():
    assert rate("pan", "x", "your rule", 0, 0.6)[0] == "VERY_LIKELY"
    assert rate("dob", "dob", "column name", 0, 0.6)[0] == "POSSIBLE"
    assert rate("email", "notes", "free text", 0.01, 0.6)[0] == "UNLIKELY"
    assert rate("email", "notes", "free text", 0.2, 0.6)[0] == "POSSIBLE"


def test_never_leaves_the_scale():
    assert rate("email", "email", "values", 1.0, 0.6)[0] == "VERY_LIKELY"
    assert rate("email", "test_hash", "free text", 0.0, 0.6)[0] == "VERY_UNLIKELY"
    assert at_least("LIKELY", "POSSIBLE") and not at_least("UNLIKELY", "POSSIBLE")



def test_demo_findings_all_rated(tmp_path):
    import json
    from test_privacyhawk import AS_OF, REG, config, demo, open_target, report, scanner
    d = demo.make(tmp_path / "data", as_of=AS_OF)
    s = config.load(d / "privacyhawk.toml", REG)
    r = scanner.scan(open_target(str(d)), s, REG, AS_OF)
    files = report.write_all(r, tmp_path / "out", REG)
    from privacyhawk.likelihood import LEVELS
    assert r.findings and all(f.likelihood in LEVELS for f in r.findings)
    assert any(f.likelihood == "VERY_LIKELY" for f in r.findings)
    js = [p for p in files if str(p).endswith(".json")]
    if js:
        data = json.loads(open(js[0], encoding="utf-8").read())
        if "findings" in data:
            assert all("likelihood" in f for f in data["findings"])
