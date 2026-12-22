# Fix guide

PrivacyHawk suggests a fix for every finding, with the reason and a script to review. It never runs the
script. A fix is applied only if you choose to: run the script yourself after testing it on a copy, or, on
Enterprise, opt in to one-click fixes (preview, named approver, backup, undo, audit entry).

These notes are guidance to support your compliance work, not legal advice.

## What each fix means

- **Mask**: hide all but the last few characters. Reversible only from a backup.
- **Tokenize**: replace the value with a token (a salted hash or your vault's token). Keep the salt or vault key in your secrets store.
- **Encrypt**: column or storage encryption with keys in your KMS.
- **Minimise**: keep less: drop the column, or store an age band or city instead.
- **Redact**: remove identifiers written inside free text.
- **Restrict**: limit who can read it.
- **Erase** (keep-until): delete or anonymise rows past their keep-until date, once no legal hold applies.

## Why: the law behind each fix

### India (DPDP)

- **security**: DPDP Act 2023 s.8(5): reasonable security safeguards; DPDP Rules 2025 r.6 names masking, obfuscation, encryption and virtual tokens.
- **minimise**: DPDP Act 2023 s.4 and s.6: process only what a lawful, stated purpose needs.
- **consent**: DPDP Act 2023 s.6: consent must be free, specific and for a stated purpose.
- **retention**: DPDP Act 2023 s.8(7) and DPDP Rules 2025 r.8: erase once the purpose is served.
- **children**: DPDP Act 2023 s.9 and DPDP Rules 2025 r.10: verifiable parental consent for under-18s.

### EU and UK (GDPR)

- **security**: GDPR Art. 32: security of processing, including pseudonymisation and encryption; Art. 25: data protection by design.
- **minimise**: GDPR Art. 5(1)(c): data minimisation.
- **consent**: GDPR Art. 9: special categories need explicit consent or another Art. 9(2) condition.
- **retention**: GDPR Art. 5(1)(e): storage limitation; Art. 17: right to erasure.
- **children**: GDPR Art. 8: a parent's consent for children's online services, under 13 to 16 by country.

### Other laws

- **security**: Most privacy laws require reasonable security for personal data (for example CCPA 1798.150, UK GDPR Art. 32, Singapore PDPA s.24).
- **minimise**: Collect and keep only what a stated purpose needs.
- **consent**: Sensitive data generally needs explicit consent.
- **retention**: Don't keep personal data longer than its purpose needs (for example PDPA s.25).
- **children**: Children's data needs a parent's consent under most laws (for example COPPA in the US).

## By kind of data

<a id="aadhaar"></a>
### aadhaar

**Suggested fix (tokenize)**: Replace the Aadhaar number with a token or reference ID; show at most the last 4 digits.

UIDAI's Aadhaar rules expect numbers to be masked or kept in an Aadhaar Data Vault.

<a id="account_number"></a>
### account_number

**Suggested fix (encrypt)**: Encrypt the account number at rest and mask it to the last 4 in screens and exports.

<a id="address"></a>
### address

**Suggested fix (minimise)**: Keep the full address only for delivery and KYC; use city or PIN code elsewhere.

<a id="belief"></a>
### belief

**Suggested fix (consent)**: Remove unless a clear purpose and explicit consent exist.

<a id="biometric"></a>
### biometric

**Suggested fix (encrypt)**: Keep templates, not raw images, encrypted and separate; confirm consent.

<a id="card"></a>
### card

**Suggested fix (tokenize)**: Never store full card numbers outside your payment provider: replace with the provider's token and keep the last 4 digits.

PCI DSS and RBI's card tokenisation rules also apply.

<a id="dob"></a>
### dob

**Suggested fix (minimise)**: Store an age band or year where the full date isn't needed; check for children (see the notes).

<a id="email"></a>
### email

**Suggested fix (mask)**: Mask the email (first letter and domain only) in analytics and exports; keep the full address only where you contact people.

<a id="gender"></a>
### gender

**Suggested fix (minimise)**: Collect only if a purpose needs it.

<a id="gstin"></a>
### gstin

**Suggested fix (restrict)**: Treat as personal when the business is a sole proprietor (the GSTIN contains their PAN); restrict access.

<a id="health"></a>
### health

**Suggested fix (encrypt)**: Encrypt, restrict to named roles, and confirm consent for this purpose.

<a id="iban"></a>
### iban

**Suggested fix (encrypt)**: Encrypt the account number at rest and mask it to the last 4 in screens and exports.

<a id="ifsc"></a>
### ifsc

**Suggested fix (review)**: Not personal alone; check that it isn't stored next to an unmasked account number.

<a id="ip_address"></a>
### ip_address

**Suggested fix (minimise)**: Truncate IPs or keep device IDs for a short, set period.

<a id="location"></a>
### location

**Suggested fix (minimise)**: Round coordinates or keep precise location only with consent and for a short period.

<a id="nhs"></a>
### nhs

**Suggested fix (encrypt)**: Encrypt NHS numbers and restrict access to care teams.

<a id="nino"></a>
### nino

**Suggested fix (tokenize)**: Replace the National Insurance number with a token.

<a id="nric"></a>
### nric

**Suggested fix (mask)**: Mask the NRIC/FIN to the last 3 digits and letter, as Singapore's PDPC advises; don't use it as a customer key.

<a id="pan"></a>
### pan

**Suggested fix (mask)**: Mask PAN to the last 4 characters wherever the full number isn't needed; restrict who can read the full value.

<a id="passport"></a>
### passport

**Suggested fix (tokenize)**: Replace the passport number with a token after verification.

<a id="passport_in"></a>
### passport_in

**Suggested fix (tokenize)**: Replace the passport number with a token after verification; keep the original only in the KYC store.

<a id="person_name"></a>
### person_name

**Suggested fix (minimise)**: Keep names only where you deal with the person; drop or pseudonymise them in analytics.

<a id="phone_in"></a>
### phone_in

**Suggested fix (mask)**: Mask the mobile number outside the teams that call customers; drop it from analytics and exports that don't need it.

<a id="phone_intl"></a>
### phone_intl

**Suggested fix (mask)**: Mask the phone number outside the teams that need it.

<a id="phone_us"></a>
### phone_us

**Suggested fix (mask)**: Mask the phone number outside the teams that need it.

<a id="ssn"></a>
### ssn

**Suggested fix (tokenize)**: Replace the SSN with a token; keep the last 4 at most.

<a id="upi"></a>
### upi

**Suggested fix (mask)**: Mask the UPI ID; keep it only where payments need it.

<a id="voter_id"></a>
### voter_id

**Suggested fix (tokenize)**: Replace the voter ID with a token; you rarely need the number after verification.

<a id="retention"></a>
### retention (keep-until)

**Suggested fix (erase)**: Erase or anonymise rows past their keep-until date after checking no legal hold applies. Drop any backup you take once checked, or the erased rows live on in it.
