-- SUGGESTED FIX for core_banking.db:intl_customers . nhs_number  (encrypt)
-- PrivacyHawk never runs this. Review it, test on a copy, take a backup, then run it yourself
-- or opt in to the Enterprise one-click fix (preview, approver, backup, undo).
-- 1. Backup
CREATE TABLE intl_customers_backup AS SELECT * FROM intl_customers;
-- 2. Replace with a salted token (set the salt from your secrets store, never inline).
--    For encryption use your platform's column encryption or KMS instead.
UPDATE intl_customers SET nhs_number = 'TOKEN-' || hex(randomblob(8)) WHERE nhs_number IS NOT NULL;
