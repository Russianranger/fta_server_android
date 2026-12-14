"""Finalize source delivery receipts and human-readable findings after runtime verification."""
from pathlib import Path
import subprocess
import data as task
from control_build import module

deploy = module("control_revision2_finish_deploy", Path(__file__).with_name("deploy.py"))
validate = module("control_revision2_finish_validate", Path(__file__).with_name("validate.py"))


def main():
    with task.lease("server-publish"):
        latest = deploy.sources(addons=False)
        receipt = task.load(task.DELIVERY/"Servers.json")
        paths = {r["path"]: r for r in latest}
        receipt["files"] = [paths.pop(r["path"], r) for r in receipt["files"]]
        receipt["files"] += list(paths.values())
        receipt["source_delivery_commit"] = subprocess.check_output(
            ["git","rev-parse","HEAD"],cwd=task.REPO,text=True).strip()
        task.save(task.DELIVERY/"Servers.json",receipt)
    validate.main()
    report = task.load(task.DELIVERY/"Final_Verification.json")
    text = f"""# DK control revision 2 — deployed 2026-10-09

Installed and readback verified in all three maintained clients and all three server folders.
Worldserver PID {report['process']['ProcessId']} reached ready with an empty Errors.log and answered
the native 0x01EC authentication challenge. The live migration and its updater SHA-1 are verified.
Fresh-client gameplay/rendering acceptance remains pending.

- Gorefiend's Grasp uses a friendly, hostile or self anchor, native Death Grip visuals from DK to
  anchor and anchor to eligible secondary victims, and a small tug on an eligible hostile main target.
  Self-targeting gathers enemies at the player. Bosses and protected/immobile targets stay put.
- Gravehook combines a native equipped-weapon throw and spectral tether with a bloody impact,
  visible one-second stun when allowed, and a low 1.5-unit arc at speed 36. The approach-side
  three-unit landing radius, large-target clearance, 35-yard range and 30-second cooldown remain.
  The chain is a native caster-to-target tether, not a physics rope attached to the airborne mesh.
- `/botdoll` opens without owned bots. `/botdoll hire` opens its parent frame and hire catalog.
  Empty roster replies are successful and cannot reopen a window closed by the player.

Client roots: `G:\\WoW Stuff\\ChromieCraft_3.3.5a`, `G:\\From_The_Ashes_Client`,
`G:\\From_The_Ashes_Client_Updates`. DBC changes are in Patch-I; the paperdoll Lua addon is installed.
Server roots: `F:\\Desktop\\Dinklepack`, `G:\\From_The_Ashes_Repack`,
`G:\\From_The_Ashes_Repack_Updates`. EXE/PDB, DBCs, pending SQL and changed source mirrors are present.

Verified {report['verified_files']} delivered/protected files and {report['unchanged_archive_blocks']:,}
unchanged archive blocks. Wraith Walk, client runtime binaries, patch-ZB assets, CreatureDisplayInfo,
ItemDisplayInfo and SpellIcon are preserved. No full MPQ backups were created.

Validation: production C++ callback fixtures; full server build; real SQL run twice against temporary
table copies; all eight paperdoll test files and full Lua 5.1 compilation; scoped C++/SQL lint; live
database, updater, file hashes and startup. Repository-wide lint retains unrelated baseline findings.

Compiled server source: `{report['runtime_source_commit']}`. Addon implementation: `8cf6677`;
addon syntax-test follow-up: `00ca312`. Server SHA-256:
`{report['server_sha256']}`.

Migration: `rev_20261009210000_dk_control_revision2_zz_custom.sql`.
[Detailed findings](Findings.md). Receipt:
`G:\\Codex_Workspace\\DeploymentArtifacts\\DK_Control_Revision2_20261009\\Final_Verification.json`.

In-game checks after a fresh WoW launch: Grasp on self, a friendly ally, hostile trash and a boss
surrounded by trash; blocked LoS; Gravehook throw/blood/stun/low-arc timing at short and long range,
on uneven terrain and against a stun-immune target; opening and hiring with zero bots.
"""
    task.publisher.install_bytes(task.ROOT/"Deployment.md",text.encode("utf-8"))
    task.publisher.install_bytes(task.DELIVERY/"Deployment.md",text.encode("utf-8"))
    changelog = Path(r"G:\Codex_Workspace\Changelogs\From_The_Ashes_Running_Changelog.md")
    heading = "## 2026-10-09 - DK control revision 2 and zero-bot paperdoll opening"
    entry = f"""\n\n{heading}

- Grasp: explicit friendly/hostile/self anchor; anchor-centered pulls; DK-to-anchor and anchor-to-victim Death Grip visuals; 0.75-unit main-hostile tug; strict boss, immobility, immunity and LoS exclusions. Cooldown/radius/range retained.
- Gravehook: private DBC composite of equipped-weapon throw, spectral chain, bloody impact and visible 1-second stun; impact-triggered low 1.5-unit arc at speed 36; freshly validated path and approach-side landing. Native unit-to-unit tether, not a simulated projectile rope.
- Paperdoll opens and hiring is accessible with zero bots. Empty roster/bulk-sync replies succeed and do not reopen closed UI. All eight Lua test files pass.
- Deployed to three clients and all F:/G: server roots plus source mirrors. {report['verified_files']} file checks; {report['unchanged_archive_blocks']:,} unrelated archive blocks exact. Client runtime, Wraith Walk, patch-ZB and protected DBCs preserved; no full archive backups.
- Compiled source {report['runtime_source_commit']}; addon 8cf6677 (test follow-up 00ca312). Live SQL/updater, server PID {report['process']['ProcessId']}, ready log, empty Errors.log and 0x01EC challenge verified. Rendered gameplay remains pending.
- Findings: G:\\WoW Stuff\\Tools-master\\DK_Control_Revision2_20261009\\Deployment.md. Receipt: G:\\Codex_Workspace\\DeploymentArtifacts\\DK_Control_Revision2_20261009\\Final_Verification.json.
"""
    with task.lease("running-changelog"):
        raw = changelog.read_bytes()
        if heading not in raw.decode("utf-8-sig"):
            task.publisher.install_bytes(changelog,raw+entry.encode("utf-8"))
    with task.lease("wxl-runtime-write"):
        path = Path(r"G:\Codex_Workspace\DeploymentArtifacts\WarcraftXL_CURRENT_RELEASE.json")
        current = task.load(path)
        current["dk_control_revision2"] = dict(utc=report["utc"],addon_commit="8cf6677",
            server_commit=report["runtime_source_commit"],receipt=str(task.DELIVERY/"Final_Verification.json"),
            receipt_sha256=deploy.digest(task.DELIVERY/"Final_Verification.json"),
            findings=str(task.ROOT/"Deployment.md"),runtime_binaries_unchanged=True,gameplay_verified=False)
        task.save(path,current)
    print("Findings, source mirrors, changelog and release metadata saved and verified")


if __name__ == "__main__":
    main()
