-- SUGGESTED FIX, review only. PrivacyHawk never runs this.
CREATE TABLE payments_erase_backup AS SELECT * FROM payments WHERE paid_on < '2018-12-24';
DELETE FROM payments WHERE paid_on < '2018-12-24';
-- Drop the backup once you've checked the result, or the erased rows live on in it.
