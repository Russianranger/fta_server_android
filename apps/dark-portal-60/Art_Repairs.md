# Riftbinder seam and Ashtrail Shiv preview

The robe's LegUpper/LegLower join is repainted as one joined texture, then split back onto the unchanged
native layout. Only a narrow seam band enters the two private `DPV_0_12_u` / `DPV_0_13_u` components.
The palette and every mip's alpha remain byte-exact. Existing pixel indices outside the affected band
are retained, rather than requantizing the whole garment. Complete male/female front, side and back
native model renders were reviewed. Armor remains within 512 pixels per side.

The Ashtrail Shiv's shipped texture and model were already intact. Its special M2 material shader
0x8002 uses an additive reflection layer. The generic preview incorrectly multiplied that dark
reflection texture into the painted base color. The project-local WebGL correction preserves the
base color and adds the alpha-weighted reflection using view-relative coordinates. It also fixes the
copied DK title/set filters. No weapon model, skin, texture, UV or game material is changed.

Material references:
- [Client shader mapping](https://zxgit.org/RomanRom2/whoa/src/commit/6b7abe3c03a39bdf3ab9f8dc42f6c9ee55199c75/src/model/CM2Shared.cpp)
- [Opaque_AddAlpha material](https://github.com/Deamon87/WebWowViewerCpp/blob/master/wowViewerLib/shaders/slang/common/commonM2Material.slang)

`repair_art.py <generated.png>` creates the reviewed component repair manifest. `pack_art.py` applies
that manifest on future packaging runs. `preview.py` rebuilds the native review and applies the local
`viewer_fix.py` adapter; changes to the shared template cause an assertion rather than a silent partial patch.
`publish_repairs.py verify` checks asset preservation, all mip alpha, metadata and JavaScript syntax.
`publish_repairs.py deploy` publishes only the two BLP members into all three maintained ZB archives,
verifies unrelated archive blocks and DBCs, and refreshes maintained source mirrors and the loose share.

The browser tool denied local-file preview access, so the corrected interactive WebGL view still needs
a user-side check. CPU native-model renders and exported texture checks are separate evidence. Restart
WoW after publishing, and inspect the robe while moving. No game-render or animation verification is claimed.
