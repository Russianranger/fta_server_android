# Shaman weapon imbues: every melee weapon type

The live database and installed native DBCs were audited before authoring. None
of these spells has a live SQL override. The native application spells still
used subclass allowlist 173555, despite the earlier Windfury correction.

The correction changes exactly two fields on 33 Spell.dbc rows:
`EquippedItemSubclass = 0` and `EquippedItemInvTypes = 6430720` (weapon, two-hand,
main-hand and off-hand). Item class remains weapon. This accepts every melee
weapon subclass and excludes ranged inventory, armor and shields. Existing
weapon proficiency/equip rules still apply.

- Flametongue: all 10 ranks, 8024 through 58790.
- Frostbrand: all 9 ranks, 8033 through 58796.
- Earthliving: all 6 ranks, 51730 through 51994.
- Rockbiter: the 8 helper spells selected by the native damage/talent dispatch
  for its 4 ranks: 36744, 36753, 36751, 36754, 36755, 36761, 36758 and 36760.

Flametongue's attack/passives, Frostbrand's attacks, Earthliving's passives/heals
and Rockbiter's parent spells already have no weapon requirements. They are
unchanged. Unused Rockbiter variants, NPC spells, totems and glyphs are also
unchanged. Ordinary swords were already allowed by these application masks;
unlike Windfury's old main-hand attack, their proc spells have no sword blocker.

The entire installed Shaman temporary-enchant family was checked. The earlier
Windfury fix remains present. Damage/healing, proc chances, cooldowns, visuals,
durations and every byte outside the 66 equipment fields remain exact.
The live spell overrides, proc rules, rank chains and script bindings are read
and verified without SQL writes. No SQL migration or server rebuild is needed.

Flametongue retains its native enchanted-hand proc filter. Frostbrand uses the
existing item combat proc path, which excludes broken/disarmed weapons and
filters to the attacking hand. Earthliving retains its healing proc script.
NPCBots use the same Item eligibility function for their main/off-hand enchant
selection and therefore consume the updated masks. Their existing proc logic
and disabled Rockbiter auto-selection are unchanged.

## Verification and deployment

`imbue_audit.py` records effective enchant links, live rank/script/override data,
and 71 real database weapon examples. `task.py` prepares a narrow byte-preserving
merge separately for each of the three clients and three server folders.
`verify.py` validates the complete enchant/trigger graph and compiles the actual
production Item eligibility and Flametongue proc callbacks. The fixture covers
33 ranks/helpers and 22,440 eligibility cases, both hands, ranged/armor exclusion,
unequipped/missing items and NPC isolation. No production C++ is changed.

Both repository linters were run. Their existing C++/SQL findings are outside
this change; full logs and the baseline comparison remain in the tools folder.

`deploy.py package` writes a loose client/server Spell.dbc package with exact
installation instructions. `publish` requires closed clients/worldserver and
zero online characters, then merges only DBFilesClient/Spell.dbc inside each
Patch-I.mpq and checks unrelated compressed blocks. `start`, `validate` and
`finish` restart the existing server, verify startup and record deployment.
No full MPQ backups are created.

Targets: ChromieCraft_3.3.5a, From_The_Ashes_Client and its Updates folder;
F:/Desktop/Dinklepack, G:/From_The_Ashes_Repack and its Updates folder. Owned
authoring source is mirrored into each server's Source/AzerothCore folder.

In-game confirmation remains necessary: enchant both hands, check Fire/Frost
procs and Earthliving heals on expanded melee weapon types, and test low-level
Rockbiter. File, fixture and startup checks do not prove a live combat outcome.
