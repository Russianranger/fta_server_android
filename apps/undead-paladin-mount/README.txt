Forsaken paladin mounts

Undead paladins use the supplied sencilla model for their existing Warhorse spells
(13819 and 34769), and the armored model for Charger spells (23214 and 34767).
Their Divine Steed uses the armored model too. Spell learning, riding speed and
requirements stay with the existing spells. Native mount and dismount handling,
leveling challenge restrictions, and holiday mount transformations are preserved.
The original race selects the model, including when the player wears a disguise.

Display IDs: 999120 (Warhorse), 999121 (Charger).
CreatureModelData IDs: 49000, 49001. Both inherit Acherus Deathcharger sound data
2656, including hoofsteps (footstep set 10) and their existing rearing events.

The supplied native MD20 version-264 geometry, skins, animation keys and UVs are
preserved. Body atlases use authored 1024x1024 hand-painted RGB; the original BC3
alpha and effect masks are preserved exactly at 2x, including native lower mips.
The 64x64 glow atlases stay byte-identical. All textures have complete mip chains.
Only embedded texture filenames are relocated under Creature/Custom/UndeadPaladinMount.
No spell_dbc overrides or new mount spells. Artwork/Prompt.txt records the built-in
imagegen edit specification. The client supports this native BLP2 texture size.

prepare_mount.py creates the audited assets and append-only DBC additions.
deploy_mount.py prepare merges current destination DBCs, saves rollback outside
deployment roots, and verifies the narrow binding SQL in temporary tables.
deploy_mount.py install requires a committed source, a successful current build,
and closed clients/worldserver. It verifies unrelated MPQ blocks and synchronizes
all three clients, server DBCs, maintained source trees, runtime SQL and binaries.

The loose Share folder contains Client, Server and Source subfolders. With WoW
closed, merge the eight Client/Creature files into patch-ZB.mpq and the two
Client/DBFilesClient files into Patch-I.mpq. These full DBCs match this server's
current custom client; use additions.json for semantic merges into other builds.
With worldserver stopped, install Server files at the server root and apply the
included runtime SQL before starting it. Keep backups of existing files.

Evidence, rollback and loose share package:
G:/Codex_Workspace/DeploymentArtifacts/Undead_Paladin_Mount_20261011

Native server sessions verified all four mount spells and dismount cleanup for
Undead paladins of both sexes, with Blood Elf/Human paladin and Undead warrior
controls. Divine Steed display, combat mount flags and expiry also passed.
All temporary accounts and characters were removed after testing.

A fresh WoW start is required. Static and server packet checks do not establish
rendered model, rider alignment or listening confirmation in the WoW client.
