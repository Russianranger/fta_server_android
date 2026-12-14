# Circle ground projection correction

This revision supersedes the ground-layer implementation in `finale_assets.py` and
`finale_revision_assets.py`. Those versions left the original flat artwork unprojected and added an extra
projected SwirlCore pass, including on buff/soak circles. The corrected models project every layer,
including the two moving perimeter filaments. No raised, unprojected geometry remains.

All fourteen shared school circle models are included. The original buff/soak markings are retained;
none of the seven buff/soak circles receives a danger swirl. Radius, spells, damage, creatures and database
rows are unchanged. The deployed launcher enforces projectedTextures=1 and specular=0 before launch.
The companion UI policy locks both settings in the login and in-game graphics panels as well.

## Native assets

`projected_ground.py` reads the current low-rim models and the saved original ground artwork, checks
their deployment preimages, and rasterizes the original native UV triangles onto alpha-clipped planar
textures. The original tint and opacity animation tracks remain attached to their respective passes.
Ground passes use native SKIN flag 4, single-texture shader 0, clamp sampling, and an affine UV quad.
The quad includes a 0.04-yard transparent margin outside the five-yard artwork, preventing edge streaks
as it rotates. Verification checks every base-mip border is completely transparent.

Only original danger SwirlCore artwork rotates in the center. Its 4.2-second rotation is carried by a
native global bone track. Inspection of this client's `Wow.exe` projection helper at `0x8292A0` confirms
that it derives the projected UV basis from posed vertex positions. This keeps the swirl centered and
animated without relying on texture-transform matrices overwritten by the projected draw at `0x820A52`.
The annular EnergyFlow is carried by a slower native rotating bone. The original radial mist texture
scroll is baked at its initial phase; its native opacity pulse remains. The filament artwork is flattened
into alpha textures; its color, alpha and independent 5.8/8.3-second animation tracks are preserved.

The deduplicated new textures are 512-square BLP2 palette/A8 files with all ten mip levels. Alpha is
stored independently and verified exactly on the base mip. Mips are filtered in premultiplied-alpha
space. The original shared textures are not edited. Pillow's palette BLP reader ignores the A8 plane,
so the package's decoder reads that plane explicitly for verification and previews.

## Review and delivery

Run with the configured Python runtime (Pillow and NumPy installed):

1. `projected_ground.py prepare`
2. `projected_ground.py verify`
3. `projected_preview.py export`
4. `projected_preview.py overview`
5. `projected_delivery.py policy` and `test_visual_settings.py` (Lua 5.1 via the local lupa dependency).
6. `projected_delivery.py package`
7. Commit the reviewed source. Close WoW and WarcraftXLHost, then `projected_delivery.py publish`.

The policy is appended to the effective native login/in-game panel files. It clamps only the two owned
CVars before Lua writes, restores their values after console/default native calls, disables their controls,
and normalizes quality presets. Other settings, arguments and return values remain unchanged. It runs
without an optional addon or new WarcraftXL binary. Fixtures execute both original panel implementations,
including repeated initialization, presets, apply/cancel/defaults, console calls and unrelated settings.

The self-contained `All_Circles_Animated.html` shows all fourteen final model pairs with live native
tracks, layer switches, and angled/top/low views. Its uneven-surface view is an illustration of the
projection basis, not a client capture. The GIF is a six-second excerpt of the independent native
clocks; the HTML continues them without resetting the clocks together.

Publishing changes the owned M2/SKIN/BLP members in the three maintained `patch-ZB.mpq` archives,
plus the settings policy appended to the two existing VideoOptionsPanels.lua files in `Patch-I.mpq`.
Unrelated compressed blocks and MPQ mappings are verified before/after. Source changes are mirrored
into the three maintained server source folders. The loose share folder contains every final model,
skin and texture dependency plus the moving review. Server restart is not required; WoW must restart.

Checks cover model/skin contracts, full BLP mip/alpha data, flag 4 on every layer, no unprojected passes,
preserved rim tracks, centered moving projection matrices, absence of buff swirls, matching
assets across clients, and protected DBC hashes. In-game projection on the actual instance floor remains
a separate check; native projection still has its own finite vertical sampling depth.
