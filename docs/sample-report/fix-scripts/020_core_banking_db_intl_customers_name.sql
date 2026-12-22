-- SUGGESTED FIX for core_banking.db:intl_customers . name  (minimise)
-- PrivacyHawk never runs this. Review it, test on a copy, take a backup, then run it yourself
-- or opt in to the Enterprise one-click fix (preview, approver, backup, undo).
-- Check which jobs and people read this column before removing it:
SELECT COUNT(*) FROM intl_customers WHERE name IS NOT NULL;
-- If no purpose needs it:
-- ALTER TABLE intl_customers DROP COLUMN name;
