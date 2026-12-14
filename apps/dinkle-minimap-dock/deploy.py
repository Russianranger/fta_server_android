"""Publish the verified Questie dock repair without touching archives or saved variables."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import json
import msvcrt
import os
import subprocess
import uuid

APP = Path(__file__).resolve().parent
REPO = APP.parents[1]
ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\DinkleMinimapDock_Questie_20261011")
SOURCE = APP / "addon/DinkleMinimapDock"
RELATIVE = Path("Interface/AddOns/DinkleMinimapDock")
CLIENTS = {
    "chromiecraft": Path(r"G:\WoW Stuff\ChromieCraft_3.3.5a"),
    "ashes_client": Path(r"G:\From_The_Ashes_Client"),
    "ashes_updates": Path(r"G:\From_The_Ashes_Client_Updates"),
}
CHANGELOG = Path(r"G:\Codex_Workspace\Changelogs\From_The_Ashes_Running_Changelog.md")


def digest(data):
    return sha256(data).hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8", newline="\n")


@contextmanager
def lease(name):
    path = Path(r"G:\Codex_AtomicDeployment") / (name + ".lock")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as stream:
        stream.seek(0)
        if not stream.read(1):
            stream.write(b"0")
            stream.flush()
        stream.seek(0)
        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            yield
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def install(target, data):
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and target.read_bytes() == data:
        return
    temporary = target.with_name(target.name + ".dmd-" + uuid.uuid4().hex + ".tmp")
    try:
        temporary.write_bytes(data)
        assert temporary.read_bytes() == data
        os.replace(temporary, target)
        assert target.read_bytes() == data
    finally:
        if temporary.exists():
            temporary.unlink()


def main():
    tests = json.loads((ROOT / "Tests.json").read_text(encoding="utf-8"))
    assert tests["passed"] and not tests["gameplay_verified"]
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    status = subprocess.check_output(
        ["git", "status", "--porcelain", "--", str(APP)], cwd=REPO, text=True)
    assert not status, "Commit the addon source before publishing"
    payload = {path.name: path.read_bytes() for path in SOURCE.iterdir() if path.is_file()}
    assert set(payload) == {"Core.lua", "DinkleMinimapDock.toc", "README.txt"}
    assert tests["source_sha256"] == digest(payload["Core.lua"]), "Run tests against the current source"
    original = {Path(row["path"]).name: row["sha256"]
                for row in json.loads((ROOT / "Origin.json").read_text(encoding="utf-8"))}
    plan = []
    with lease("client-addon-write"), lease("running-changelog"), lease("running-changelog.lock"):
        for label, client in CLIENTS.items():
            assert (client / "Interface/AddOns").is_dir(), client
            for name, data in payload.items():
                target = client / RELATIVE / name
                before = target.read_bytes() if target.exists() else None
                assert before is None or digest(before) in (original[name], digest(data)), (
                    "Destination changed since inspection", str(target))
                backup = ROOT / "Before" / label / RELATIVE / name
                if before is not None and before != data:
                    backup.parent.mkdir(parents=True, exist_ok=True)
                    if backup.exists():
                        assert backup.read_bytes() == before
                    else:
                        backup.write_bytes(before)
                plan.append(dict(client=label, target=str(target), name=name,
                                 before_sha256=digest(before) if before is not None else None,
                                 sha256=digest(data), bytes=len(data)))
        save(ROOT / "Plan.json", dict(commit=commit, files=plan))
        share = ROOT / "Share"
        for name, data in payload.items():
            install(share / RELATIVE / name, data)
        share_readme = (
            "Dinkle Minimap Dock 2.2 - Questie marker repair\n\n"
            "Copy Interface into your WoW 3.3.5a folder and replace the addon files.\n"
            "Type /reload, or restart WoW if installing the addon for the first time.\n"
            "Questie pins stay on the map; the Questie launcher stays in the drawer.\n"
            "No saved settings, Questie files, server files or archives are included.\n"
        )
        install(share / "README.txt", share_readme.encode("utf-8"))
        for row in plan:
            install(Path(row["target"]), payload[row["name"]])
        for row in plan:
            assert digest(Path(row["target"]).read_bytes()) == row["sha256"]
            assert digest((share / RELATIVE / row["name"]).read_bytes()) == row["sha256"]
        result = dict(commit=commit, files=plan, clients=list(CLIENTS), share=str(share),
                      hashes_verified=True, tests=tests, reload_required=True)
        save(ROOT / "Verified.json", result)
        save(share / "Manifest.json", dict(commit=commit, files=[
            dict(path=str(RELATIVE / name), sha256=digest(data), bytes=len(data))
            for name, data in payload.items()]))
        entry = (
            "\n## 2026-10-11 — Dinkle Minimap Dock Questie marker repair\n\n"
            "- Questie's pooled, clickable quest pins were captured by the dock's launcher fallback. "
            "Version 2.2 excludes quest markers and glows while keeping the Questie launcher.\n"
            "- Late-initialized pins still owned by the dock return to their original parent, anchors "
            "and frame layer; saved dock settings and normal launcher clicks are preserved.\n"
            "- Installed and hash-verified in ChromieCraft, From_The_Ashes_Client and the client "
            "update payload. No Questie, server, SQL, DBC or MPQ edits.\n"
            "- Lua 5.1 tests reproduce 300 captured pins in the old version and pass repeated pool "
            "refresh, late registration, launcher and layout checks. In-game /reload and map/dock "
            "validation remain pending.\n"
            f"- Source commit: `{commit}`. Loose share folder and rollback evidence: `{ROOT}`.\n"
        )
        changelog = CHANGELOG.read_bytes()
        if entry.encode("utf-8") not in changelog:
            backup = ROOT / "Running_Changelog_Before.md"
            if not backup.exists():
                backup.write_bytes(changelog)
            install(CHANGELOG, changelog + entry.encode("utf-8"))
    print(json.dumps(dict(commit=commit, clients=len(CLIENTS), files=len(plan),
                          hashes_verified=True, share=str(share), reload_required=True)))


if __name__ == "__main__":
    main()
