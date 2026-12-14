# DK Tier 4 helm and shoulder particle adjustment

`soften_particles.py prepare` captures the effective installed private DKT4 models and
reduces their embedded ember/smoke RGB keys to 80%. It changes 93 racial helm models and
six left/right shoulder models across Blood, Frost and Unholy. It requires their existing
private palettes and checks the six live item/display routes with `ParticleColorID=0`.

The starting models are read from the three maintained clients. This retains newer fits,
including six Gnome fits missing from the older authoring contract. Only RGB key bytes
change: all alpha, texture bindings, geometry, UVs, scaling, placement, animation, particle
size, emission rate and lifetime remain byte-exact. Color preimages in the small JSON plan
reconstruct each original hash without storing another archive or full model backup.

Run `verify` before publication, then `deploy` with WoW and WarcraftXLHost closed. The
deployment uses the shared client archive lease and the existing `apps/dk-tier6` MPQ writer.
It verifies every unrelated compressed block and hash mapping, updates the current loose
authoring assets/contract, and writes receipts outside the deployed client folders.
Run `verify` again afterward. A repeated deployment is idempotent; `prepare` refuses to
overwrite an existing plan or apply another compounded reduction.
If every client archive receipt passed but authoring synchronization was interrupted,
`finalize` validates those receipts and effective models, then resumes the authoring
sync without rewriting archives. Historical Worgen fit folders remain intact; the
current contract points to the consolidated model files in Visuals/Loose.

Authoring: `G:\WoW Stuff\Tools-master\DK_Tier4_Authoring_20261007\Effects_20261009`.
Receipts: `G:\Codex_Workspace\DeploymentArtifacts\DK_Tier4_Effects_20261009`.
The original T4 release ZIP is historical. Its manifest guard rejects repackaging against
the newer current contract until the package is deliberately refreshed. Use
`Release/Effects_Current.json` and the current loose assets for this visual revision.

No SQL, DBC, gameplay scripts, set bonuses, server build or restart is needed. Native
binary validation does not prove visual intensity in WoW; equip the T4 helm and shoulders
after a fresh client launch to assess this first 20% brightness reduction.
