-- SUGGESTED FIX for analytics.db:dim_customer . full_name  (minimise)
-- PrivacyHawk never runs this. Review it, test on a copy, take a backup, then run it yourself
-- or opt in to the Enterprise one-click fix (preview, approver, backup, undo).
-- Check which jobs and people read this column before removing it:
SELECT COUNT(*) FROM dim_customer WHERE full_name IS NOT NULL;
-- If no purpose needs it:
-- ALTER TABLE dim_customer DROP COLUMN full_name;
