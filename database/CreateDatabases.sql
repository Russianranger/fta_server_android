-- FRESH INSTALL DATABASE CONTAINERS ONLY. This does not create users or change existing databases.
-- Use Import-Database.ps1 / import-database.sh to import the supplied table and trigger files.
-- Those helpers refuse databases containing tables unless destructive restore is explicitly requested.
CREATE DATABASE IF NOT EXISTS `acore_auth` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE IF NOT EXISTS `acore_characters` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE IF NOT EXISTS `acore_world` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
