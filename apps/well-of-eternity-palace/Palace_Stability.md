# Well of Eternity: magus helmets, Arcane Bomb and creature tuning

The three Enchanted Magus templates are 939021, 939022 and 939023. Their dressed outfits use male Night Elf
display 55 with helmet displays 103760, 103766 and 96257. All three helmets resolve to
`Item\ObjectComponents\Head\helm_cloth_pvpmage_c_02_nim.m2`.

## Helmet findings

The installed model had four empty type-0 texture filenames. Its particle emitters referenced the blank
slots 0 and 2. The original Legion model from the local CASC storage identifies the missing textures exactly:

| Slot | Original texture |
| --- | --- |
| 0 | Shield_IcecrownRaid_D_04Particle.blp |
| 2 | Shoulder_Leather_ZulAman_D_01_Eye.blp |
| 3 | ArmorReflect4.blp |
| 4 | helmetVisorGradient.blp |

The repair only restores filenames. Mesh, UVs, fit, SKIN, animation, particle parameters, textures and alpha
remain byte-for-byte unchanged. The installed textures match the original Legion textures. Every mip is
decoded during verification. This fixes the shared male Night Elf helmet used by all three magi; other
race variants are outside this repair.

## Arcane Bomb

The missile M2 was already native Wrath, but its textures came from multiple later overrides. Its impact
model was a replacement from Patch-5, with textures from Patch-Z. The BLP2 alpha-encoding value 7 means
DXT5; it is not evidence of BC7 or an invalid texture. Two recent client crash logs show access violations
at different addresses, without enough symbols to establish the exact failing asset or call.

The encounter now has private copies of the original Wrath missile, impact, SKIN and all dependent textures
from the stock expansion/common/locale archives. Only their texture paths change. Native animation,
emission, lifetime, geometry, texture data and alpha are preserved. Existing shared spell effects and display
950094 remain unchanged. New private display/model/visual/kit/effect ID 939142 isolates this encounter.

The two spheres retain their single native movement spline and matched floor warnings. There is no repeating
teleport movement. Duplicate launch requests are ignored. Arrival now checks the destination for a hit
before removing the projectile. Collision, arrival, timeout, reset and encounter cancellation clear the
warning and queued events; a projectile cannot repeatedly apply its impact after finishing.

This removes the overridden impact rendering path and closes lifecycle defects. In-game encounter testing
is still required to establish whether it resolves the reported client freezes.

## Health and damage belong in data

All three magi change from HealthModifier 43.554 to 87.108 (2x) and DamageModifier 5 to 6 (1.2x melee).
Their spells use ordinary casts with native Spell.dbc base points:

| Attack | Previously cast base damage | New base damage |
| --- | ---: | ---: |
| Fireball / Ice Fling | 1,400 | 1,680 |
| Firebomb / Blades of Ice, primary and splash | 3,750 | 4,500 |
| Blast Wave | 2,500 | 3,000 |
| Arcane Shock | 2,750 | 3,300 |
| Arcane Bomb | 5,625 | 6,750 |
| Ice Lance | 1,600 | 1,920 |

Actual damage still follows normal resistances, defenses, server rates and auras. Berserk 26662 is unchanged;
its native aura now supplies the enrage multiplier without the former extra scripted doubling of selected
attacks. The exposure mechanic and existing wave/attack timing are unchanged.

Eight required spell_dbc overrides already existed. The migration updates those rows to match Spell.dbc;
it does not insert new spell overrides. The two dedicated splash spells 939144/939145 live in Spell.dbc,
keeping the older shared impact spells 939101/939102 unchanged.

Dragon Soul prop 939027 and projectile 939036 have both the native no-nameplate and no-world-name type flags.
The Dragon Soul dish remains visible for its scene; its floating NPC label is hidden.

The accepted Glacial Ray 920089 -> 920090 chain, 650 damage, visuals 950003/950002, five beams, five-yard
lanes, C'Thun EFFECT_ALL filtering and prior CreatureDisplayInfo records are preserved.

## Delivery and verification

Tools folder: `G:\WoW Stuff\Tools-master\Well_Of_Eternity_Palace_Stability_20261009`.
`Findings.md` contains these notes; `Share` contains loose client members, server data, forward SQL, source
and the matching worldserver executable after publication. This is for the matching custom deployment.

Client DBC members go into Patch-I.mpq; the loose Item and Spells trees go into patch-ZB.mpq with their full
relative paths. Server data goes into Data/dbc; the SQL migration goes into Data/data/sql/updates/pending_db_world
and is applied by the normal startup updater. Merge owned rows when sharing with a divergent database/client.
Close WoW before changing archives and stop worldserver before changing its executable or native data.
Remove the regenerable `Cache/WDB/enUS/creaturecache.wdb` after closing WoW so old cached NPC name flags
cannot mask the change. Publication clears that one cache file in the maintained clients; settings remain intact.

Reproduction: `palace_stability.py prepare`, `palace_stability_verify.py`, `palace_stability.py stage`,
then commit, `palace_stability.py build`, and `palace_stability.py publish`.
Preparation requires the retained `Reference` files extracted read-only from the local Legion CASC.
Verification exercises production projectile methods, SQL twice in temporary tables, native Glacial Ray
regressions, alpha mip decoding, DBC preservation and complete private asset dependencies.

Publication targets all three clients (ChromieCraft, From_The_Ashes_Client and its Updates folder) and all
three servers (F: Dinklepack, G: Repack and Repack_Updates), including source mirrors and the older combined
palace sharing folder. No full MPQ backups are created. The publication receipt verifies untouched archive
blocks. Build/startup checks and file hashes do not replace in-game testing.

In game: inspect all three magus hats, show NPC names/nameplates during the Dragon Soul scene, let a bomb
cross and reach a standing target, sidestep another, wipe with bombs active, and repeat the fight with NPCBots.
Confirm magus health and damage from the current creature/spell data and watch for freezes.
