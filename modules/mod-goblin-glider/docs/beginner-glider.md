# Beginner glider contract

- Item 981316: Beginner's Glider, consumable/other, common quality, level 1, stack size 50.
- New-character grant: `playercreateinfo_item (race=0, class=0, itemid=981316, amount=50)`.
- Movement spell 126389 and thrust 126408 remain shared with the reusable family.
- Presentation aura 126427; visual/kit/effect/attachment/display/icon IDs 981304.
- Use charges -1 consume one item through the core's existing `Spell::TakeCastItem` path.
- Fixed cooldown 180000 ms is enforced by both the item row and server variant policy.
- Existing characters, recipes, vendors and reusable item rows are untouched.

The current core applies the immediate aura and dispatches the launch before consuming the
cast item. That ordering permits the last item in a stack to start a complete glide.
The server retains the selected item ID in the active state and native persisted cooldown.
Presentation and steering never require another item after that successful activation.

`IndividualProgression::checkIPPhasing` removes/reapplies phase auras on zone/area updates,
including Shattrath City. The old active-glider phase comparison canceled such flights.
The revised update retains the flight across same-map phase changes and updates its phase
snapshot. Collision and destination checks continue to query the player's current phase.
A deferred correction from a previous phase is still discarded rather than teleporting the
player into obsolete terrain. No transition renews lifetime, upward boost or travel credit.
The old generic logs do not prove every reported cancellation came from this phase check;
the more specific new reasons help identify any remaining incompatible-state cancellation.

## Artwork and regeneration

The original native model SHA-256 is
`362fa37d31a4579107f84258b795a74054b7599f817f59da082064b728254afd`.
The texture is a custom hand-painted blue/ivory patchwork canvas atlas made with imagegen
using the original atlas as its reference. All native UVs and geometry are retained.
`assets/textures/Beginner.png` is the generated color artwork. `assets/icons/Beginner_icon.png`
is the 64-pixel illustrated icon based on an offline render of the native glider.
Full prompts and reference/output hashes are in `assets/beginner-artwork.json`.

Run `tools/build_expansion_assets.py --beginner` with `--original-dir` containing the current
accepted `DinkleGlider.m2`, three skins and `Glider.blp`, `--art-dir assets/textures`,
`--icon-dir assets/icons`, an external `--output`, and the installed `--converter`.
This appends a private texture path to the model, preserves all other model/skin bytes,
packages a 512-pixel BLP2 DXT5 texture, and restores the original DXT5 alpha blocks in every mip.
The geometry/UV preview is an offline approximation; final visual acceptance is in WoW.

## Validation

`tools/test_beginner_database.py` applies the migration twice to temporary copies of relevant
tables, verifies the starter stack and charge/cooldown fields, and preserves unrelated rows.
`tools/build_beginner_data.py` preserves all unrelated rows/string bytes and rejects conflicts. Only movement spell 126389
changes two existing fields: allow mounted use and remove automatic landing interruption.
Running it again against its own output must produce identical bytes for all eight tables.

The production-callback fixture generators cover activation, variants, transitions, native
consumption, movement handoff and trigger ordering. Compile their generated C++20 sources
with the module `src` include directory when building is authorized. The transition fixture
must fail against the preceding source and pass against the revised callback. Existing
client visual tests iterate every allowed model path, including the beginner appearance.

The SQL linter flags the standard DELETE-before-INSERT creation of item 981316 because it
blanket-prohibits item-template deletion. That ID was verified unused in the live database;
the migration is confined to the newly owned item and follows the existing custom-item
creation pattern. Other linter checks must pass. Do not hide or disable this warning.

Before gameplay acceptance, create a fresh character (including a custom race), verify one
stack of 50, use it to reach 49, verify cooldown through relog, and use a final single item.
Cross Shattrath/subzone and progression-phase boundaries while airborne, then test normal
landing, water, teleport and map transfer. Verify both beginner and reusable appearances.
