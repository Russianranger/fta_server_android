# Native 64x64 icon validation and repairs

`icon_contract.py` checks native BLP2 palette/DXT formats, exact mip byte lengths,
contiguous in-bounds payloads, all seven levels through 1x1, decoded RGB and alpha.
DXT alpha encoding **7 means DXT5**, not BC7. Paletted alpha is decoded explicitly.

The 2026-10-09 audit covers all 478 effective icons listed in the main client's
Patch-ZB. It found 24 DK T4 and 80 starter World Discoveries icons at 128x128, plus
the Goblin Glider icon's noncanonical mipmap flag 17. Other audited format/mip checks
passed, including DK T5/T6 and the Hallow's End icons.

Repairs promote each existing 64x64 mip to level zero and retain the seven existing
payloads byte-for-byte. The palette, decoded colors and alpha in those levels stay
exact; no recompression is performed. Goblin Glider changes only its mipmap flag to 1.

Grave Rot has separate generated artwork, normalized to 64x64 native paletted A8 BLP2.
Private SpellIcon 981305 points to Interface/Icons/Spell_DK_GraveRot. Spell records
970354 (set bonus) and 970365 (disease) change only SpellIconID. No world DB override
rows exist for these two spells, and this revision does not create any.

`repair_recent_icons.py prepare` builds a fixed plan from current effective client
assets/DBCs and server DBCs. `verify` validates the plan, or readbacks after deployment.
`deploy` requires WoW/WarcraftXLHost closed and uses the shared archive/DBC leases.
It verifies preservation of unrelated compressed archive blocks and DBC records.
No full MPQ backups, database mutations, build, or gameplay changes are needed.

Authoring and findings: G:\WoW Stuff\Tools-master\Icon_Format_Audit_20261009.
Receipts: G:\Codex_Workspace\DeploymentArtifacts\Icon_Repairs_GraveRot_20261009.
Historical full release ZIPs are not deployment sources for the repaired icons.
The current loose payloads, current manifests and editor copies are updated separately.
Confirm icon rendering after a fresh WoW launch; native validation is not in-game proof.
