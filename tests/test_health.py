"""Health detection: ABHA, NPI, ICD-10, health words in notes, medical-record column names. Made-up data only."""
import csv
import datetime as dt
import random

from privacyhawk import checks, config, registry, report, scanner
from privacyhawk import detectors as D

REG = registry.build(entry_points=False)
AS_OF = dt.date(2026, 12, 22)


def found(text, ids):
    return D.find_all(text, [REG.detectors[i] for i in ids])


def _npi(rng):
    nine = "1" + "".join(rng.choice("0123456789") for _ in range(8))
    return nine + checks.npi_digit(nine)


def test_npi_check_digit():
    assert checks.npi_ok("1234567893")          # the worked example in the CMS check-digit guide
    assert not checks.npi_ok("1234567890")
    assert not checks.npi_ok("3234567893")      # must start with 1 or 2
    assert found("provider 1234567893 signed", ["npi"]) == {"npi": ["1234567893"]}


def test_abha_formats():
    assert found("ABHA 91-4567-8912-3456 on file", ["abha"]) == {"abha": ["91-4567-8912-3456"]}
    assert not found("order 91456789123456", ["abha"])          # bare 14 digits are left to the column name
    assert found("ravi.k@abdm and test@sbx", ["abha_address"]) == {"abha_address": ["ravi.k@abdm", "test@sbx"]}
    assert REG.detectors["abha_address"].mask("ravi.k@abdm") == "r***@abdm"
    assert REG.detectors["abha"].mask("91-4567-8912-3456") == "XX-XXXX-XXXX-3456"


def test_icd10_needs_dotted_code():
    assert found("dx E11.9 and J45.909", ["icd10"]) == {"icd10": ["E11.9", "J45.909"]}
    assert not found("room E119, version 3.2", ["icd10"])
    assert not found("U07.1", ["icd10"])                        # U codes are reserved, left out


def test_health_words_in_text():
    hits = found("Patient diagnosed with Diabetes; on insulin since 2024.", ["health_text"])
    assert [h.lower() for h in hits["health_text"]] == ["diagnosed with", "diabetes", "insulin"]
    assert not found("Account disabled after 3 failed logins; prescribed by policy.", ["health_text"])
    assert REG.detectors["health_text"].mask("diabetes") == "XXXXXXXX"


def test_health_column_hints():
    hint_ids = {h.id for h in D.hints_for("patient_mrn", REG.hints.values())}
    assert "medical_record" in hint_ids
    assert "diagnosis_code" in {h.id for h in D.hints_for("icd10_code", REG.hints.values())}
    assert "health" in {h.id for h in D.hints_for("medication", REG.hints.values())}
    assert not D.hints_for("treatment_group", REG.hints.values())   # A/B tests use 'treatment'


def test_clinic_table_scan(tmp_path):
    rng = random.Random(7)
    notes = ["Follow-up in two weeks.", "Diagnosed with hypertension, started amlodipine.",
             "Asked about the bill.", "Pregnancy confirmed at 8 weeks.", "No complaints."]
    with open(tmp_path / "visits.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["visit_id", "mrn", "abha_number", "abha_address", "npi", "icd10_code", "notes", "ref_no"])
        for i in range(200):
            abha = f"{rng.randint(10, 99)}-{rng.randint(1000, 9999)}-{rng.randint(1000, 9999)}-{rng.randint(1000, 9999)}"
            w.writerow([i, f"MRN{100000 + i}", abha, f"patient{i}@abdm", _npi(rng),
                        rng.choice(["E11.9", "I10.0", "J45.909", "O09.90"]), notes[i % 5],
                        "1" + "".join(rng.choice("0123456789") for _ in range(9))])
    s = config.Settings()
    r = scanner.scan(REG.open(str(tmp_path)), s, REG, AS_OF)
    got = {(f.column, f.kind, f.evidence) for f in r.findings}
    for want in [("abha_number", "abha", "values"), ("abha_address", "abha_address", "values"),
                 ("npi", "npi", "values"), ("icd10_code", "icd10", "values"),
                 ("mrn", "medical_record", "column name")]:
        assert want in got, want
    assert [f for f in r.findings if f.column == "notes" and f.kind == "health_text"]
    assert not [f for f in r.findings if f.column == "abha_address" and f.kind in ("address", "medical_record")]
    # random 10-digit reference numbers pass the NPI check about 1 in 10 times: not NPI
    assert not [f for f in r.findings if f.column == "ref_no" and f.kind == "npi"]
    # the ABHA column is not flagged twice by its name once its values are found
    assert not [f for f in r.findings if f.column == "abha_number" and f.kind == "medical_record"]
    # nothing raw reaches the report
    out = tmp_path / "report"
    report.write_all(r, out, REG)
    text = "".join(p.read_text(errors="ignore") for p in out.rglob("*") if p.is_file())
    assert "patient7@abdm" not in text and "hypertension" not in text.lower()
