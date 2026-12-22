-- SUGGESTED FIX for core_banking.db:intl_customers . phone  (mask)
-- PrivacyHawk never runs this. Review it, test on a copy, take a backup, then run it yourself
-- or opt in to the Enterprise one-click fix (preview, approver, backup, undo).
-- 1. Backup
CREATE TABLE intl_customers_backup AS SELECT * FROM intl_customers;
-- 2. Mask in place (or create a masked view and restrict the base table instead)
UPDATE intl_customers SET phone = 'XXXXXXXX' || SUBSTR(phone, -3) WHERE phone IS NOT NULL;
