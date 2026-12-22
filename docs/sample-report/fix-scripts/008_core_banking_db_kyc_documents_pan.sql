-- SUGGESTED FIX for core_banking.db:kyc_documents . pan  (mask)
-- PrivacyHawk never runs this. Review it, test on a copy, take a backup, then run it yourself
-- or opt in to the Enterprise one-click fix (preview, approver, backup, undo).
-- 1. Backup
CREATE TABLE kyc_documents_backup AS SELECT * FROM kyc_documents;
-- 2. Mask in place (or create a masked view and restrict the base table instead)
UPDATE kyc_documents SET pan = 'XXXXXXXX' || SUBSTR(pan, -4) WHERE pan IS NOT NULL;
