NOTE FOR THIS REPOSITORY (fta_server_android)
The seed is not in acore_auth, acore_characters and acore_world folders beside these helpers.
It is in AzerothCore's own layout, where authserver, worldserver and dbimport populate empty
databases from it by themselves (Updates.AutoSetup):
  data/sql/base/db_auth, data/sql/base/db_characters, data/sql/base/db_world
The contents of RuntimeSQL are already under data/sql (archive, custom, updates), so
SourceDirectory is the root of this tree. The helpers here read those folders by default;
--database-root / -DatabaseRoot takes the folder that holds db_auth, db_characters and
db_world. Three large world tables are split into table-<name>.partNN.sql files to stay under
GitHub's 100 MB file limit; they import in name order like every other table file.
See ANDROID.md at the root of this repository.
--------------------------------------------------------------------------------------------

FROM THE ASHES - DATABASE SEED FOR SOURCE USERS

FRESH INSTALL ONLY. THIS IS NOT AN UPDATE FOR AN EXISTING REALM.

These are fully populated exports of the supplied database seed, not merely
CREATE TABLE definitions. The raw table-*.sql files contain DROP TABLE and
replacement rows, including seed accounts and characters. Importing them over
an existing realm would replace the data in those tables. Use the separately
published Repack Updates package to preserve existing players and progress.

Place this Database directory beside the AzerothCore_Windows and
AzerothCore_Linux source directories. Keep these helper files in Database with:

  acore_auth/table-*.sql
  acore_characters/table-*.sql
  acore_world/table-*.sql
  acore_world/trigger-*.sql

Use a compatible MySQL server (the export is MySQL 8.4). The MySQL client CLI
must be installed locally or supplied with --mysql / -MysqlPath. MariaDB
compatibility is not asserted. The import user needs CREATE, table/data, and
TRIGGER privileges. Helpers connect to your existing MySQL service; they do
not install or start a service, run a game server, or create a MySQL user.

WINDOWS

  Import-Database.bat -MysqlPath "C:\MySQL\bin\mysql.exe" -Username root

Optional connection settings: -Server 127.0.0.1 -Port 3306
Check files without connecting: Import-Database.bat -ValidateOnly
PowerShell 5.1 or later is required. A password is prompted securely.

LINUX

  chmod +x import-database.sh
  ./import-database.sh --mysql /usr/bin/mysql --user root

Optional connection settings: --host 127.0.0.1 --port 3306
Check files without connecting: ./import-database.sh --validate-only
Bash is required. A password is prompted securely from the terminal.

The helpers preflight ALL three databases before changing any of them. They
refuse any target containing tables/views. They create missing databases,
then import all table files in filename order, then all trigger files. The
password is held only in a restricted temporary client-options file and is
removed when the helper exits. It is never passed as a command-line password.
Unrelated MySQL option files and login-path files are excluded for the import,
so a user's older local client defaults cannot redirect the target connection.

INTENTIONAL RESTORE ONLY

Windows -AllowRestoreNonEmpty and Linux --allow-restore-nonempty explicitly
permit replacing the supplied tables and rows in nonempty databases. This
is destructive restore, never an update. It does not delete unknown tables
absent from this seed. Create a backup yourself before any intentional restore.
An interrupted import is partial; correct the error and intentionally restore
the fresh installation again. Do not point this helper at a player's realm.

CORE AUTO-SETUP

authserver/worldserver can create an absent database when Updates.AutoSetup=1,
the corresponding Updates.EnableDatabases bit is enabled, the MySQL CLI is
available, and its DB user has permission. They populate an empty database
only from SourceDirectory/data/sql/base/db_auth, db_characters and db_world.
They do not discover this sibling Database folder and do not reconstruct
custom/module data from C++ source. Therefore import this seed explicitly with
the helper before starting the compiled source package. Keep updater receipt
tables from the seed; deleting them can cause old migrations to run again.

Configure LoginDatabaseInfo, CharacterDatabaseInfo and WorldDatabaseInfo in
your server configs to the imported databases. Provide your own MySQL login;
the source configs intentionally have placeholder database passwords.

AFTER IMPORT - KEEP AUTOMATIC DATABASE UPDATES ENABLED

Configure DatabaseInfo connections using your own MySQL account. The portable
source configs contain CHANGE_ME database-credential placeholders, while
gameplay settings use the actual Dinklepack values.

The Database download includes RuntimeSQL/Data/data/sql for this matching
fresh seed. Copy the CONTENTS of RuntimeSQL into the compiled server's runtime
directory, alongside its matching Data/dbc, maps, mmaps and vmaps assets. The
code folders still intentionally omit core/module SQL; RuntimeSQL supplies the
runtime update history and current release guards separately from the source.
Do this only for a fresh seed installation, not over an existing player realm.

Keep SourceDirectory = "Data". Keep these Dinklepack updater settings enabled:

  authserver.conf:  Updates.EnableDatabases = 1
  worldserver.conf: Updates.EnableDatabases = 7
  both configs:    Updates.AutoSetup = 1

Set MySQLExecutable to your local mysql CLI if it is not found automatically
(for example /usr/bin/mysql on Linux, or mysql/bin/mysql.exe in the Windows
repack). EnableDatabases selects which databases the core maintains; AutoSetup
does not replace this explicit import of the custom seed. The servers cannot
invent custom world content from C++ or discover the sibling seed by themselves.
Do not disable updates or delete updater/fta_release_updates receipts to
bypass a failed migration. Keep receipts supplied by the seed.

For later updates, back up the databases and current configs first. Published
repack configs use Dinklepack defaults. Compare saved/new configs in Notepad++
with Compare/ComparePlus and manually restore your own connection settings,
network settings, paths, rates and preferences while retaining new options and
the enabled database-updater settings. Use the cumulative update for an
existing realm; never import this fresh seed over players' databases.
