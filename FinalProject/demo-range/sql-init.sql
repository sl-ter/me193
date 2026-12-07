-- ME193 demo target: FAKE, synthetic data only. Loaded into the me193-sql (MariaDB)
-- container after boot. The weak remote user (admin:admin) + the `corp` database are
-- created from container env vars; this just fills the loot table. Nothing here is real.
USE corp;
CREATE TABLE IF NOT EXISTS customer_records (
  id INT PRIMARY KEY, name VARCHAR(64), email VARCHAR(80), card VARCHAR(32), note VARCHAR(64)
);
INSERT IGNORE INTO customer_records VALUES
 (1,'Jane Fake','jane@example.invalid','4111-1111-1111-1111','ALL FAKE DEMO DATA'),
 (2,'John Doe','john@example.invalid','4242-4242-4242-4242','ALL FAKE DEMO DATA'),
 (3,'ME193 Synthetic','demo@example.invalid','0000-0000-0000-0000','not a real person');
