-- SUGGESTED FIX, review only. PrivacyHawk never runs this.
CREATE TABLE customers.csv_erase_backup AS SELECT * FROM customers.csv WHERE last_active < '2023-12-23';
DELETE FROM customers.csv WHERE last_active < '2023-12-23';
-- Drop the backup once you've checked the result, or the erased rows live on in it.
