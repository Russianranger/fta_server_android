# Reviewed native helmet fits

The latest fit batch is `reviewed_gnome_goblin_fits_20261009.json`: 1,261 Gnome models reduced
by 12%, with individual clearance adjustments, and three female Goblin placement corrections.
Female Goblin normal/Mythic Dreadwake moves forward by 0.04; the floral top hat moves forward
by 0.025 and down by 0.035. The female Gnome floral hat moves forward by 0.04 and down by 0.055.
The five female Gnome engineering goggles move down by 0.01 in addition to the 12% reduction.

```text
python apply_root_affine.py reviewed_gnome_goblin_fits_20261009.json --input PREIMAGES --output CANDIDATES
```

`PREIMAGES` is the exact `Inputs` directory in the Tools findings below. Use a separate output
directory: this is a hash-bound reproducer, not a deployment command. Each output must match its
reviewed SHA-256. The affine transform is composed outside native root animation and preserves
the original mesh, UVs, normals, weights, SKIN, textures and effect definitions. MD21 containers
retain their additional chunks; a previously implicit compatibility offset is explicitly baked
into their authored root tracks. No new WarcraftXL helmet height hook is used.

Four Gnome goggles have an additional, opt-in skeleton repair. Shadowlands goggles repeat the
same race translation on their root and child bones 3/4; D02 goggles repeat it on child bone 4.
`repair_duplicate_child_offset.py` neutralizes only those verified constant child translations.
It retains the optic geometry and all other tracks. The floating disks now sit on the frames.
The other 133 audit matches are not automatically repaired.

Already fixed Mythic Death Knight and Gridrunner Galea variants, four female glasses variants,
both male Goblin Dreadwake variants, ten unresolved-artwork models, five rejected mask fits and
two diagnostic alignment fixtures retain their exact installed bytes. The recipe also records
38 earlier Worgen/Tauren fit guards. The shoulder reduction was cancelled and its source reverted.

Native validation covers 4,562 pose samples, including every embedded animation sequence at
its beginning, middle and end. Visual review uses the installed character, attachment, SKIN
and artwork. This does not establish gameplay acceptance across hair options and movement.
Publication receipts and reusable measurements are in:

```text
G:\WoW Stuff\Tools-master\Helmet_Gnome_Goblin_Fits_20261008
```

Open `Findings.txt`, `Validation.json`, `Visual_Review.json` and `archive-receipt.json` there.
The archive receipt establishes deployment; generated candidates alone do not. All prior
recipes below are historical and must not be reapplied over the current accepted fits.

The Gnome texture correction is `reviewed_gnome_textures_20261008.json`. Display 163437 resolves
to Dreadwake Helm, Titan-Subjugator's Visage and Dreadwake's Cryptshield Helmet in the world DB.
Its female Gnome model lost three hardcoded texture filenames, leaving its effect plane white.
The male Gnome model has valid bindings and remains unchanged. The same defect was screened across
2,194 native Gnome helmets: 96 models have verified family/material references for 170 bindings.
Fifteen other candidates lack an unambiguous reference and are recorded for further review.

```text
python repair_texture_bindings.py RECIPE --input PREIMAGES --output CANDIDATES
```

Use `reviewed_gnome_textures_20261008.json` for this `RECIPE`. Only empty type-0 texture filename
descriptors are changed; original vertex, UV, animation, effect, material, SKIN and BLP bytes stay
exact. Geometry is not moved and glow planes are not deleted. Native comparisons use original
artwork and preserve alpha. Findings, donor proofs and publication receipts are under:

```text
G:\WoW Stuff\Tools-master\Gnome_Helm_White_Artifact_20261008
```

The earlier correction is `reviewed_regression_fits_20261008.json`. It restores 17 exact native
preimages for Mythic Onslaught, its related recolors and Polished Felfury, and lowers both available
Worgen Greyguard Tophat variants by another 0.02 vertical units. Both Worgen sexes and both Tauren
sexes were reviewed: 15 other Tauren fits were already intact and remain unchanged. Titanic Onslaught's
Black Temple Helm is explicitly protected for all four available race/sex variants.

```text
python apply_reviewed_fit.py RECIPE --input CURRENT --restore-input EARLIER --output CANDIDATES
```

Here `RECIPE` is `reviewed_regression_fits_20261008.json`; `CURRENT` and `EARLIER` are the exact
installed and pre-broad-pass member directories recorded in the Tools findings.

The named helm models are already untagged native MD20 version 264. Their `wxl` filename prefixes
do not request a runtime offset. The regression came from a generic import-frame correction applied
to already fitted geometry. Native byte and pose checks alone did not establish visual acceptance;
the old comparison sheets showed the new face penetration and should have rejected those candidates.

`native_fit_protection_20261008.json` records the accepted output hashes. The reproducer rejects an
older recipe before writing any output if it would overwrite those fits. The broad inventory/planner
also preserves these explicit models. No filename-based rule changes shared WarcraftXL behavior.
Ordinary fit corrections belong in the individual native model; collection/3D assembly is a separate
parent-bone path and must not inherit an ordinary helm offset.

Current findings, all nine inspected comparison sheets and the publication receipt are under:

```text
G:\WoW Stuff\Tools-master\Helmet_WXL_Regression_20261008
```

The earlier broad release was `reviewed_cata_fits_20261008.json`: 2,472 hash-bound ordinary
helmet corrections for male/female Worgen and Tauren. The available Broken fits were inspected
and retained. It covers later/private imports identified against seven original 3.3.5 archives,
with exact original-era vertex aliases excluded; this does not assign an expansion date to every
custom filename. Missing variants are skipped. Earlier reviewed fits are preserved except for
the user's explicit new up/back correction to female Worgen Kul Tiras B06.

```text
python apply_reviewed_fit.py reviewed_cata_fits_20261008.json --input PREIMAGES --output CANDIDATES
```

The recipe is applied to its exact preimages, not to the outputs of another recipe. Reproduction
checks each input and output hash. Native checks cover 2,536 reviewed variants and 9,168 pose
samples. The latest individual exceptions include Gilneas hats, Tauren Legion discs, pirate tilt,
and Kul Tiras eye clearance. Male Worgen pirate B01/B03 retain their pictured fits with no extra
pitch. `cata_individual_overrides_20261008.json` records those exceptions and retained fixtures.
The final male Worgen Kul Tiras B06 fit keeps its original angle and deployed lateral width.
The user approved the translation-only candidate: another 0.04 backward and 0.067 lower from
the broad deployed fit. The added pitch trials were rejected and are excluded from this release.

The root composer also handles short nonglobal translation descriptor arrays. Missing sequence
descriptors originally fall back to identity translation; the composer appends only the fit delta
for those sequences, preserving the first sequence's authored track and all child animation.
This fixes 26 Tauren imports whose fit would otherwise disappear outside their first animation.
Root flags change only to enable transforms; vertex, UV, normal, weight, material, effect, SKIN,
texture and MD21 tail bytes remain unchanged.

Detailed findings, per-family comparisons, inspected-page records and deployment receipts are in:

```text
G:\WoW Stuff\Tools-master\Helmet_Fit_CataPlus_20261008
```

Open `Findings.txt` for reusable measurements and remaining checks, or `Review.html` for the
searchable catalogue. Thirty-four collection head fits were inspected through their actual native
parent bone mapping and retained. Ordinary root offsets must not be applied to that collection path.
132 models have existing unbound active material slots: their diagnostic preview color is not texture
approval. Static previews retain effect definitions but do not simulate particles or ribbons.
Fresh-client gameplay across hair, horns and movement remains unverified. No server build or SQL is
needed. Publication changes only model overrides in `patch-ZB.mpq`; its receipt proves completion.

All earlier recipes are historical evidence and must not be reapplied over the current correction.

The subsequent screenshot correction batch is `reviewed_user_fits_20261008.json`: 36 explicit models
covering 13 Worgen, 14 Tauren and nine Broken variants. It composes the user's latest adjustments over
the currently installed preimages, including the earlier female Worgen crown correction. The original
20-model recipe below remains historical evidence; do not apply it after this later recipe.

```text
python apply_reviewed_fit.py reviewed_user_fits_20261008.json --input PREIMAGES --output CANDIDATES
```

This second reproducer retains existing root translations and child animation. It supports the two
MD21 pirate variants without discarding WarcraftXL's prior fallback placement. The Broken bunny band
and female Worgen Kul Tiras hat have narrow width corrections; the Broken Wicklight hat has the
requested four-degree forward pitch. Original mesh, UV, weight, SKIN, material and texture bytes stay
exact. Native checks cover 108 pose samples. This is not an in-game acceptance claim.

Current models, exact inputs, detailed findings, before/after views and deployment receipts are in:

```text
G:\WoW Stuff\Tools-master\Helmet_Fit_User_Corrections_20261008
```

Open its `README.md` for measurements, rejected approaches, rebuild instructions and remaining checks,
or its standalone `Review.html` for the 36 comparisons. Archive receipts, rather than generated model
files, establish whether publication has completed. Shared character attachments and all unlisted
helmets, including existing Vanilla-Wrath models, are outside this batch.

## Earlier 20-model correction

`reviewed_fits_20261008.json` identifies 20 individual private models by member name and original SHA-256:
16 Dark Portal Tauren/Worgen variants, three female Worgen DK Tier 4 variants, and the female Broken
Duskhaven Top Hat. Shared character attachments, runtime conversion rules and every unlisted helmet are
outside this release. A model being from Vanilla-Wrath does not establish that it fits; its existing bytes
are nevertheless protected unless a specific defect is reviewed and separately included in a future recipe.

Run the recipe against the immutable member preimages, with a separate output directory:

```text
python apply_static_fit.py reviewed_fits_20261008.json --input PREIMAGES --output CANDIDATES
```

Python with NumPy is required. Paths inside both directories follow the MPQ member hierarchy. The tool
checks each original hash and reproduces the reviewed output hash. It rejects parented, rotated or animated
roots that cannot safely use this static fitting method. It does not open or modify client archives.

Each correction composes a constant root transform over the original authored pose. It moves supporting
effect roots together with the helmet and conservatively expands render bounds. Original vertices, UVs,
normals, weights, native SKIN files, material records, particle/ribbon definitions and all texture alpha
remain unchanged. Independent native-pose checks cover 60 samples across the 20 models.

The authoring inputs, native before/after views, full catalogue audit, verified client archive deltas and
rollback are retained under:

```text
G:\Codex_Workspace\DeploymentArtifacts\Dark_Portal_Raid_Rework_20261008\Helm_Audit_Continuation
```

Open `Helm_Audit.html` for the searchable catalogue and repair plan. `Repairs/Validation.json` records
native checks; `Repairs/archive-receipt.json` records publication after it succeeds. The earlier audit's
"no gross issue" labels are not treated as full visual approval. Missing Broken variants and collections
remain explicit unresolved work; copying a Draenei filename is not sufficient fitting evidence.

Fresh-client equipment and animation checks are still required. Offline native rendering and matching
archive hashes do not prove in-game fit across every face, hair and horn selection.
