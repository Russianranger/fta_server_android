# Existing Mage glyph repairs and Envenom verification

> Historical maintenance notes: the recorded builds below predate this shipment.
> Build this source distribution with the root build helper using Release.

This delivery repairs two existing Mage glyphs. It does not add glyphs or change Envenom.
The user explicitly authorized the worldserver rebuild and deployment on October 17, 2026.

## Changes

- Fireball glyph 56368: remove the inherited core rule that deletes Fireball's periodic aura.
  Change EffectBasePoints[1] from 4 to 9, which with its existing die side of 1 gives the advertised
  10% periodic damage modifier. Retain its existing 0.15-second cast-time reduction.
- Fire Blast glyph 56369: change its first aura from an unconditional percentage damage spell modifier
  to a dummy aura. The existing 50% amount is applied by `Unit::SpellPctDamageModsDone` only when the
  target has a stun or knockout mechanic. Remove the obsolete glyph critical-chance adjustment.
  Fire Blast's existing guaranteed critical strike remains in place.
- Envenom glyph 64199, item 45908, property 791: inspection and native combat verification only.
  Envenom consumes Deadly Poison with or without this dummy glyph. Master Poisoner rank 3 preserves
  the poison independently. No Envenom data or implementation is changed.

Runtime Spell.dbc changes occupy two numeric fields. Every other record, string and byte is preserved.
The older spell-editor authoring DBC receives the two current glyph definitions with local string offsets;
all unrelated authoring records and existing strings remain exact.
There were no pre-existing spell_dbc overrides for these three glyphs. No SQL override or migration is added.

## Delivery and evidence

External evidence and rollback root:
`G:\Codex_Workspace\DeploymentArtifacts\Mage_Glyphs_Envenom_20261017`

- Servers: `F:\Desktop\Dinklepack`, `G:\From_The_Ashes_Repack`,
  `G:\From_The_Ashes_Repack_Updates`: worldserver.exe/PDB, Spell.dbc and scoped source mirrors.
- Clients: `G:\WoW Stuff\ChromieCraft_3.3.5a`, `G:\From_The_Ashes_Client`,
  `G:\From_The_Ashes_Client_Updates`: only `DBFilesClient\Spell.dbc` inside existing `Data\Patch-I.mpq`.
- Existing spell-editor authoring/export Spell.dbc files are synchronized for these two glyphs.

`Build/Inputs.json` freezes 2,973 source/build inputs, including ignored custom code. The successful
incremental build uses the existing RelWithDebInfo configuration. `Build/Receipt.json` records hashes.
The recorded HEAD precedes this delivery's commit; the input hashes include the actual edited sources.

`Reports/Installed.json` records installed hashes, archive preservation and startup readiness.
`Reports/Native_Mage_after.json` and `Reports/Native_Envenom.json` record actual build-12340 combat packets
and disposable fixture cleanup. `Reports/Final.json` is the final verification receipt.
The shared authserver, configurations and 704 protected files are checked for preservation.
All 122,130 unrelated compressed blocks in the three Patch-I archives were preserved during publication.

Full repository C++ and SQL lint retain existing unrelated failures; changed C++ lines have no lint findings.
The rebuild, focused formatting and Python syntax checks are recorded separately.
Native protocol combat verification does not include a rendered WoW client, glyph socket UI or tooltip rendering.
A fresh client login remains the visual acceptance check.

## Proposed follow-up solutions

These are design options only. None of the following changes or the earlier sixty new-glyph ideas is implemented.

- **Envenom:** Confirmed missing poison-preservation behavior; Master Poisoner already supplies it. To honor the
  current text, skip poison consumption when the caster has glyph 64199. Alternatively redesign the glyph around
  Envenom buff duration so it remains useful with Master Poisoner.

- **Warrior Battle / Command:** Two extra minutes have little value on thirty-minute shouts. Replace the duration
  benefit with increased shout radius; start design review at +50% radius.

- **Death Knight Bone Shield:** One extra charge adds relatively little to the custom ten-charge baseline. Consider
  two extra charges, then compare uptime under sustained attacks before choosing a final amount.

- **Paladin Light's Celerity:** Instant Flash of Light plus healing and cooldown changes is a large effect for a
  minor glyph. Consider a major slot, or reduce the effect to minor-level utility. Plan handling of existing
  equipped glyphs first.

- **Hunter pet glyphs / Lone Wolf:** Pet-dependent effects naturally have no benefit in a no-pet setup. Clarify pet
  requirements and keep pet-build support. Future Lone Wolf choices should be separate alternatives.

- **Hunter Aimed Shot / Multi-Shot:** Ordinary cooldown wording obscures the shared two-charge system. Describe
  recharge of the charge spent by each ability, retaining the respective two- and one-second reductions.

- **Shaman Elemental Mastery:** Shared three-charge capacity and ability-specific recovery are easy to
  misunderstand. State that the glyph shortens Elemental Mastery's charge recovery, while Nature's Swiftness retains
  its own recovery.

- **Paladin Divine Storm:** Dual wield and Onslaught can change how much healing accompanies repeated hits. Measure
  total glyphed healing per cast/rotation. If excessive, cap the glyph's healing contribution per cast.

- **Rogue Adrenaline Rush:** Extra duration now extends several custom offensive bonuses together. Compare glyphed
  uptime for energy, haste and regeneration; shorten the extension if the combined value dominates alternatives.

- **Priest Shadow Word: Death:** An execute bonus can be spent twice in a short window with two charges. Compare the
  two-charge execute window; reduce the glyph's execute percentage if that burst is excessive.

- **Death Knight Death and Decay:** A damage glyph may gain considerable value when the base ground effect is free.
  Measure sustained uptime/damage first; lower the bonus or consider a utility trade if it dominates the slot.

- **Druid Maul:** Extra cleave targets can also receive custom Tooth and Claw protection effects. Confirm intended
  defensive coverage; cap protection applications per cast only if the extra spread is unintended.

The final five entries are balance/interaction checks, not confirmed broken glyphs. Valid pet-build glyphs,
Serpent Sting's contribution to Chimera Shot, the existing Thunderstorm glyphs, and the compatible
Fire Nova cooldown reductions should remain available.

## Maintenance commands

Run from the active source repository, with Python 3.13 and the established local WoW tools installed.

1. `py -3.13 apps/glyph-mage-repairs/prepare.py` saves per-destination preimages and candidates.
2. `py -3.13 apps/glyph-mage-repairs/build_server.py` builds only when the user authorizes a build.
3. `py -3.13 apps/glyph-mage-repairs/deploy.py` verifies guards, publishes and starts the normal server.
4. `py -3.13 apps/glyph-mage-repairs/native_check.py mage --stage after` measures Mage combat behavior.
5. `py -3.13 apps/glyph-mage-repairs/native_check.py envenom --stage after` measures poison consumption.
6. `py -3.13 apps/glyph-mage-repairs/finish.py` verifies delivery and synchronizes maintenance source files.

The fixed evidence root and fail-closed guards deliberately prevent accidentally preparing or publishing
another release over this one. Inspect the receipts instead of deleting the guard files to rerun deployment.
Native checks create private-phase disposable characters/accounts/NPCs, then verify cleanup.
Mage measurements reset the existing fire spell-power aura before each hit to control random damage rolls.
Only the disposable characters receive testing auras or GM cheats.

## Rollback

Stop the worldserver normally and close WoW/WarcraftXLHost. Acquire the same deployment leases.
Use `Rollback/Delivery.json` to identify each old file and its verified preimage; restore only a file whose
current hash still equals this delivery's installed hash. Binary rollback requires its matching old PDB and
source files. Source/app files whose preimage is null were absent before this delivery.

For each client, restore the saved `Rollback/Archives/<client>/Spell.dbc` member into its existing Patch-I
archive, guarded by the installed member hash. Do not replace the entire archive: other members are preserved.
Loose DBC preimages are under `Rollback/Files`. Restore the two spell-editor files as part of a complete rollback.
If later work has changed a guarded file/member, merge only the two owned glyph fields and corresponding core
hunks against the later work rather than copying an old whole file over it.
Retain the external evidence and verify readbacks before restarting. No database rollback is required.
