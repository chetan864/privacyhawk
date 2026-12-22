-- SUGGESTED FIX for core_banking.db:payments . card_number  (tokenize)
-- PrivacyHawk never runs this. Review it, test on a copy, take a backup, then run it yourself
-- or opt in to the Enterprise one-click fix (preview, approver, backup, undo).
-- 1. Backup
CREATE TABLE payments_backup AS SELECT * FROM payments;
-- 2. Replace with a salted token (set the salt from your secrets store, never inline).
--    For encryption use your platform's column encryption or KMS instead.
UPDATE payments SET card_number = 'TOKEN-' || hex(randomblob(8)) WHERE card_number IS NOT NULL;
