# Glacial Ray native chain correction

This supersedes the earlier Palace/Ray Revision implementation. Azshara uses five native `920089` channels,
each triggering `920090` every 400 ms for the DBC-defined six-second duration. The three-second warning remains.

- Parent `920089` retains the complete `950003` beam visual, including all native kits/model attachments.
- Child `920090` retains `950002`. Visual 950002 now uses native impact kit 214/effect 214:
  `Spells\Ice_ImpactDD_Med_Chest.mdx`, resolved by the client to the existing `.m2` archive asset.
  The old head state kit is removed from this visual. Its ported model did exist, but the user's chosen chest impact
  replaces it. The shared Frost Shock spell and its current custom visuals are not changed.
- Child damage is 650 base Frost damage per tick: effect 1 base points 649, die sides 1. Normal mitigation and
  configured creature damage modifiers still apply. The slow in effect 0 is unchanged.
- `spell_cthun_dark_glare` remains bound with `EFFECT_ALL`. An additional scoped filter applies the same five-yard
  lanes to every cone-targeted effect and allows only one ray to hit each eligible player/NPCBot in overlapping lanes.
- All seven related spell definitions are present in every maintained DBC. The six existing `spell_dbc` overrides
  for 820089, 920089, 920090, 939125, 939126 and 939127 are deleted by the forward migration; 939141 is included
  defensively but had no override. No replacement SQL spell definitions are inserted.
- The previous private beam had a 4.1-second cast time and a helper lifespan of 4.1 seconds. That could remove its
  caster before the channel started. The new cast skips the already-telegraphed windup and retains the native channel;
  helper/telegraph lifespans derive from the channel duration with cleanup grace.
- The old manual 2,200-damage ticks are removed. Unused private DBC records remain, but the encounter no longer casts
  them. No unrelated spell, outfit, CreatureDisplayInfo, texture, or visual record is modified.

The loose Share folder contains client `DBFilesClient` and server `Data/dbc` copies of Spell.dbc and SpellVisual.dbc, the SQL
under `Server/Data/data/sql/updates/pending_db_world`, the matching server binary after publication, and changed sources.
It assumes the matching existing custom client assets. Do not rerun the superseded `palace_prepare.py` or
`ray_revision.py prepare` to author these spells. The current entry point is `ray_chain.py`.

Preparation, isolated SQL tests, native filter/lifecycle checks, build receipts, and published hashes are saved beside
Share in `G:\WoW Stuff\Tools-master\Well_Of_Eternity_Ray_Chain_20261009`.
These checks do not prove the in-game rendering or resolve the reported client crash without a restarted-client test.
Verify five visible beams with five-yard warnings, damage/slow only inside them, one tick at overlaps, and cleanup on
wipe/encounter completion. Leveling-challenge restrictions remain an audit pending the user's selection.
