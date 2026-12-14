# Well of Eternity: teleport, blade and Mannoroth

Azshara rolls a 25% teleport chance before each Glacial Ray warning. A successful roll chooses uniformly
between her two other positions: her database home and the two supplied terrace positions. Positions
within five yards are excluded. Native teleport visual 64446 plays on arrival. All five ray origins,
telegraphs, orientations and strict damage lanes are captured after teleporting. The wipe boundary stays
anchored to the terrace, rather than moving with her. The accepted 920089 -> 920090 chain, five-yard width,
100-yard reach, 650 base damage and Arcane Bomb behavior are preserved.

Varo'then's private static blade M2 and its SKIN spatial centers rotate 180 degrees about Y. The model keeps
its floor contact and height, with the point down and hilt up. UVs, textures, transparency, triangle winding,
materials, weights and animation tracks remain byte-exact. The native model contract validates the resulting
model and skin. A known-hash guard makes preparation safe to rerun after this rotation is deployed.

Mannoroth applies Withering Flames (939147) every 15 seconds: healing received falls by 3% per stack,
up to 22 stacks (66%). Fel Fire Nova (939148) fires every 20 seconds, for 4,500 base Fire damage in a
100-yard radius. Native resistance/absorption rules still apply. Both mechanics target players and their
NPCBots, excluding allied story actors. The debuff clears on wipe/death; its periodic lifecycle check also
removes it when its caster or instance is lost. The cast link 939148 -> 977016 (type 0) supplies one cosmetic
nova, not one visual per victim. No new spell_dbc overrides are inserted; the pre-existing 977016 override
is retained unchanged.

When the blade actually reaches Mannoroth, Pierced Armor (939149) increases damage taken from all schools
by 100% for 60 seconds. It starts after the existing blade-impact burst and clears on encounter reset.
Only the two blade-use instructions remain as Mannoroth encounter raid warnings. Spoken dialogue and
Azshara's Glacial Ray warnings remain.

Firestorm now creates four curved arms of ten dangerous fel circles, each with a five-yard radius.
Circle centers start ten yards from Mannoroth and advance eight yards per step, bending 0.2 radians per step.
All warnings appear together; the inner four explode after three seconds, then each outward step follows
one second later. The last four explode at twelve seconds. Floor positions and damage phase are captured, so moving
Mannoroth or crossing the phase threshold does not change an announced hazard. A failed warning spawn
does not cause an invisible hit. Wipe, reset, death and replacement cancel pending warnings and impacts.

Native Spell.dbc owns damage: 939150 deals 5,125 base Fire damage; 939151 deals 6,500 in the final stage
below 30% health (the existing internal portal phase). Both use native five-yard radius row 8. Their
EFFECT_ALL destination filter retains only players and owned NPCBots within the marked circle. The existing
Firestorm cadence remains: first at nine seconds, then every 18 seconds, or 13 seconds below 30%.
Private visual/kit/effect rows 939150 reuse the installed fel explosion model, scaled from 0.12 to 0.10
to reduce its six-yard radius to five. The original visual rows, M2, SKIN, textures and alpha are untouched.

Demon waves start eight seconds into combat, then repeat every 32 seconds (21 seconds below 30%).
The existing caps of six/nine living riftguards remain. Demons emerge from three encounter-owned portal
objects using the supplied 7fx_felportal model at quarter scale. Its native conversion uses the production
WarcraftXL converter and 32-bit material rebuild. All eight BLPs remain byte-exact, including alpha.
The geometry, UVs and animation tracks are retained; native material/particle layouts, lookup arrays and
sequence hashing are repaired. Animated model bounds supply display culling. No helper NPCs are added.
Every portal is removed on wipe/death/reset.

Tyrande equips her existing Cataclysm bow (item 77364) and fires Lunar Shot (939152) every three seconds.
Its 6,500 base Arcane damage lives in Spell.dbc. Native NPC Shoot supplies the bow animation, projectile
and travel time. She targets living, visible, hostile riftguards owned by this Mannoroth encounter,
preferring nearby demons. Malfurion maintains Seal the Nether Portal (939153), a harmless native green-beam
channel directed at the first portal. It recovers if interrupted and stops when the portal or encounter ends.
Illidan's melee engagement, raid-participation requirement and ally-death failure rules remain.
Malfurion's existing dialogue explains why he cannot finish closing the breach while Mannoroth lives.

Reference: the supplied video at https://www.youtube.com/watch?v=5llJoLRkfVU&t=701s and the primary
AshamaneCore `boss_mannoroth.cpp` and `well_of_eternity.cpp` in its WellOfEternity scripts. The periodic demon
assault and Tyrande's three-second firing cadence inform this adaptation; custom raid tuning is preserved.

Run portal_assets.py, then mechanics_data.py to prepare the native spells and portal display.
The new migration supplies only Tyrande's equipment and the private portal object template. It creates no
spell_dbc rows. Verification records the SQL linter's generic template-deletion warning as an exception:
the SQL guide requires DELETE/INSERT and verification proves this private entry was previously absent.
Run mechanics.py verify, stage, build, publish, start and installed in order, with a committed source tree
before build. Publication requires WoW/WarcraftXLHost and worldserver closed and zero online characters.
The publisher checks preimages, preserves every unrelated compressed MPQ member and merges source hunks
into all three maintained server mirrors. Evidence and small member backups live outside deployment roots
under G:\WoW Stuff\Tools-master\Well_Of_Eternity_Mechanics_20261010\Allies. Earlier evidence remains in
Final and the parent folder. ZB receives the private portal assets and the missing bow texture dependency
in the client update tree. The corrected blade is protected from changes.
No full MPQ backup is created.

The Share folder contains exact source/SQL and Client_Loose members for MPQ import. Its DBCs match this
deployment; merge the owned rows when another installation has since changed those tables.

Validation covers the extracted production teleport/target/aura methods, native ray geometry at all three
origins, the production spiral methods with the native EventMap, DBC row preservation and tuning, model
structure/spatial-only changes, SQL idempotence and rollback, the full worldserver build, installed hashes
and clean server startup. In-game acceptance remains required: watch a teleport and five beams, inspect the
blade point-down and the 60-second vulnerability, verify the nova radius/visual/20-second cadence, confirm
3% debuff stacks and cleanup on a player and NPCBot, and dodge Firestorm's four arms as they explode outward.
Check demon arrivals before the blade, Tyrande's visible arrows and actual damage, Malfurion's sustained
channel, portal rendering and complete cleanup after a wipe.
