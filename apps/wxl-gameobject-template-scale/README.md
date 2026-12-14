# WXL GameObject template size release

> Historical maintenance notes: the recorded builds below predate this shipment.
> Build this source distribution with the root build helper using Release.

The module implements correlated GM-only template sizing, separate size undo, synchronous database
verification, cached template updates and loaded-map scale/collision refresh. The addon supplies numeric
and +/-10% controls. The existing native WarcraftXL 1.4 bridge is retained.

Core support is recorded in `eaf70c18e4`; the module revision is pinned by the parent repository.
Canonical addon/test changes are in WarcraftXL `4272ff8`. The forward world migration creates a separate
size audit table without changing
existing template sizes or placements.

Evidence and complete binary/source preimages are external:
`D:\Codex_Workspace\DeploymentArtifacts\WXL_GameObject_Template_Scale_20261019`.
Its `build_release.py` is the inspected shared worldserver builder: two build leases, RelWithDebInfo,
worldserver only, parallel 1 with `/MP2`, complete compiled-input manifest before/after, no live install.
Run it only with explicit build authorization.

After a successful build, `deploy.py prepare` snapshots the exact owned files and protects configuration,
DBC and authserver hashes. Existing source overlays receive only the narrow core patch, preserving
unrelated recipient differences. `deploy.py install` uses a normal 60-second shutdown notice when players
are online, then publishes the EXE/PDB,
pending/runtime SQL and source copies to all three maintained servers, and updates four client addons plus
the two G: WarcraftXL source mirrors. Loaded models are rebuilt with their prior collision-enabled state,
because the position-only model update caches its original scale. Native DLLs and MPQs are preserved.
Failure restores binary/source
preimages and restarts the prior core; the additive audit table is harmless to that core.

`runtime_check.py` uses disposable build-12340 sessions and a private-phase cloned brazier template.
It checks authorization, DB persistence, exact replacement GUIDs, public scale fields on other loaded
spawns/maps, later loading, undo, invalid/stale requests and isolation from position previews. The three
temporary spawns are removed through core commands, then the fixture template/audit/account rows are
removed. The native packet fixture does not establish rendered mouse interaction or collision feel.

Addon regression tests use Lua 5.1 through `lupa.lua51`:
`F:\Desktop\Dinklepack\Source\WarcraftXL\tests\gameobject_editor\test_previews.py`.
The release evidence retains a scoped dependency directory and command receipt, rather than changing
global Python installations. Full repository lint failures and focused checks are reported separately.
