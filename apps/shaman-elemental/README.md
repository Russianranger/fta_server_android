# Shaman spell update

## October 9 correction

Earthquake now uses the dedicated Shaman Earthquake icon. Its tooltip shows the calculated damage
per second with current spell power and caster bonuses, before the enemy's armor. The knockdown
helper targets the enemy receiving that tick, rather than the caster. It remains a 10% chance for
each affected enemy and does not move enemies away from the area.

Elemental Blast deals 75% of its previously deployed damage. Both its tooltip and NPCBot damage
include the reduction, including the bot's separately applied Shamanism contribution.

Fire Nova shares its cooldown across ranks. The server sends normal cast completion and an explicit
cooldown packet for casts allowed alongside another cast; triggered child spells remain excluded.
The tooltip shows the cooldown after glyph and talent reductions: 15 seconds normally, 12 with the
glyph, 11 with two Improved Fire Nova points, or 8 with both. Its zero GCD and casting behavior remain.

The correction does not reset talents or modify characters. Apply the new world migration
`rev_20261009130000_shaman_corrections_zz_custom.sql`, corrected Spell.dbc, rebuilt worldserver and
WarcraftXLControl/SpellTooltips.lua together. Preserve the initial migration as historical data.
The original preparation commands below describe the initial package; use these for the correction:

```text
python corrections.py
python verify_corrections.py
python build_corrections.py
python deploy_corrections.py clients
python deploy_corrections.py servers
python deploy_corrections.py readback
```

Correction tools, native/Lua fixtures and row preimages are under the authoring folder's `Corrections`
subfolder. They require the adjacent original `prepare.py` helper; copied tools use the active repository
as their source authority. Deployment evidence is external at
G:\Codex_Workspace\DeploymentArtifacts\ShamanCorrections_20261009. No whole MPQ copies are retained.
After restarting WoW, retest enemy-only knockdowns, all Earthquake ranks' numeric tooltips, Elemental
Blast on a fixed target, and Fire Nova's countdown while casting, with/without its glyph and talent.
The shared cooldown fix also warrants a quick check of another ability usable during a cast.

Earthquake replaces Thunderstorm in its original Elemental capstone slot: row 11, column 2,
requiring 50 points in Elemental. Its trainer upgrades require the preceding Earthquake rank
and levels 65, 70, 75 and 80. Thunderstorm is learned from Shaman trainers at level 40;
its existing higher ranks remain available at levels 70, 75 and 80.

## Earthquake

> You cause the earth at the target location to tremble and break, dealing Physical damage
> plus 6% of your spell power every 1 sec to enemies within 8 yards, with a 10% chance to
> knock them down. Lasts 10 sec.

| Rank | Level | Damage each second, before spell power and armor |
|---|---:|---:|
| 1 | 40 | 30 |
| 2 | 50 | 45 |
| 3 | 60 | 75 |
| 4 | 70 | 100 |
| 5 | 80 | 130 |

Earthquake has a 2-second cast, a 10-second cooldown and costs 20% of base mana. Higher ranks
are learned from trainers after taking the talent. Casting it again replaces your previous
Earthquake. It uses the existing MoP visual, resized to the 8-yard damage area.

At level 80 with 2,000 spell power, it deals 250 damage each second: 2,500 per enemy over ten
seconds before armor, or 12,500 across five enemies. With an illustrative 30% armor reduction,
that becomes 8,750 across five enemies. Gear, armor and time spent inside the area affect its
value. The tuning favors large packs; Elemental NPCBots require at least five enemies and avoid
breaking crowd control. This comparison does not claim a fixed target-count crossover for all gear.

## Fire Nova

> Erupts a burst of flame from each enemy affected by your Flame Shock, dealing Fire damage
> to up to 6 other enemies within 10 yards. Does not harm the enemy from which it erupts.
> Can be cast while casting another spell and does not trigger the global cooldown.

The existing nine damage ranks and their spell-power scaling are retained. Fire Nova has a
15-second cooldown and requires an enemy affected by your own Flame Shock within 100 yards.
Each eruption excludes its own source before choosing up to six nearby enemies. Two Flame Shock
targets can be hit by each other's eruptions. No Fire Totem is required.

Glyph of Fire Nova still reduces the cooldown by 3 seconds, to 12 seconds. Improved Fire Nova
still reduces it by 2/4 seconds; both together give an 8-second cooldown at two talent points.
NPCBots keep their existing Improved Fire Nova cooldown benefit, prepare Flame Shock on packs,
use Fire Nova during another cast and avoid empty bursts or crowd-controlled enemies.
Unrelated enemy Fire Nova Totem abilities and their original damage helpers are preserved.

## Existing characters and installation

Run the character migration with worldserver stopped **before** replacing Talent.dbc. It removes
all Shaman talent selections from both specializations and their talent-granted spell ranks, then
requests a talent reset at login. Glyphs, action bars, dual specialization, extra talent points,
normal trained spells and other classes are retained. Do not run this migration on every login.

The world migration adds Earthquake ranks, spell data, script bindings and trainer entries. The
three C++ files require a worldserver build. Spell.dbc, Talent.dbc, SkillLineAbility.dbc and
SpellVisualEffectName.dbc must be installed in all clients and servers together.

Source migrations are in data/sql/updates/pending_db_world/ and pending_db_characters/. Deployment
copies are placed in each repack's Data/data/sql/updates/db_world/ and db_characters/ directories.
Authoring scripts and evidence live at G:\WoW Stuff\Tools-master\ShamanElementalAuthoring\20261009.
No full MPQ backup is made; owned-row preimages and small database snapshots allow recovery.

Commands from this source folder or its Tools copy:

```text
python prepare.py
python verify.py
python activate.py servers
python activate.py clients
python activate.py readback
```

Preparation must follow other chats' latest DBC publication. A changed preimage stops deployment
so the data can be prepared again. The shared build, archive, server-data and publication leases
protect concurrent work. activate.py does not start worldserver; the coordinated publisher does.

## Verification and remaining gameplay checks

Verification extracts production C++ callbacks into a native Debug fixture. It checks caster-owned
Flame Shock sources, source exclusion before the target cap, rank selection, Earthquake scaling,
knockdown, bot pack size, crowd control, cooldown gating and casting/GCD guards. An isolated MySQL
fixture checks both specializations, repeat execution and preservation of unrelated character data.
DBC checks cover all 24 target files and unrelated-record preservation. These checks and a clean
server startup do not replace gameplay testing.

After restarting WoW, test learning Earthquake at level 40, training each higher rank, talent
reset/reselection, ten damage ticks, armor reduction, knockdown immunity and ground visual size.
Test Fire Nova during Lightning Bolt, without a totem, with no Flame Shock, with one isolated
source, with seven neighbors and with multiple sources. Compare cooldowns with/without the glyph
and Improved Fire Nova. Observe Elemental and Enhancement NPCBots in a five-enemy pack.

## Lightning Shield proposal — not activated

Start with three charges, up to six. Each successful Lightning Bolt has a 60% chance to add one
charge. Earth Shock consumes charges above one and releases their Lightning Shield damage into
the target, leaving the shield active. One Earth Shock can discharge up to five charges.

Lightning Shield could restore half the passive mana and half the triggered mana of the highest
Water Shield rank available at the same level. Triggered mana would come from the successful
Lightning Bolt charge proc; receiving hits would retain Lightning Shield's normal damage response.
Water Shield would remain the stronger mana shield. The two shields remain mutually exclusive.

Glyph of Lightning Shield would increase both normal orb damage and discharged orb damage by
20%, once. Static Shock would retain its existing charge interaction. The same rules should apply
to NPCBots, who would favor Earth Shock at six charges. This is a proposal for a later change,
not part of the deployed Earthquake/Fire Nova update.
