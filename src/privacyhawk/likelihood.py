"""How sure each finding is, on the five-step scale Google's Sensitive Data Protection uses:
VERY_UNLIKELY, UNLIKELY, POSSIBLE, LIKELY, VERY_LIKELY.

Google raises or lowers a finding's likelihood with hotword rules: words near the match that make
it more or less likely to be what it looks like. In a table the nearest words are the column's own
name. So a 12-digit number in a column called aadhaar_no goes up one step, and the same number in
a column called order_id or txn_ref goes down one step (likely an order or transaction number that
happens to look like an ID).

It only changes how sure the report says a finding is, and lets you sort or filter by it. It never
drops a finding and never acts on your data. Nothing leaves your machine."""
from __future__ import annotations

from .detectors import column_tokens

LEVELS = ("VERY_UNLIKELY", "UNLIKELY", "POSSIBLE", "LIKELY", "VERY_LIKELY")

# Column-name words that make a value match more likely to be that identifier.
HOTWORDS = {
    "aadhaar": {"aadhaar", "aadhar", "uid", "uidai"},
    "pan": {"pan", "pan_no", "pan_number", "tax_id"},
    "phone_in": {"phone", "mobile", "mob", "contact", "msisdn", "whatsapp", "cell"},
    "phone_intl": {"phone", "mobile", "contact", "msisdn", "cell", "tel"},
    "phone_us": {"phone", "mobile", "contact", "cell", "tel"},
    "email": {"email", "mail", "e_mail", "login", "username"},
    "upi": {"upi", "vpa", "upi_id"},
    "card": {"card", "cc", "card_no", "card_number", "pan_card"},
    "iban": {"iban", "account", "bank"},
    "ssn": {"ssn", "social", "tin"},
    "gstin": {"gstin", "gst", "gst_no"},
    "voter_id": {"voter", "epic"},
    "passport_in": {"passport"},
    "abha": {"abha", "health_id", "healthid"},
    "npi": {"npi", "provider", "doctor", "physician"},
    "nino": {"nino", "ni", "national_insurance"},
    "nhs": {"nhs", "patient"},
    "nric": {"nric", "fin"},
}
# Column-name words that make a value match less likely to be personal data.
COLDWORDS = {"order", "txn", "transaction", "invoice", "ref", "reference", "sku", "product", "item", "batch",
             "hash", "checksum", "sha", "md5", "uuid", "guid", "trace", "span", "request", "build", "version",
             "test", "dummy", "sample", "fake", "mock"}


def base(evidence: str, share: float, threshold: float) -> int:
    if evidence == "your rule":
        return 4
    if evidence == "values":
        return 4 if share >= 0.9 else 3 if share >= threshold else 2
    if evidence == "column name":
        return 2
    return 2 if share >= 0.05 else 1          # free text


def rate(kind: str, column: str, evidence: str, share: float, threshold: float) -> tuple[str, str]:
    """(level, why) for one finding."""
    lvl = base(evidence, share, threshold)
    toks = column_tokens(column)
    why = [f"{evidence}" + (f", {share:.0%} of values" if evidence in ("values", "free text") else "")]
    if evidence in ("values", "free text"):
        hot = toks & HOTWORDS.get(kind, set())
        cold = toks & COLDWORDS
        if hot and not cold:
            lvl += 1
            why.append(f"column name says so ({sorted(hot)[0]}): one step up")
        elif cold and not hot:
            lvl -= 1
            why.append(f"column name points elsewhere ({sorted(cold)[0]}): one step down")
    lvl = max(0, min(4, lvl))
    return LEVELS[lvl], "; ".join(why)


def at_least(level: str, minimum: str) -> bool:
    return LEVELS.index(level) >= LEVELS.index(minimum)


def apply(findings, threshold: float) -> None:
    for f in findings:
        f.likelihood, f.likelihood_why = rate(f.kind, f.column, f.evidence, f.share, threshold)
