-- Run once as a MySQL administrator (MySQL Workbench or the mysql command line).
CREATE DATABASE IF NOT EXISTS postventa CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'postventa'@'localhost' IDENTIFIED BY 'postventa_pass';
GRANT ALL PRIVILEGES ON postventa.* TO 'postventa'@'localhost';
-- Django needs to create a temporary test database when running the tests:
GRANT ALL PRIVILEGES ON `test\_postventa`.* TO 'postventa'@'localhost';
FLUSH PRIVILEGES;
