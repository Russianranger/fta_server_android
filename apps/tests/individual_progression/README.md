# Individual Progression regression checks

These checks exercise code extracted directly from the current module and core. They compile a small C++20
fixture with fake engine collaborators, without configuring or building worldserver. The fixture covers all
14 default boss milestones, recipient groups, NPCBot and other final-hit actors, reward eligibility,
custom mappings, achievement and personal kill-criterion recovery, pending credit, deliberate rewinds,
explicit stage selection and progression scrolls. Colossus quests use the normal core kill-credit path;
the progression script must not force their completion.

Run from the repository root, with an output directory outside the repository:

```powershell
py apps/tests/individual_progression/verify_progression_credit.py --output-dir C:/Temp/ip-credit-tests
```

On Windows, the runner locates Visual Studio through `vswhere` or the `VSDEVCMD` environment variable.
On other hosts, it uses `CXX` or `c++`. Both paths require C++20 and treat fixture warnings as errors.
Add `--header-build-dir <existing-build-directory>` to syntax-check the four changed module translation
units and CharacterDatabase.cpp against the actual core headers and existing MSVC project metadata.
This optional check does not run CMake, generate object files, or link a server executable.

`verify_pending_sql.py` tests the actual migration and prepared statements in a disposable database:

```powershell
py apps/tests/individual_progression/verify_pending_sql.py `
  --mysql C:/path/to/mysql.exe --config C:/path/to/worldserver.conf --output-dir C:/Temp/ip-credit-sql
```

The SQL runner reads connection settings privately, checks the live character GUID column's type, and
creates a uniquely named test schema. It verifies migration idempotence, maximum pending credit,
conditional acknowledgement, transactional rollback and commit with the actual rewarded-quest SQL,
and character-deletion cleanup. It drops only the test schema it created. It requires permission to
create and drop databases; it never applies the migration to the configured live schema.

The fixtures do not simulate the entire server, database worker scheduling, or real combat. Passing
checks and real-header syntax validation still require a worldserver build and an in-game NPCBot boss
kill before runtime behavior is confirmed. Apply the pending character migration before starting a
server containing the new prepared statements. Commit and deploy the module and core changes together.

`verify_upstream_fixes.py` additionally extracts the current PvP rank methods, the real `Player::SetTitle`
and `Player::KilledMonsterCredit` methods, raid-quest classification, and the early teleport recovery guard.
It checks rank thresholds, repeated passes, stable achievements and tracking quests, independent post-Vanilla
options, legacy title recovery, configured threshold increases, both factions, and accepted raid objectives.
The teleport fixture covers the early guard; the remaining map restrictions still require gameplay testing.

```powershell
py apps/tests/individual_progression/verify_upstream_fixes.py --output-dir C:/Temp/ip-upstream-tests
```

`--generate-only` writes the fixture without invoking a compiler. `verify_no_weapon_glow.py` exercises the
associated transmog release's real saved override and visible-enchantment methods, including both weapons,
permanent/temporary visual suppression, real enchant preservation, restore, and viewer opt-out.
