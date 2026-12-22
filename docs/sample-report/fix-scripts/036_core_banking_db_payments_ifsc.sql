-- SUGGESTED FIX for core_banking.db:payments . ifsc  (review)
-- PrivacyHawk never runs this. Review it, test on a copy, take a backup, then run it yourself
-- or opt in to the Enterprise one-click fix (preview, approver, backup, undo).
-- 1. Backup
CREATE TABLE payments_backup AS SELECT * FROM payments;
-- 2. Mask in place (or create a masked view and restrict the base table instead)
UPDATE payments SET ifsc = 'XXXXXXXX' || SUBSTR(ifsc, -4) WHERE ifsc IS NOT NULL;
