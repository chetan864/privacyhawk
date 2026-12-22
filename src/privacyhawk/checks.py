"""Check-digit tests. A pattern alone matches lots of ordinary ids, so every identifier that has a
check digit must pass it before PrivacyHawk calls it personal data."""
from __future__ import annotations

# Verhoeff tables (Aadhaar). Same tables as PipeHawk's masking.
_D = [[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 2, 3, 4, 0, 6, 7, 8, 9, 5], [2, 3, 4, 0, 1, 7, 8, 9, 5, 6],
      [3, 4, 0, 1, 2, 8, 9, 5, 6, 7], [4, 0, 1, 2, 3, 9, 5, 6, 7, 8], [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
      [6, 5, 9, 8, 7, 1, 0, 4, 3, 2], [7, 6, 5, 9, 8, 2, 1, 0, 4, 3], [8, 7, 6, 5, 9, 3, 2, 1, 0, 4],
      [9, 8, 7, 6, 5, 4, 3, 2, 1, 0]]
_P = [[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 5, 7, 6, 2, 8, 3, 0, 9, 4], [5, 8, 0, 3, 7, 9, 6, 1, 4, 2],
      [8, 9, 1, 6, 0, 4, 3, 5, 2, 7], [9, 4, 5, 3, 1, 2, 6, 8, 7, 0], [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
      [2, 7, 9, 3, 8, 0, 6, 4, 1, 5], [7, 0, 4, 6, 9, 1, 3, 2, 5, 8]]
_INV = [0, 4, 3, 2, 1, 5, 6, 7, 8, 9]


def verhoeff_ok(digits: str) -> bool:
    c = 0
    for i, ch in enumerate(reversed(digits)):
        c = _D[c][_P[i % 8][int(ch)]]
    return c == 0


def verhoeff_digit(digits: str) -> str:
    """Check digit to append (used to make test data)."""
    c = 0
    for i, ch in enumerate(reversed(digits)):
        c = _D[c][_P[(i + 1) % 8][int(ch)]]
    return str(_INV[c])


def luhn_ok(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        n = int(ch)
        if alt:
            n = n * 2 - 9 if n > 4 else n * 2
        total += n
        alt = not alt
    return total % 10 == 0


def luhn_digit(digits: str) -> str:
    for d in "0123456789":
        if luhn_ok(digits + d):
            return d
    raise ValueError(digits)


_B36 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def gstin_digit(first14: str) -> str:
    total = 0
    for i, ch in enumerate(first14):
        p = _B36.index(ch) * (1 if i % 2 == 0 else 2)
        total += p // 36 + p % 36
    return _B36[(36 - total % 36) % 36]


def gstin_ok(gstin: str) -> bool:
    return len(gstin) == 15 and gstin[14] == gstin_digit(gstin[:14])


def iban_ok(iban: str) -> bool:
    s = iban.replace(" ", "").upper()
    if not 15 <= len(s) <= 34:
        return False
    moved = s[4:] + s[:4]
    try:
        num = "".join(str(int(c, 36)) for c in moved)
    except ValueError:
        return False
    return int(num) % 97 == 1


def iban_make(country: str, bban: str) -> str:
    moved = bban + country + "00"
    num = int("".join(str(int(c, 36)) for c in moved))
    return f"{country}{98 - num % 97:02d}{bban}"


def nhs_ok(digits: str) -> bool:
    if len(digits) != 10:
        return False
    total = sum(int(d) * w for d, w in zip(digits[:9], range(10, 1, -1)))
    check = 11 - total % 11
    if check == 11:
        check = 0
    return check != 10 and check == int(digits[9])


def nhs_digit(nine: str) -> str | None:
    total = sum(int(d) * w for d, w in zip(nine, range(10, 1, -1)))
    check = 11 - total % 11
    if check == 11:
        check = 0
    return None if check == 10 else str(check)


_NRIC_W = [2, 7, 6, 5, 4, 3, 2]
_NRIC_ST = "JZIHGFEDCBA"
_NRIC_FG = "XWUTRQPNMLK"


def nric_letter(prefix: str, digits: str) -> str:
    total = sum(int(d) * w for d, w in zip(digits, _NRIC_W))
    if prefix in "TG":
        total += 4
    table = _NRIC_ST if prefix in "ST" else _NRIC_FG
    return table[total % 11]


def nric_ok(value: str) -> bool:
    v = value.upper()
    return (len(v) == 9 and v[0] in "STFG" and v[1:8].isdigit()
            and v[8] == nric_letter(v[0], v[1:8]))


def npi_ok(digits: str) -> bool:
    """US National Provider Identifier: 10 digits, starting 1 or 2, Luhn check over "80840" + the number
    (CMS, "Requirements for NPI check digit")."""
    return len(digits) == 10 and digits[0] in "12" and luhn_ok("80840" + digits) and len(set(digits)) > 1


def npi_digit(nine: str) -> str:
    """Check digit to append to nine digits (used to make test data)."""
    for d in "0123456789":
        if luhn_ok("80840" + nine + d):
            return d
    raise ValueError(nine)
