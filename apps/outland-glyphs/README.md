# Outland reputation glyphs

The catalog defines the requested 19 major and 9 minor glyphs. Native glyph items, GlyphProperties,
application spells, crafting spells and SkillLineAbility records use reserved IDs 985000-985535 and
GlyphProperties 1500-1527. Recipe items are 985400-985427; the catalog records each vendor and faction.

Major recipes require Inscription 325, 3 Ethereal Ink, 1 Darkflame Ink and 1 Heavy Parchment.
Minor recipes require Inscription 300, 2 Ethereal Ink and 1 Heavy Parchment. Recipes are purchased
at Revered and Honored respectively. They are not learned automatically or from glyph trainers.
The existing TBC milling and ink recipes supply these materials.
Crafting uses the standard Virtuoso Inking Set, as other Inscription recipes do.

Native DBC data owns glyphs and spell modifiers. The pending world migration installs the items,
vendor rows, reputation conditions and spell script bindings. It updates only the existing Gorefiend's
Grasp SQL override to match its native radius mask and description; no new DBC overrides are added.
The spell handlers and two narrow UnitScript callbacks require a worldserver rebuild.

## NPCBots

Bots receive appropriate glyph passives at level 60 through their existing class passive system.
Existing survival, interrupt, taunt and damage priorities remain in place.

| Class | Integration |
| --- | --- |
| Warrior | Arms/Protection Rend spread; tank threat and Rage first. Intervene shield follows interception. |
| Paladin | Holy receives Guiding Judgement; Retribution receives Overflowing Storm. |
| Hunter | Split Fangs, Marksman shot alternation, Deterrence healing; cleave avoids idle/controlled enemies. |
| Rogue | Combat retains Energy capacity after Adrenaline Rush; Subtlety gets its first-Ambush refund. |
| Priest | Shadow can seed its own Pain on durable AoE targets before its existing Mind Sear priority. |
| Death Knight | Engaged-target Gravehook; tank-only Grasp for multiple stragglers in a real pack. |
| Shaman | Restoration final Earth Shield protection; Elemental predictable Earthquake slow. |
| Mage | Fire Combustion tradeoff; Frost Ice Lance cleave. |
| Warlock | Dense Seed clusters, Felguard sequence, Haunt return; Searing Focus never forces Soul Fire. |
| Druid | Bear mitigation, Restoration bloom, Balance transition, Feral Roar. No cat Moonfire setup. |

Venomous Shiv, Solitary Pursuit, Wraithward, Empowered Bond and Lunar Claws are implemented for players
but are not assigned to bots whose existing spell kits lack Shiv, petless Lone Wolf, Wraith Walk,
Demonic Empowerment or a natural Moonfire setup in the cat rotation.

Grasp excludes Polymorph (including Hex), hunter Freezing Trap/Freezing Arrow and Repentance for
players and bots. Ordinary roots and stuns retain the existing behavior.
NPCBot pulls also leave unengaged enemies and enemies attacking another tank in place; the actual
area effect uses the same party-combat eligibility as the bot's decision to cast it.

## Delivery and verification

`prepare.py` authors initial candidates; `refresh.py` rebases the same owned records onto current
per-destination files. `verify.py` checks native links, existing records, TBC materials and real MySQL
temporary-table migration idempotence. `atlasloot.py` loads the installed addon in Lua 5.1 and adds
all new glyph/recipe pages plus missing existing rewards on the selected quartermasters.

`build_server.py` freezes complete build inputs and records the EXE/PDB hashes. `delivery.py` uses
shared publication leases, external rollback objects, contextual source merges, a normal shutdown,
native archive readback and startup checks. Maintained server roots are Dinklepack and both G: repack
roots; client roots are ChromieCraft and both G: client roots. Both AtlasLoot addon folders are updated.
The two existing Spell Editor Spell.dbc files receive the same semantic merge.
`sync_authoring.py` also merges the owned records into all four existing loose DBCs in
`G:\WoW Stuff\Patch_Races\DBFilesClient`, preserving unrelated authoring records.

`native_check.py`, `native_extra.py` and `native_bots.py` exercise disposable build-12340 sessions.
Bot tests use their own phase and wait for the full config-reload completion message. Temporary
ownership, spawn records, groups and config changes are removed after each check.
`sync_sources.py` publishes final test/documentation changes without restarting worldserver.
`final_verify.py` reads back owned records, executable/PDB hashes, portable sources and addon copies,
and requires the final native reports to pass. It permits additional records from concurrent releases.
Reports distinguish
native gameplay packets, static checks and Lua execution from an actual rendered client check.
Evidence and rollback objects are external under
`G:\Codex_Workspace\DeploymentArtifacts\Outland_Glyphs_20261017`.
