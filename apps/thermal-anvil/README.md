# Thermal Anvil

The Engineering 300 recipe creates five stackable consumables using 10 Thorium Bars,
2 Thorium Widgets, and 2 Solid Blasting Powder. Each anvil lasts five minutes and
supports ordinary anvil and forge recipes within five yards. It does not replace
special locations such as the Black Anvil or Black Forge.

The deployment spell uses the native ground-target cursor, so the engineer chooses
where to place it. Both summon effects use that selected destination: the visible
modern Thermal Anvil and an invisible ordinary forge focus. The existing 1.5-second
cast now uses Flame Strike's native cast/impact visual. Both objects use the same
five-minute duration. An engineer can have only one active Thermal Anvil: a second
placement is rejected before the item is consumed. The original MD21 model and all
six skin and texture dependencies are retained; WarcraftXL supplies the runtime conversion.

| Content | ID |
| --- | --- |
| Thermal Anvil item | 811500 |
| Schematic item | 811501 |
| Place Thermal Anvil spell | 978100 |
| Engineering crafting spell | 978101 |
| Visible anvil gameobject | 900500 |
| Invisible forge focus | 900501 |
| Lootable schematic scroll | 900502 |

Place the scroll with `.gobject add 900502`. It has the native scroll display and
chest type. Its script prevents opening below Engineering 275, and its loot
condition independently requires Engineering 275. The schematic requires
Engineering 300 to learn. No persistent world spawns or character inventory are
created by the migration.

`build_data.py` appends only new records to Spell, SkillLineAbility, Item,
ItemDisplayInfo, and GameObjectDisplayInfo DBCs. Engineering SkillLine 202,
SpellDuration 5, and ordinary anvil/forge focus IDs 1/3 already exist and are reused.
Generate each deployment from its own current baseline. Route DBCs to Patch-I
and model/skin/texture assets to patch-ZB. The installed WDBX schema helper is
`G:\Codex_Workspace\SpellPorts_20260929\portlib.py`.

The base world migration is
`data/sql/updates/pending_db_world/rev_20261004010000_thermal_anvil_zz_custom.sql`.
The one-active-anvil spell binding is
`data/sql/updates/pending_db_world/rev_20261005021403_thermal_anvil_single_active_zz_custom.sql`.
The custom script is `src/server/scripts/Custom/Custom_Gameobject/thermal_anvil.cpp`.
Register it in the custom loader and regenerate the existing CMake build before
building worldserver. Stop worldserver before deploying its executable and DBCs;
clients must be closed before changing MPQs.

Gameplay checks: opening at Engineering 274/275, learning at 299/300, crafting
exactly five, stacking to 50, consuming one per placement, rejecting a second
placement while the first is active without consuming an item, ordinary blacksmithing
and smelting nearby, range rejection, and both focuses disappearing after five
minutes. Confirm the model renders with its heat/glow effects after a fresh client
restart. Archive readback and server startup do not establish these gameplay checks.
