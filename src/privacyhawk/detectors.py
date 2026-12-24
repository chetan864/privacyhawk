"""Built-in detectors and column-name hints, plus RegexDetector, the one class every pattern-based detector
uses (built in or defined in a pack file). A detector is any object with the shape of model.Detector."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable

from . import checks
from .model import HIGH, LOW, MEDIUM, NameHint


# ---------- masking ----------

def mask(value: str, keep_last: int = 2) -> str:
    """Hide every letter and digit except the last few; keep separators so the shape stays readable."""
    chars = list(value)
    seen = 0
    for i in range(len(chars) - 1, -1, -1):
        if chars[i].isalnum():
            seen += 1
            if seen > keep_last:
                chars[i] = "X"
    return "".join(chars)


def mask_at(value: str, keep_last: int = 0) -> str:
    user, _, domain = value.rpartition("@")
    return (user[:1] + "***@" + domain) if user else "***@" + domain


MASKERS: dict[str, Callable[[str, int], str]] = {"default": mask, "at": mask_at}


# ---------- the detector class ----------

@dataclass
class RegexDetector:
    id: str
    label: str
    sensitivity: str
    pattern: re.Pattern
    check: Callable[[str], bool] | None = None
    keep_last: int = 2
    masker: str = "default"
    priority: int = 50
    chance_pass: bool = False
    note: str = ""
    origin: str = "built in"

    def find(self, text: str) -> list[tuple[int, int, str]]:
        out = []
        for m in self.pattern.finditer(text):
            raw = m.group(0)
            if self.check is None or self.check(raw):
                out.append((m.start(), m.end(), raw))
        return out

    def fullmatch(self, text: str) -> bool:
        return self.pattern.fullmatch(text) is not None

    def mask(self, value: str) -> str:
        return MASKERS.get(self.masker, mask)(value, self.keep_last)


def find_all(text: str, detectors) -> dict[str, list[str]]:
    """All matches per detector in one text value. Where matches overlap, the detector with the lower
    priority number (stronger evidence, such as a check digit) keeps the text."""
    found: dict[str, list[str]] = {}
    claimed: list[tuple[int, int]] = []
    for det in sorted(detectors, key=lambda d: (d.priority, d.id)):
        for s, e, raw in det.find(text):
            if any(s < ce and cs < e for cs, ce in claimed):
                continue
            claimed.append((s, e))
            found.setdefault(det.id, []).append(raw)
    return found


# ---------- built-in checks (pack files can name them) ----------

def _digits(s: str) -> str:
    return re.sub(r"\D", "", s)


_UPI_PSPS = {
    "ybl", "ibl", "axl", "okaxis", "okhdfcbank", "okicici", "oksbi", "paytm", "ptyes", "ptaxis",
    "pthdfc", "ptsbi", "upi", "apl", "yapl", "rapl", "jupiteraxis", "fbl", "kotak", "sbi", "icici",
    "hdfcbank", "axisbank", "yesbank", "freecharge", "airtel", "idfcbank", "indus", "pnb", "boi",
    "barodampay", "unionbank", "kbl", "federal", "aubank", "abfspay", "waaxis", "wahdfcbank",
    "waicici", "wasbi", "postbank", "slice", "naviaxis", "superyes", "mbk", "ikwik", "cnrb",
}


def _ssn(s: str) -> bool:
    a, b, c = s.split("-")
    return a not in ("000", "666") and not a.startswith("9") and b != "00" and c != "0000"


BUILTIN_CHECKS: dict[str, Callable[[str], bool]] = {
    "aadhaar": lambda s: len(d := _digits(s)) == 12 and checks.verhoeff_ok(d) and len(set(d)) > 1,
    "luhn": lambda s: 13 <= len(d := _digits(s)) <= 19 and checks.luhn_ok(d) and len(set(d)) > 1,
    "gstin": lambda s: checks.gstin_ok(s.upper()),
    "iban": checks.iban_ok,
    "nhs": lambda s: checks.nhs_ok(_digits(s)),
    "nric": checks.nric_ok,
    "ssn": _ssn,
    "upi_handle": lambda s: s.rsplit("@", 1)[1].lower() in _UPI_PSPS,
    "npi": lambda s: checks.npi_ok(_digits(s)),
}

# Health words for free text: conditions, treatments and states that are health data on their own. Kept to
# terms that rarely mean anything else, so a product catalogue or a news headline seldom trips them.
HEALTH_TERMS = (
    "diabetes", "diabetic", "hypertension", "asthma", "cancer", "carcinoma", "tumou?r", "chemotherapy",
    "radiotherapy", "hiv", "hepatitis", "tuberculosis", "dialysis", "epilepsy", "epileptic", "schizophrenia",
    "bipolar disorder", "depressive disorder", "anxiety disorder", "dementia", "alzheimer'?s", "parkinson'?s",
    "autism", "pregnant", "pregnancy", "miscarriage", "ivf", "insulin", "hba1c", "thyroid", "pcos", "covid-19 positive",
    "heart attack", "cardiac arrest", "stroke patient", "surgery", "biopsy", "diagnosed with",
    "mental health", "psychiatric", "disability",
)


# ---------- built-in detectors ----------

# Kinds that point at one person by themselves. Used to spot data where a name is expected.
IDENTIFIERS = {"aadhaar", "pan", "phone_in", "email", "card", "iban", "ssn", "gstin", "abha", "upi"}

# Between groups of digits: a dash or up to three spaces, including the special spaces and invisible characters that come
# with numbers copied from Word, a PDF or a web page.
GAP = r"[ \t\u00a0\u1680\u2000-\u200d\u202f\u205f\u2060\u3000\ufeff-]{0,3}"

B = r"(?<![A-Za-z0-9])"  # left boundary for codes
E = r"(?![A-Za-z0-9])"   # right boundary


def _d(id, label, sens, pattern, check=None, **kw) -> RegexDetector:
    return RegexDetector(id, label, sens, re.compile(pattern), BUILTIN_CHECKS[check] if check else None, **kw)


BUILTIN_DETECTORS: list[RegexDetector] = [
    # India (DPDP)
    _d("aadhaar", "Aadhaar number", HIGH, r"(?<![\d-])[2-9]\d{3}" + GAP + r"\d{4}" + GAP + r"\d{4}(?![\d-])", "aadhaar",
       keep_last=4, priority=60, chance_pass=True, note="Verhoeff check digit must pass"),
    _d("pan", "PAN", HIGH, B + r"(?:[A-Z]{3}[ABCFGHJLPT][A-Z]\d{4}[A-Z]|[a-z]{3}[abcfghjlpt][a-z]\d{4}[a-z])" + E, priority=110),
    _d("phone_in", "Indian mobile number", MEDIUM,
       r"(?<![\w+])(?:\+91" + GAP + r"|91[ -]|0)?[6-9](?:\d{4}" + GAP + r"\d{5}|\d{3}[ -]\d{3}[ -]\d{3})(?!\d)", keep_last=3, priority=80),
    _d("upi", "UPI ID", MEDIUM, r"(?<![\w.@-])[A-Za-z0-9._-]{2,256}@[A-Za-z]{2,64}(?![\w.@-])", "upi_handle",
       masker="at", keep_last=0, priority=20, note="handle must be a known UPI app or bank"),
    _d("gstin", "GSTIN", MEDIUM, B + r"(?:\d{2}[A-Z]{3}[ABCFGHJLPT][A-Z]\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]|\d{2}[a-z]{3}[abcfghjlpt][a-z]\d{4}[a-z][1-9a-z]z[0-9a-z])" + E, "gstin",
       priority=40, note="check digit must pass; a sole proprietor's GSTIN contains their PAN"),
    _d("voter_id", "Voter ID (EPIC)", HIGH, B + r"[A-Z]{3}\d{7}" + E, priority=120),
    _d("passport_in", "Indian passport number", HIGH, B + r"[A-PR-WY][1-9]\d\d{4}[1-9]" + E, priority=130),
    _d("ifsc", "IFSC (bank branch)", LOW, B + r"[A-Z]{4}0[A-Z0-9]{6}" + E, keep_last=4, priority=170,
       note="not personal alone, but links an account number to a bank"),
    # shared
    _d("email", "Email address", MEDIUM,
       r"(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b", masker="at", priority=10),
    _d("card", "Payment card number", HIGH, r"(?<![\d-])(?:\d[ -]?){12,18}\d(?![\d-])", "luhn", keep_last=4,
       priority=50, chance_pass=True, note="Luhn check must pass"),
    # EU
    _d("iban", "IBAN (bank account)", HIGH, B + r"[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,3})?" + E,
       "iban", keep_last=4, priority=30, note="mod-97 check must pass"),
    _d("phone_intl", "International phone number", MEDIUM,
       r"(?<![\w+])\+(?!91)[1-9]\d{0,2}[ -]?\(?\d{1,4}\)?(?:[ -]?\d{2,4}){2,4}(?!\d)", keep_last=3, priority=70,
       note="needs a + country code, so it never clashes with Indian numbers"),
    # US
    _d("ssn", "US Social Security number", HIGH, r"(?<![\d-])\d{3}-\d{2}-\d{4}(?![\d-])", "ssn", keep_last=4,
       priority=150),
    _d("phone_us", "US phone number", MEDIUM,
       r"(?<![\w+])(?:\+1[ -.]?)?\(?[2-9]\d{2}\)?[ -.][2-9]\d{2}[ -.]\d{4}(?!\d)", keep_last=3, priority=100,
       note="needs US-style separators, like 415-555-0123"),
    # UK
    _d("nino", "UK National Insurance number", HIGH,
       B + r"(?!BG|GB|KN|NK|NT|TN|ZZ)[A-CEGHJ-PR-TW-Z][A-CEGHJ-NPR-TW-Z] ?\d{2} ?\d{2} ?\d{2} ?[A-D]" + E,
       priority=140),
    _d("nhs", "UK NHS number", HIGH, r"(?<![\d-])\d{3}[ -]\d{3}[ -]\d{4}(?![\d-])", "nhs", keep_last=3, priority=90,
       chance_pass=True, note="written 3-3-4 and mod-11 check must pass; bare 10-digit numbers are left to "
       "phone rules or your own column rule"),
    # health (India ABHA, US NPI, ICD-10 codes, health words in text)
    _d("abha", "ABHA number (India health ID)", HIGH, r"(?<![\d-])\d{2}-\d{4}-\d{4}-\d{4}(?![\d-])", keep_last=4,
       priority=55, note="written 2-4-4-4 as on the ABHA card; bare 14-digit numbers are left to the column name"),
    _d("abha_address", "ABHA address (India health ID)", HIGH,
       r"(?<![\w.@-])[A-Za-z0-9._]{3,40}@(?:abdm|sbx)(?![\w.@-])", masker="at", keep_last=0, priority=15),
    _d("npi", "US NPI (health provider number)", MEDIUM, r"(?<![\d-])[12]\d{9}(?![\d-])", "npi", keep_last=3,
       priority=105, chance_pass=True, note="Luhn check over 80840 plus the number must pass; it identifies a "
       "provider, so it is personal data when the provider is a person"),
    _d("icd10", "ICD-10 diagnosis code", HIGH, B + r"[A-TV-Z]\d[0-9AB]\.[0-9A-TV-Z]{1,4}" + E, keep_last=0,
       priority=160, note="dotted codes such as E11.9; bare codes like E119 are left to the column name"),
    _d("health_text", "Health condition in text", HIGH,
       r"(?i)(?<![A-Za-z])(?:" + "|".join(HEALTH_TERMS) + r")(?![A-Za-z])", keep_last=0, priority=190,
       note="a health word list (no AI); check the row, since a word can appear for other reasons"),
    # Singapore
    _d("nric", "Singapore NRIC/FIN", HIGH, B + r"[STFG]\d{7}[A-Z]" + E, "nric", keep_last=1, priority=100),
]


BUILTIN_HINTS: list[NameHint] = [
    NameHint("person_name", "Person's name", MEDIUM,
             ("name", "first_name", "last_name", "full_name", "firstname", "lastname", "fullname", "customer_name",
              "father_name", "mother_name", "nominee")),
    NameHint("dob", "Date of birth", HIGH, ("dob", "date_of_birth", "birth_date", "birthdate", "birthday")),
    NameHint("address", "Postal address", MEDIUM,
             ("address", "addr", "street", "address_line1", "address_line2", "pincode", "pin_code", "zip", "postcode")),
    NameHint("gender", "Gender", MEDIUM, ("gender", "sex")),
    NameHint("account_number", "Bank account number", HIGH,
             ("account_no", "account_number", "acct_no", "acc_no", "bank_account", "accountnumber")),
    NameHint("ip_address", "IP address or device id", LOW, ("ip", "ip_address", "device_id", "imei", "mac_address")),
    NameHint("location", "Precise location", MEDIUM, ("latitude", "longitude", "lat", "lng", "lon", "geo", "gps")),
    NameHint("health", "Health data", HIGH,
             ("diagnosis", "disease", "medical", "health", "blood_group", "blood_type", "prescription", "allergy",
              "medication", "medicine", "symptoms", "lab_result", "lab_results", "hiv_status",
              "pregnancy", "disability", "vaccination", "condition_name", "clinical_notes")),
    NameHint("medical_record", "Medical record or patient ID", HIGH,
             ("mrn", "medical_record_number", "medical_record_no", "patient_id", "patient_no", "patient_number",
              "uhid", "abha", "abha_number", "abha_id", "health_id")),
    NameHint("diagnosis_code", "Diagnosis code", HIGH,
             ("icd", "icd10", "icd_10", "icd_code", "diagnosis_code", "dx_code", "dx")),
    NameHint("belief", "Religion or caste", HIGH, ("religion", "caste", "community", "tribe")),
    NameHint("biometric", "Biometric data", HIGH, ("fingerprint", "face_template", "iris", "biometric", "selfie")),
    NameHint("passport", "Passport number", HIGH, ("passport", "passport_no", "passport_number")),
]


def column_tokens(column: str) -> set[str]:
    c = re.sub(r"([a-z])([A-Z])", r"\1_\2", column).lower()
    parts = [p for p in re.split(r"[^a-z0-9]+", c) if p]
    return set(parts) | {"_".join(parts)}


def hints_for(column: str, hints) -> list[NameHint]:
    toks = column_tokens(column)
    return [h for h in hints if any(w in toks for w in h.words)]
