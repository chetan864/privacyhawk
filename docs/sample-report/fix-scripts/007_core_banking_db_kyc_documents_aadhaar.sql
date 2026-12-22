-- SUGGESTED FIX for core_banking.db:kyc_documents . aadhaar  (tokenize)
-- PrivacyHawk never runs this. Review it, test on a copy, take a backup, then run it yourself
-- or opt in to the Enterprise one-click fix (preview, approver, backup, undo).
-- 1. Backup
CREATE TABLE kyc_documents_backup AS SELECT * FROM kyc_documents;
-- 2. Replace with a salted token (set the salt from your secrets store, never inline).
--    For encryption use your platform's column encryption or KMS instead.
UPDATE kyc_documents SET aadhaar = 'TOKEN-' || hex(randomblob(8)) WHERE aadhaar IS NOT NULL;
