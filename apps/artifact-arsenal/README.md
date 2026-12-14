# Artifact Arsenal

Upgrades the existing entries 900960, 900961 and 900962 to quality 6, item level 296 and required level 0.
Their identities, appearances, PHYS files, class/race masks, binding and durability are preserved.
Only actual equipped items grant these effects; applying an artifact appearance does not grant its power.

| Item | Weapon/defense | Primary | Ratings | Sockets |
| --- | --- | --- | --- | --- |
| Dragonslayer | 1,160–1,740; 3.60; 402.8 DPS | 270 Str, 255 Stam | 145 Crit, 145 ArP, 100 Haste | 3 red |
| Scaleshard | 624–936; 2.40; 325 DPS | 120 Str, 175 Stam | 70 Def, 60 Parry, 60 Exp, 55 Hit | red, blue |
| Earth-Warder | 10,450 Armor; 340 Block | 145 Str, 230 Stam | 80 Def, 75 Block, 220 BV, 65 Parry | blue, yellow |

## SpellScript and AuraScript mechanics

**Dragonslayer's Edge — Heart of the Dragonslayer.** Its direct melee hits add a caster-owned Cinderbrand
to that enemy, once per 750 ms. Five brands detonate into Wyrmfall; enemies below 20% health need only three.
The blast deals 2,400 + 60% AP Fire damage to at most five engaged enemies within 8 yards, with 25% extra
damage against dragonkin. Detonation grants 12% melee haste for 6 seconds. Brands last 12 seconds.

**Scaleshard — Heart of Deep Earth.** A direct melee critical strike creates a fault under the enemy:
1,500 + 40% AP Physical damage immediately, followed by two 900 + 20% AP Fire aftershocks one second apart.
Each pulse reaches at most five engaged enemies within 6 yards. The wielder also gains Obsidian Scales,
absorbing 6% maximum health + 25% AP for 6 seconds. The effect has a 10-second recharge.

**Scale of the Earth-Warder — Earth-Warder's Covenant.** Taking cumulative damage equal to 20% of maximum
health in combat, or surviving a hit below 35% health, grants Last Bastion for 8 seconds. It absorbs
20% maximum health + 50% AP. Breaking or expiring releases Earthwarder's Reprisal: 1,000 + 150% of damage
actually absorbed, capped at 30% maximum health + 50% AP, as Fire damage to five engaged enemies within
7 yards. An unused absorb does not detonate. The recharge is 30 seconds; accumulated pressure resets
outside combat. This effect does not prevent a lethal hit before Last Bastion activates.

**Legionbreaker resonance.** While both mace and shield are equipped, each qualifying rupture shortens
the shield's remaining recharge by 3 seconds. Both pieces work independently.

Weapon procs verify the casting item's GUID and the hand that struck. Proc damage cannot trigger more
weapon procs. Native periodic auras schedule aftershocks; no delayed raw Unit pointers are retained.
Bursts skip untouched enemies and breakable crowd control. Equipment removal cancels personal shields
and haste without detonating Bastion. Recharge auras cannot be right-click cancelled and survive weapon
swaps. Player and NPCBot equipment paths are handled explicitly.

## Delivery and verification

The forward migration is in `data/sql/updates/pending_db_world/`, ending in `_zz_custom.sql`.
It updates only these three existing item rows and owns ten script bindings, three proc rows and four
zero-coefficient bonus rows. The bonus rows prevent the scripted AP formulas from receiving automatic
spell/AP coefficients a second time. Fourteen new spells live in the client/server Spell.dbc files;
there are no new spell_dbc overrides.

`author.py` prepares SQL; `validate_sql.py` runs it twice on connection-local shadow tables and checks
unchanged live/control rows. `stage.py` prepares recipient-specific client archives and server DBCs,
preserving existing records, strings and unrelated compressed MPQ blocks. All evidence and rollback
files are outside client/repack roots under `G:/Codex_Workspace/DeploymentArtifacts/Artifact_Arsenal_296_20261019`.

After explicit build authorization, configure/build worldserver to include `artifact_arsenal.cpp` and
run `PolicyTests.cpp`. Deployment must update all three server/source/SQL folders and all three clients,
apply the world migration and restart worldserver. Refresh cached item data with the client closed.
Verify native item queries, equip/unequip, actual melee procs, both aftershocks, partial/full Bastion
absorption, natural expiry, cooldown persistence, mace/shield resonance, dual wield ownership and NPCBots.
Build and static checks alone do not establish rendered gameplay acceptance.
