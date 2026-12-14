"""Install the minimap launcher, preserving artwork, saved settings and unrelated addons."""
from contextlib import contextmanager
from hashlib import sha256
import json
import msvcrt
import os
from pathlib import Path
import subprocess
import uuid

APP = Path(__file__).resolve().parent
REPO = APP.parents[1]
ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\GoblinGambit_Minimap_20261011")
RELATIVE = Path("Interface/AddOns/GoblinGambitLockpick")
CLIENTS = {
    "chromie": Path(r"G:\WoW Stuff\ChromieCraft_3.3.5a"),
    "client": Path(r"G:\From_The_Ashes_Client"),
    "client_updates": Path(r"G:\From_The_Ashes_Client_Updates"),
}
SERVERS = {
    "dinklepack": Path(r"F:\Desktop\Dinklepack"),
    "repack": Path(r"G:\From_The_Ashes_Repack"),
    "repack_updates": Path(r"G:\From_The_Ashes_Repack_Updates"),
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
    temporary = target.with_name(target.name + ".gambit-" + uuid.uuid4().hex + ".tmp")
    try:
        temporary.write_bytes(data)
        assert temporary.read_bytes() == data
        os.replace(temporary, target)
        assert target.read_bytes() == data
    finally:
        if temporary.exists():
            temporary.unlink()


def main():
    checks = json.loads((ROOT / "Checks.json").read_text(encoding="utf-8"))
    assert checks["passed"] and not checks["rendered_client_verified"]
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    assert not subprocess.check_output(["git", "status", "--porcelain", "--", str(APP)], cwd=REPO, text=True)
    origin = json.loads((ROOT / "Origin.json").read_text(encoding="utf-8"))
    original = {row["path"]: row["sha256"] for row in origin if row["exists"]}
    source = APP / "addon/GoblinGambitLockpick"
    payload = {file.relative_to(source): file.read_bytes() for file in source.rglob("*") if file.is_file()}
    assert len(payload) == 12
    assert digest(payload[Path("GoblinGambitLockpick.lua")]) == checks["source_sha256"]
    before = ROOT / "Before/chromie" / RELATIVE
    for relative, data in payload.items():
        if relative.parts[0] == "Media":
            assert data == (before / relative).read_bytes(), relative
    plan = []
    source_files = [file for file in APP.rglob("*") if file.is_file() and "__pycache__" not in file.parts]
    source_plan = []
    with lease("client-addon-write"), lease("running-changelog"), lease("running-changelog.lock"):
        for label, client in CLIENTS.items():
            assert (client / "Interface/AddOns").is_dir(), client
            for relative, data in payload.items():
                target = client / RELATIVE / relative
                previous = target.read_bytes() if target.exists() else None
                assert previous is None or digest(previous) in (
                    original.get(str(target)), digest(data)), target
                plan.append(dict(client=label, target=str(target), relative=str(relative),
                                 sha256=digest(data), previous=original.get(str(target))))
        for label, server in SERVERS.items():
            assert (server / "Source/AzerothCore").is_dir(), server
            for file in source_files:
                target = server / "Source/AzerothCore" / file.relative_to(REPO)
                assert not target.exists() or target.read_bytes() == file.read_bytes(), target
                source_plan.append(dict(server=label, target=str(target), source=str(file),
                                        sha256=digest(file.read_bytes())))
        prior = CHANGELOG.read_bytes()
        save(ROOT / "Plan.json", dict(commit=commit, files=plan, source_files=source_plan))
        share = ROOT / "Share"
        for relative, data in payload.items():
            install(share / RELATIVE / relative, data)
        share_readme = (
            "Goblin Gambit Lockpick 5.4 - minimap launcher\n\n"
            "Copy Interface into your WoW folder and replace the addon files.\n"
            "Type /reload, or restart WoW if installing this addon for the first time.\n"
            "The round minimap key replaces the character-frame button and is picked up\n"
            "by Dinkle Minimap Dock. Left-click opens/closes; right-click clears the lock.\n"
            "Includes the complete original artwork. No saved settings are included.\n"
        )
        install(share / "README.txt", share_readme.encode("utf-8"))
        for row in plan:
            install(Path(row["target"]), payload[Path(row["relative"])])
        for row in source_plan:
            install(Path(row["target"]), Path(row["source"]).read_bytes())
            assert digest(Path(row["target"]).read_bytes()) == row["sha256"]
        for row in plan:
            assert digest(Path(row["target"]).read_bytes()) == row["sha256"]
            assert digest((share / RELATIVE / row["relative"]).read_bytes()) == row["sha256"]
        install(share / "SourceCommit.txt", (commit + "\n").encode("utf-8"))
        save(ROOT / "Verified.json", dict(commit=commit, files=plan, source_files=source_plan,
            clients=list(CLIENTS), source_copies=list(SERVERS), artwork_preserved=True,
            hashes_verified=True, share=str(share), checks=checks, reload_required=True))
        save(share / "Manifest.json", dict(commit=commit, files=[
            dict(path=str(RELATIVE / relative), sha256=digest(data), bytes=len(data))
            for relative, data in payload.items()]))
        entry = (
            "\n## 2026-10-11 - Goblin Gambit minimap launcher\n\n"
            "- Replaced the character-frame key with a round minimap launcher, discoverable by Dinkle Minimap Dock.\n"
            "- Preserved open/close, right-click clear, lockout feedback, slash commands and all artwork.\n"
            "- Installed and hash-verified in all three client folders and maintained source copies. "
            "No server binary, SQL, DBC or archive changes.\n"
            "- Lua 5.1 and dock integration checks pass; rendered UI confirmation after /reload remains pending.\n"
            f"- Source commit: `{commit}`. Loose share folder and rollback: `{ROOT}`.\n"
        )
        if commit.encode("utf-8") not in prior:
            backup = ROOT / "Running_Changelog_Before.md"
            if not backup.exists():
                backup.write_bytes(prior)
            install(CHANGELOG, prior + entry.encode("utf-8"))
    print(json.dumps(dict(commit=commit, installed_clients=len(CLIENTS), files=len(plan), share=str(share))))


if __name__ == "__main__":
    main()
