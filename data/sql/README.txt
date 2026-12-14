NOTE FOR THIS REPOSITORY (fta_server_android): the SQL is included here. data/sql/base holds
the From the Ashes database seed (the base population for empty databases), and data/sql/
archive, custom and updates hold the seed's runtime update history (Database/RuntimeSQL).
See ANDROID.md at the root of this repository.
--------------------------------------------------------------------------------------------

Core/module SQL is intentionally excluded from this code package.
Compilation does not require SQL. Import the separate matching Database seed
for a fresh installation, and copy Database/RuntimeSQL into the runtime folder.
Keep automatic database updates enabled as documented in Database/README.txt.
Existing realms use the cumulative update instead of the fresh seed.
