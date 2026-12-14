# Dark Portal raid loot authoring

`loot_design.json` owns item/display IDs 901100-901148 and their boss, role, reference budget and retail
appearance donor. These are independent custom items: the retail donor IDs and original TBC items are unchanged.
`build_loot.py` generates the pending SQL plus owned rows for Item, ItemDisplayInfo, Spell and SpellIcon DBCs.
`catalog.py` generates the self-contained loot armory and plain Markdown list from those exact item rows.

`build_banner.py` adds creature model/display 901400 for Drazkul's clickable banner NPC 68038, using the
existing FelOrcBanner01 doodad and its native bounds. It writes merged DBCs and an owned-row recipe to an
external output directory, without installing them. Run it with `--dbc SERVER_DBC --native-tools NATIVE_TOOLS
--output OUTPUT_DIRECTORY`. Merge only the two owned rows into each client archive's own DBC baseline.
The matching pending migration is `2026_10_08_04_dark_portal_banner_npc_zz_custom.sql`; deploy it with the
new encounter executable and both server/client DBCs. The NPC is passive and immune. One right-click
starts the native three-second teardown cast; it must finish before the banner expires. Occupied raid
Warframes can perform the same cast and count toward cooling/sealing circles using the chassis position.
Cooling/sealing progress uses existing visual kits 435 and 2730 without additional spell rows.

The builder requires an external workspace containing `loot-references.json` (full installed item-template
reference rows), `armor-donors.json` (complete native donor displays), `armor-display-overrides.json`
and `hilt-display-overrides.json` / `weapon-display-overrides.json` (private asset bindings). Supply the installed
server DBC directory, the existing SpellVisualAuthoring native tools directory and an output SQL path:

```text
python build_loot.py WORKSPACE --dbc SERVER_DBC --native-tools NATIVE_TOOLS --sql PENDING_SQL
python catalog.py WORKSPACE
```

The current captured inputs, generated art, decoded BLPs, mesh previews, tests and deployment receipts are
in `G:\Codex_Workspace\DeploymentArtifacts\Dark_Portal_Raid_Rework_20261008`. Large files remain outside
the source repository and deployment roots. The catalog also requires the reviewed files in `Art/ModelReview`
and `Art/Decoded`. All client DBC merges append only owned rows to each destination's own baseline.

The 49 rewards include four complete eight-piece armor families, ten weapons/shields, three jewelry
pieces and four trinkets. Each boss has three guaranteed equipment groups; Vorath awards one weapon/shield,
one armor piece and one trinket. Budgets come from the installed Karazhan, Gruul and Magtheridon references.
Demonline boots exchange Windshear Boots' 18 hit rating for 18 crit rating without increasing the budget.
Emberwatch Spellward retains Dragonheart Flameshield's armor/block, with caster stats matched to the
installed Talisman of Nightbane: 19 stamina, 19 intellect, 40 spell power and 17 crit rating. This replaces
the initial 21 intellect / 43 spell power / 22 crit allocation. Aegis of the Last Threshold retains
Aldori Legacy Defender's tank stats and socket. The live database review retained the other 44
non-trinket rewards; all four trinkets remain unchanged. The narrow pending migration is
`2026_10_08_06_dark_portal_spellward_stats_zz_custom.sql`.

`review_loot_stats.py SNAPSHOT --output REPORT_FOLDER --installed READBACK` reproduces the individual
database review from the captured live rows, including nested loot, event bosses, chest and quest routes.
It writes reports without modifying a database. The snapshots, final readback, migration and deployment
evidence are in `G:\WoW Stuff\Tools-master\Dark_Portal_Loot_Balance_20261008`.

Weapon/armor art uses native Hellfire Citadel donors with new 1024px object atlases and matching body
components. Native vertex UVs and all stored mip alpha values are preserved, including grayscale material
masks. Higher-resolution alpha is replicated from native texels; the four buckles and body clothing use
PalA8 to retain arbitrary alpha values losslessly. BC3 objects retain original alpha palettes and indices.
Broken Command's torso and robe were repaired as contiguous UV strips before being split into native
components. The four complete sets are reviewed on native male/female Blood Elf models from three angles.
All donor display fields, geosets and model cells are retained. These four native families have no separate
collection meshes; their 3D parts are helmets, paired shoulders and waist buckles. Private race-specific
helmets retain native geometry, with missing effect bindings repaired in six converted variants.
Felstalker helmet and shoulder particle colors match the green accents. The Warhood's two front flame
emitters now use 65% sprite size, 60% emission, and 70% speed, lifetime and opacity. Its glow, geometry,
reviewed race fits, textures, RGB and timing keys remain native; shoulder effects are unchanged.
`reduce_warhood_fx.py EXTRACTED_INPUTS OUTPUT` reproduces this narrow edit across all 31 helmet variants.
The reversible native payload is retained in WarcraftXL `scripts/felstalker-warhood-front-fx`, and each
model's `current_source` in `asset_manifest.json` prevents an older raid rebuild from restoring the flood.
Emberwatch Spellward's private model changes blue particle RGB keys to fel green while preserving their
opacity, emission and timing. Its geometry and SKIN are unchanged.
Mercy of the Emberwatch and Vorath's Final Judgement use private SKIN triangle streams with only the
hanging hilt ornaments removed. Their M2 vertex/UV data and head emitters are unchanged. Four new
64px BLP icons belong to the four custom trinkets. New assets go to patch-ZB; DBC rows go to Patch-I.

The loot migration intentionally replaces only this task's newly allocated item-template IDs, making it
repeatable. The generic SQL linter rejects all item-template DELETE statements; this narrow exception is
covered by collision audits and two native temporary-table fixture passes. Standard items and inventories
are outside its scope. All other scoped SQL checks pass. Existing NPCBot C++ lint diagnostics are unchanged.

Use the encounter README under `src/server/scripts/Custom` for mechanics and gameplay checks. Offline
fixture tests, native asset validation and a successful server startup do not prove a full raid playthrough.

The four private raid helmets now have reviewed male/female Tauren and Worgen fits. The explicit recipe
and reproducer are in `apps/helmet-fit`; the female Worgen crown includes the additional lowering requested
after its first preview. These 16 changes retain all original mesh/UV/SKIN/alpha/effect data and alter only
static root transforms plus conservative render bounds. They do not change shared race attachments.
The broader helm audit and recent-work recheck are in the workspace's `Helm_Audit_Continuation` directory.
Broken donor candidates that still clip or fit poorly are excluded from this release.

The later user-fit batch moves only the female Worgen crown another 0.09 backward from that installed
fit, retaining the collar height. `asset_manifest.json` records its durable `current_source` and hash;
use that override when rebuilding the historical raid payload. See the complete later recipe at
`apps/helmet-fit/reviewed_user_fits_20261008.json`.

`build_medical_supplies.py --dbc SERVER_DBC --native-tools NATIVE_TOOLS --output OUTPUT` appends item/spell
901401 and emits `medical-owned-rows.json` for merges into each client's own baseline. It reuses the native
Heavy Netherweave Bandage display and adds an instant self-targeted dummy use spell for the client tooltip.
The controller performs the fixed healing and consumption; no cast time, mana cost or healing modifiers
apply. The matching pending migration defines one stack of five, five total uses per saved raid, binding
on pickup, a three-minute cooldown and map 901 only. The V6 instance save retains the shared remaining
budget and cooldown through restarts. The native item cooldown supplies the client countdown display.
Neither this builder nor `build_banner.py` replaces installed DBCs or archives.
