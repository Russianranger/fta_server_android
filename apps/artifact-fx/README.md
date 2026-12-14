# Legion artifact FX repair

Author the selected Legionbreaker shield and Dragonslayer axe under private model names, with half-strength
emitter alpha. Their retail blend 7 emitters explicitly use native particle blend 4 (SRC_ALPHA, ONE), as
paired native emitters do, avoiding the generic compatibility path's incorrect alpha-test mapping. Other
blend modes are retained. Import the eight missing retail ParticleColor rows from the pinned Legion 26972 client and
point the sixteen existing appearance rows at the correct palette. Other record words and existing palettes
remain unchanged. The mace has no embedded emitters; its native mesh/glow textures remain unchanged.

The axe's private PHYS retains its geometry, mass, gravity and angular spring frequency. Its attachment
tracks fully, linear weld constraints are rigid, angular springs are critically damped and contact bounce
is removed. This profile does not change other weapons or the original donor files.

Run `python -B -m unittest discover -s apps/artifact-fx -v`. All generation writes to external staging;
recipient archive and table readback, production solver tests and user gameplay acceptance remain separate.

`stage.py` takes `--work`, `--originals`, `--tools` and the extracted ParticleColor `--csv`, plus repeatable
`--client` and `--server` roots. Each client receives an independent candidate built from its own Patch-I
and ZA. The existing ItemDisplayInfo and ParticleColor tables remain in Patch-I. Every unrelated original
compressed block and hash mapping is checked, including unnamed files; no complete client archive is
replaced by a different recipient's archive. Server table copies must already exist. No SQL is generated.

`MotionProfile.cpp` is a standalone diagnostic linked with the frozen production PhysicsData and Domino
sources. It accepts an AXR1 rig (count, then int16 parent and three float pivots), original PHYS and tuned
PHYS. It exercises back/jog/stop and swing/stop motion, checks finite outputs, retained angular motion,
joint separation and settling, and prints CSV metrics. It does not establish rendered gameplay acceptance.

`launcher-belt-physics.patch` records the companion change to the separately maintained DinkleLauncher
source, version 1.8.34. Its Belt physics checkbox persists independently as `WXL_ITEM_PHYSICS_BELTS` and
requires a WoW restart. Both production launcher UI suites cover persistence and checkbox dispatch.
