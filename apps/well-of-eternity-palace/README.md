# Well of Eternity palace repair

Eternal Champions, Enchanted Highmistresses, Royal Handmaidens, their Enchanted Reflections, and all three
Enchanted Magus types now use `mod-dress-npc` with the clothing and customization from their original
CreatureDisplayInfoExtra records. The seven private templates use current Night Elf player models.
Azshara, spectral hands, and the arcane projectile retain their dedicated creature models; they do not use
baked player clothing. Existing humanoid model sizes and all combat statistics are preserved.

The dress module now preserves an explicitly configured player-model scale. Previously it replaced that
scale with 1. This has no visual effect on the other currently installed outfits: none had a matching
player-model entry with a non-unit scale when audited.

Glacial Ray retains its three-second warning, three fixed directions, four-second channel, 100-yard reach,
and 2,200 base Frost damage per second. Its warnings are now 10 yards wide. Two contiguous 50-by-10 markers
per lane avoid the shared telegraph model's uniform-scaling problem (100-yard markers were 20 yards wide).
NPCBots already read each marker's actual size, so their avoidance remains aligned with the new warnings.

Four explicit encounter ticks select living players and their companions inside those same rectangles,
with one hit per target per tick even when lanes overlap. The impact spell targets that selected unit
directly. Reset, defeat, and evade cancel further ticks and remove every warning and beam. An eight-yard
vertical tolerance covers the palace terrace steps; line of sight and instance/phase checks remain active.

The old visual attached a ported Jaina beam at scale 3 to Azshara's enlarged model. The replacement uses a
private frost recolor of the native C'Thun beam at scale 1 on three stationary, harmless visual carriers.
Only the four native emitters' RGB keys change; alpha, textures, particle sizes, rates, and lifetimes remain
native. The old ported beam, its attachments, and its extra state/precast effects are no longer used by
Azshara. This removes that rendering path, but a client freeze has not been reproduced or proved resolved.

No new `spell_dbc` rows are introduced. The two existing overrides are updated alongside the client/server
Spell.dbc definitions. New private visual/model records use ID 939140. Other DBC records, including recent
CreatureDisplayInfo additions, are preserved from each destination's current files.

Preparation and verification commands use the bundled Python runtime:

1. `palace_audit.py`: read-only database and effective-archive audit; retain its original before-state.
2. `palace_prepare.py`: prepare native DBCs, beam asset, seven outfits, and forward SQL migration.
3. `palace_verify.py`: execute SQL twice on temporary tables and compile/run production ray geometry/ticks.
4. `palace_deploy.py stage`: prepare source mirrors and loose share files.
5. Build worldserver from the committed source, with the Questie bridge included.
6. With WoW/WarcraftXLHost/worldserver closed, `palace_deploy.py publish` installs prepared files and SQL.
7. Start worldserver normally; `palace_deploy.py verify` checks effective archives, installed files and DB rows.

Evidence and loose sharing folder: `G:\WoW Stuff\Tools-master\Well_Of_Eternity_Palace_20261009`.
No full archive backups are created. Unrelated compressed MPQ blocks are checked before and after publication.

Native gameplay acceptance remains necessary: inspect all seven humanoids, stand inside/outside each ray,
cross an overlap with a player and NPCBot, test a wipe during warning/channel, and observe client stability.
Automated fixtures, successful compilation, startup and hashes do not substitute for this encounter test.
