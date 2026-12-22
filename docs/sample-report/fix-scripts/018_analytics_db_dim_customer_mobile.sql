-- SUGGESTED FIX for analytics.db:dim_customer . mobile  (mask)
-- PrivacyHawk never runs this. Review it, test on a copy, take a backup, then run it yourself
-- or opt in to the Enterprise one-click fix (preview, approver, backup, undo).
-- 1. Backup
CREATE TABLE dim_customer_backup AS SELECT * FROM dim_customer;
-- 2. Mask in place (or create a masked view and restrict the base table instead)
UPDATE dim_customer SET mobile = 'XXXXXXXX' || SUBSTR(mobile, -3) WHERE mobile IS NOT NULL;
