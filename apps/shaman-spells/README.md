# Shaman spell integration

Elemental Blast (89088) uses the base damage roll of the highest eligible custom Lava Burst rank.
Below level 20 it interpolates from 13 base damage at level 1 using a quadratic curve. Rank scaling
uses the reference rank's real points per level and maximum level. The tuning multiplier is 1.65,
and its direct spell-power coefficient is 0.94215. Shamanism's extra coefficient is also multiplied
by 1.1. The October 9 correction reduces the complete normal hit to 75% at OnHit, before critical
damage and absorption; the tooltip uses the same reduction. NPCBots' Shamanism contribution is added
later and is reduced separately from 0.275 to 0.20625. Normal talent, caster, target and critical
modifiers remain in place. The cosmetic missiles
deal no extra damage. The server tooltip service computes the same normal damage range.

Elemental NPCBots learn Elemental Blast and prioritize Flame Shock, eligible guaranteed-critical
Lava Burst, Elemental Blast, then Chain Lightning / Lightning Bolt. Their talent equivalents and
custom Elemental Blast set bonuses use the bot modifier paths.

Elemental Mastery (16166) and Nature's Swiftness (16188) share three charges, owned by 16166.
Each cast recovers independently using its own modified native duration: 180 seconds for Mastery,
120 seconds for Swiftness. The event-start attribute is removed because charge recovery starts on
activation. Mastery's next-cast mask excludes shocks and includes Elemental Blast; its haste aura
remains separate. A bot does not automatically waste charges refreshing an active effect.

Earthquake (Legion), spell 883257, clones 883256's mechanics and retains its precast/cast kits and
sounds. Its persistent visual, kit, effect and sound use ID 983257. The original spell remains
available. No trainer or automatic learning is changed; a GM can test with `.learn 883257`.

The correct Legion 7.3.5.26972 source is Earthquake 61882 -> visual 64036 -> persistent kit 19485 ->
effect 23764 -> FileDataID 1100130 (`shaman_earthquake_v3.m2`). The three sound FileDataIDs are
569602, 569330 and 568794. All new models, skins, textures and audio use isolated paths listed in
`earthquake_assets.json`. The shipping model remains modern MD21/274 for WXL's native converter
and shader binding repair. Installing the preconverted validation model would bypass that repair.

The visual compatibility repair uses two native Mod_Mod ground passes and a separate alpha-weighted
additive glow pass. Its private white-RGB mask textures retain every original DXT5 alpha block and
mip. The moving lava uses the original glow alpha as a static mask aligned to the existing cracks.
The original lava scroll, base reveal, UVs, geometry and opacity tracks remain intact. The lava's
former radial outline growth is unused; the original mesh fades remain.
Particle texture references use the original primary atlases with the modern multi-texture flag
cleared. This avoids the opaque square produced by lowering the original three-texture material.
`prepare_earthquake_visual.py` regenerates five members from the original shipping model, skin,
two flare textures and glow texture. Keep the MD21 container so WXL repairs native skin bindings.
This repair requires only those five Patch-ZB members; it does not change spell mechanics or DBCs.
Clients with the first transparency repair need only the updated model, skin and new cracks mask;
their existing soft and outline masks remain unchanged.

Regenerate it with Python 3; no additional packages are needed:

```powershell
python prepare_earthquake_visual.py --source-dir ORIGINAL_MEMBER_FOLDER --output-dir NEW_MEMBER_FOLDER
```

The input folder must contain the original model, skin, `flarefiftypercentalpha.blp`,
`flarefiftypercentalphaoutline.blp` and `cracks_regular_2_glow.blp`. Exact source hashes are verified
before writing. Use a separate output folder; install the five MPQ members, not the generated manifest.

Apply `build_data.py` to each target's current DBCs, with the schema-aware `portlib` directory
provided explicitly. The input directory must contain Spell, SpellVisual, SpellVisualKit,
SpellVisualEffectName and SoundEntries. Output these five DBCs together to a new directory.
`earthquake_rows.json` contains only additive visual/sound rows; existing records and strings are
preserved. Install DBCs into client Patch-I and server Data/dbc, and the 21 assets into Patch-ZB.
Keep WarcraftXL enabled. Use the pending custom SQL migration for spell coefficients, talent
overrides and charge definitions. Rebuild worldserver for the C++ rotation and tooltip changes.

Important: `spell_dbc` mask column names are grouped A/B/C, but DBCDatabaseLoader reads SELECT *
in physical order as effect0ABC, effect1ABC, effect2ABC. `sql_spell_row` deliberately maps by
position. Mapping those columns by their labels corrupts spell masks.

After restarting the server and client, check normal EB damage against its tooltip, Lightning
Mastery cast time, player and bot talents, elemental bot priority and disabled spells. Exercise
three alternating Mastery/Swiftness uses and verify their separate recovery deadlines. Cast both
Earthquakes and check the Legion variant's ground model, precast/cast animation, sound and expiry.
Build, conversion and fixture results do not establish these in-game checks.

The third visual is spell 883258, named Earthquake (MoP), using the supplied
`wowexport/spells/shaman_earthquake_new` export. Its export version alone does not establish the
original expansion. It clones 883256's mechanics and explicit 0.04 periodic spell-power coefficient;
the original and Legion spells remain unchanged. Learn it manually with `.learn 883258`.
It reuses the existing precast/cast animations, cast sounds and persistent Earthquake sound 983257.

`prepare_earthquake_third_visual.py --source-dir D:\wowexport --output-dir NEW_MEMBER_FOLDER`
reproduces its eight private `Spells/FTA_Earthquake_Third/` members from pinned source hashes.
The model deliberately uses native MD20/version 264 with a cold WXLC tag. Its static, one-texture
ground uses the same native projected-batch route as Frost Trap. Do not replace it with an MD21
container: a modern runtime skin rebuild would strip its authored projection flag.
The six BLPs are unchanged. Particle gravity and atlas records are converted to the native layout.
The effect's fixed final scale is 2.2273921966552734, giving its authored square a 10-yard half extent.
MinAllowedScale and MaxAllowedScale match that scale because the client clamps the final product.

Run `add_earthquake_visual.py INPUT_DBC_DIR OUTPUT_DBC_DIR --dbc-tools DBC_HELPER_DIR` against each
target's current DBCs. The helper directory must contain the maintained SpellVisualAuthoring
`native_io.py`; the input needs the four visual/spell tables and SoundEntries. Install only the four
output DBCs into existing client Patch-I and server Data/dbc, and the eight asset members into
existing Patch-ZB. Apply the pending third-visual SQL migration and restart worldserver.
This variant requires no server C++ rebuild, trainer edit, automatic learning or NPCBot rotation edit.

Legion's animated layers additionally require the private WXL projection hook. Its installer must
run through the module registry after Hook::Init; registration during global construction must not
attempt native hooks. A fresh client log should contain
`modern-m2: private Earthquake terrain projection enabled`.
Check both variants on terrain slopes and WMO stairs, with projected textures enabled, including
sound, overlapping casts and normal expiry. Native projection retains the client's vertical window
and cannot conform to arbitrary movable M2 props. File, fixture and startup checks do not prove
the rendered result.
