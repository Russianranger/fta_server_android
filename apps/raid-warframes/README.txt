Dark Portal Warframes, database readiness and Shaman tuning - 2026-10-12

Battle for the Dark Portal supplies encounter-owned, single-pilot vehicles near
Marshal Auric. Map 902 has one level-60 chassis (999132); map 901 has two
level-70 chassis (999133). They use the existing converted Warframe assets and
native vehicle 4900. No model, texture, particle or sound replacement is needed.

                            Level 60 / personal      Level 70 raid
Judgment Blast              1,600                    1,725
Purifying Flame per tick    400                      650
Crusader Leap landing       2,000                    2,250

Both raid variants use the same configured health and Stamina contribution:
currently 20,000 + 10 health per point of the pilot's Stamina. Re-entering keeps
the vehicle's health percentage. Exiting leaves a living raid chassis available;
death removes it, and an assault reset/restart replaces it. Defeating the final
commander removes the remaining vehicles. They do not count as defenders or
as summoned adventurer assistance. Flight remains disabled for raid chassis.

Purifying Flame now rejects movement and roots the chassis during its 2.5-second
channel. Completion, cancellation and exiting release the root. The existing
no-pushback channel flags remain. These rules also apply to personal Warframes.
Eight ticks occur at the existing 300ms interval. Raid chassis have no duration timer.
The stronger raid spells use unique IDs 977104-977109; existing personal spell
IDs and the native spell-click/vehicle-control protocol are retained.

Fire Nova's nine damage helpers (979510-979518) have 15% lower base/dice damage
and per-level growth. Spell-power scaling is unchanged. Earthquake's five ranks
(883258-883262) have 10% higher base damage and 6.6% spell-power scaling per tick
instead of 6%. Their existing trainer, talent and target rules are unchanged.
Only the fourteen pre-existing SQL spell overrides are updated; new raid spells
are supplied by Spell.dbc without duplicate SQL overrides.

Launcher Start All now queries a real table in each configured auth, character
and world database on a worker thread. It requires two successful checks and
at least five seconds before starting authserver, followed by worldserver.
Failed checks reset readiness. Configuration/library failures and a two-minute
timeout cancel startup. Credentials are read from existing server configs and
are never put in command lines or logs. The current launcher source is under
F:\Desktop\Dinklepack\Source\DinkleLauncher (version 1.8.32). launcher.patch
records the scoped changes against its previous version; the older repository
tools/DinkleLauncher receives the same startup logic without replacing it with
the unrelated, newer source tree.

release.py prepares per-target DBC changes and rollback copies, checks SQL in
temporary tables twice, then merges client Spell.dbc members under shared
archive leases. It validates unrelated DBC records and unrelated compressed
archive blocks. Preparation and installation intentionally reject collisions
and stale preimages; do not rerun them against an already installed release.

Delivery roots:
- Servers: F:\Desktop\Dinklepack, G:\From_The_Ashes_Repack,
  G:\From_The_Ashes_Repack_Updates.
- Clients: G:\WoW Stuff\ChromieCraft_3.3.5a, G:\From_The_Ashes_Client,
  G:\From_The_Ashes_Client_Updates (Data\Patch-I.mpq).
- Maintained Spell Editor import/export Spell.dbc copies.
- Server Source/AzerothCore and Source/DinkleLauncher mirrors; runtime SQL
  under Data/data/sql/updates/db_world, authored only in pending_db_world.

Evidence and rollback are outside deployment roots:
G:\Codex_Workspace\DeploymentArtifacts\Raid_Warframes_Startup_20261012

Validation uses actual build-12340 network sessions with disposable characters
in private instances. native_check.py checks chassis counts, boarding, ability
bars, damage before resistance, health/Stamina, exit/re-entry, channel roots
and leap/control restoration. The existing personal-vehicle regression harness
checks expiry, death, teleport, logout, melee and Vindication as well.
These tests do not render the client. Visual quality, sound and full encounters
with ten/twenty-five players still require a normal in-game playtest.
