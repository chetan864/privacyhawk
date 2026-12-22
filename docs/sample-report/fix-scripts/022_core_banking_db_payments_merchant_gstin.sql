-- SUGGESTED FIX for core_banking.db:payments . merchant_gstin  (restrict)
-- PrivacyHawk never runs this. Review it, test on a copy, take a backup, then run it yourself
-- or opt in to the Enterprise one-click fix (preview, approver, backup, undo).
-- 1. Backup
CREATE TABLE payments_backup AS SELECT * FROM payments;
-- 2. Mask in place (or create a masked view and restrict the base table instead)
UPDATE payments SET merchant_gstin = 'XXXXXXXX' || SUBSTR(merchant_gstin, -4) WHERE merchant_gstin IS NOT NULL;
