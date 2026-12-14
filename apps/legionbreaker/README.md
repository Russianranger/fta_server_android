# Legionbreaker

The matching protection artifact pair uses the first Legionbreaker tint from the local Legion
7.3.5.26972 tables: ArtifactAppearanceSet 245, ArtifactAppearance 861, modifier 29.
ItemModifiedAppearance links 128288 to display 155488 and 128289 to display 157903.

- **900961 — Legionbreaker - Scaleshard**: one-handed mace, display 155488.
- **900962 — Legionbreaker - Scale of the Earth-Warder**: shield, display 157903.

Both are cosmetic artifact-quality items without stat bonuses or a level requirement. They add
no loot/vendor placements. The installed transmog configuration permits artifact quality.
M2/SKIN/selected textures and the mace's PHYS match the extracted Legion originals exactly.
Retain existing accepted icons and display definitions. The shield has neither a named PHYS
companion nor a PFID/PFDC chunk in its original MD21 data; its authored pose remains static.

`stage.py` uses the shared lossless Patch-I writer with `legion_items.append_items`, preserving
existing table rows and strings. Apply the pending `rev_20261019200000_legionbreaker_artifact_pair_zz_custom.sql`
and corresponding client/server Item.dbc additions, then restart. No server rebuild is needed.
