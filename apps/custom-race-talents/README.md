# Custom race talent and skill eligibility

The 3.3.5 client filters player talent tabs using both the race and class in its player unit fields.
The previous TalentTab.dbc retained race mask 0x7FF on 29 player tabs. Blood Death Knight used
0xFFFC07FF. This excludes several custom races, including Void Elf (23) and Dark Iron (24) from
all three Hunter tabs. Glyphs remain available when the client finds no player talent tabs.

The transmog addon bridge writes the selected visual race into the outgoing UNIT_FIELD_BYTES_0
value, including the owner's login packet. A Blood Elf using a Dark Iron illusion therefore encounters
the same client filter. The character's real server race does not need to change for this defect to occur.

## Correction

`patch_talent_tabs.py` adds the current playable race bits to player tabs while retaining all prior bits.
The roster is 1 through 11, 14, 17, and 22 through 26, verified against live playercreateinfo.
Pet tabs, class masks, page order, talent IDs, localized names, and background strings are preserved.
An existing zero race mask remains unrestricted. The script changes only field 19 in the original bytes.

```powershell
py -3 apps/custom-race-talents/patch_talent_tabs.py original/TalentTab.dbc output/TalentTab.dbc
```

Pass `--races` with the verified playable roster when it changes. Preserve the existing DBC as the input;
do not replace it with stock data. Merge the result into the active client archive and keep the server
DBC copy synchronized. Back up the archive and DBC first and close WoW and WarcraftXLHost before deployment.

## Evidence and validation

The active client's GetNumTalentTabs at 0x5C5CC0 reads the player tab count at 0xC2101C.
Its initializer at 0x5C64D0 filters the compact TalentTab race mask at +0x0C against the race byte
from unit fields +0x44 (0x5C6574 through 0x5C658D), then checks the class mask at +0x10.
The server's TalentTabEntry skips field 19, so this correction needs no C++ build or server restart.

## Related skill eligibility correction

The broader race audit found 33 SkillLineAbility rows missing Goblin or Worgen eligibility.
`patch_skill_line_ability.py` extends nonracial rows using the existing Orc lineage for Goblin
and Night Elf lineage for Worgen. It preserves Orc/Night Elf racial skills 125/126; Goblin/Worgen
already have their own racial skills 790/791. Only field 3 changes. Spell IDs, class masks, spell
levels, ranks, learning methods, and excluded-race masks remain intact.

The corrected rows cover faction mage travel spells, Goblin Bloodlust, faction motorcycle
mount/crafting spells, Worgen dual-spec activation spells, and two shared class passives.
This does not change trainer levels or grant the other faction's spells.

```powershell
py -3 apps/custom-race-talents/patch_skill_line_ability.py original/SkillLineAbility.dbc output/SkillLineAbility.dbc
```

Deploy matching client/server copies. SkillLineAbility is loaded into server memory, so its
server-side correction needs a worldserver restart. No build or SQL migration is required.

Validate all playable race/class pairs against the corrected race/class masks: each must resolve three
tabs with order indices 0, 1, and 2. Check byte differences are confined to field 19, pet rows are
identical, a second pass is unchanged, and the installed archive member equals the server DBC.

Fully exit and relaunch WoW, then test a Void Elf Hunter and a Blood Elf with Dark Iron transmog
enabled at login. Confirm all three trees, existing spent points, glyphs, and Hunter pet talents.
Also check an original race and switching the visual race back. Static validation is not in-game proof.
