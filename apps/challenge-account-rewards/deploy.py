"""Publish the reviewed server, source, Lua, SQL and narrow configuration changes."""
from contextlib import ExitStack
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
import json
import re
import shutil
import subprocess
import sys
from maintenance import REPO, ROOT, MIGRATION, SERVER, bank_snapshot, inputs, lease, query, save, sha

SERVERS = {
    "dinklepack": SERVER,
    "repack": Path(r"G:\From_The_Ashes_Repack"),
    "updates": Path(r"G:\From_The_Ashes_Repack_Updates"),
}
BASE = "b7ad23d911f7066ead0bfb559873f0546b0f8fdd"
MODULE_BASES = {
    "mod-ale": "bc3fc04ecc44461b1f92af0b705b09cf6a79664f",
    "mod-reagent-bank-account": "668d8960663f81604f518da2fdd852cd0e75f987",
}
CORE = [Path(p) for p in (
    "src/server/apps/worldserver/worldserver.conf.dist",
    "src/server/database/Database/Implementation/CharacterDatabase.cpp",
    "src/server/database/Database/Implementation/CharacterDatabase.h",
    "src/server/game/Challenges/LevelingChallengeMgr.cpp",
    "src/server/game/Challenges/LevelingChallengeMgr.h",
    "src/server/game/Challenges/LevelingChallengeRules.cpp",
    "src/server/game/Challenges/LevelingChallengeRules.h",
    "src/server/game/Challenges/LevelingChallengeState.h",
    "src/server/scripts/Custom/leveling_challenges.cpp",
    "src/server/scripts/Custom/leveling_oaths/README.md",
    "src/server/scripts/Custom/leveling_oaths/lua_scripts/zone_selector_ui.lua",
    "src/test/server/game/Challenges/LevelingChallengeRulesTest.cpp",
)]
MODULES = [Path(p) for p in (
    "modules/mod-ale/src/LuaEngine/methods/PlayerMethods.h",
    "modules/mod-reagent-bank-account/src/ReagentBankAccount.cpp",
    "modules/mod-reagent-bank-account/conf/mod_reagent_bank_account.conf.dist",
    "modules/mod-reagent-bank-account/SERVER_TESTING.md",
)]
LUA = CORE[-2]
WORLD_KEY = "LevelingChallenges.AccountWideRewards"
BANK_KEY = "ReagentBankAccount.EmptyOnStartup"


def normalized(data):
    return data.decode("utf-8-sig").replace("\r\n", "\n")


def encoded(text, original):
    result = text.replace("\n", "\r\n" if b"\r\n" in original else "\n").encode("utf-8")
    return (b"\xef\xbb\xbf" if original.startswith(b"\xef\xbb\xbf") else b"") + result


def previous(relative):
    if relative.parts[0] == "modules":
        module = relative.parts[1]
        repo, base, name = REPO / "modules" / module, MODULE_BASES[module], Path(*relative.parts[2:])
    else:
        repo, base, name = REPO, BASE, relative
    return subprocess.check_output(["git", "show", base + ":" + name.as_posix()], cwd=repo)


def merge(relative, current):
    final = (REPO / relative).read_bytes()
    if current is None:
        return final
    old = normalized(previous(relative)).splitlines(True)
    new = normalized(final).splitlines(True)
    text = normalized(current)
    for group in SequenceMatcher(a=old, b=new, autojunk=False).get_grouped_opcodes(3):
        before = "".join(old[group[0][1]:group[-1][2]])
        after = "".join(new[group[0][3]:group[-1][4]])
        if text.count(before) == 1:
            text = text.replace(before, after, 1)
        else:
            assert text.count(after) == 1, (str(relative), "Unreviewed source mirror difference")
    return encoded(text, current)


def config(current, key, stanza):
    text = normalized(current)
    values = re.findall(r"^\s*" + re.escape(key) + r"\s*=\s*([^\r\n#]+)", text, re.M)
    if values:
        assert [value.strip() for value in values] == ["0"], (key, "Unexpected pre-existing option")
        return current
    # Append only this setting. Preserve every existing byte and option, including credentials.
    return current + encoded("\n" + stanza.strip() + "\n", b"\r\n" if b"\r\n" in current else b"")


def source_paths():
    return CORE + MODULES + [MIGRATION.relative_to(REPO)] + sorted(
        p.relative_to(REPO) for p in Path(__file__).parent.iterdir() if p.is_file())


def stage():
    plan = []

    def add(label, root, destination, content):
        candidate = ROOT / "Staged" / label / destination.relative_to(root)
        candidate.parent.mkdir(parents=True, exist_ok=True)
        candidate.write_bytes(content)
        plan.append(dict(source=str(candidate), destination=str(destination), label=label,
                         relative=str(destination.relative_to(root)),
                         before=sha(destination) if destination.exists() else None,
                         sha256=sha(candidate)))

    world_stanza = """# Share earned challenge completions, titles and bonuses within each account.
# Active runs remain personal; stack rewards require an actual simultaneous clear by one character.
# Default: 0. Previously granted achievements/titles remain learned after disabling sharing.
LevelingChallenges.AccountWideRewards = 0
"""
    bank_stanza = """# Empty ALL stored reagents at worldserver startup (never on config reload).
# Back up the bank first. Set to 1 for the intended restart, then restore 0;
# leaving it at 1 clears banks on every startup. Sharing metadata and bags are preserved.
# Default: 0 (retain all bank contents).
ReagentBankAccount.EmptyOnStartup = 0
"""
    for label, root in SERVERS.items():
        # The update pack contains deployable files only, not source or task tools.
        for relative in source_paths() if label != "updates" else []:
            target = root / "Source/AzerothCore" / relative
            current = target.read_bytes() if target.exists() else None
            content = merge(relative, current) if relative in CORE + MODULES else (REPO / relative).read_bytes()
            add(label, root, target, content)
        target = root / "lua_scripts/zone_selector_ui.lua"
        add(label, root, target, merge(LUA, target.read_bytes()))
        for name in ("worldserver.conf", "worldserver.conf.dist"):
            target = root / "configs" / name
            add(label, root, target, config(target.read_bytes(), WORLD_KEY, world_stanza))
        target = root / "configs/modules/mod_reagent_bank_account.conf"
        add(label, root, target, config(target.read_bytes(), BANK_KEY, bank_stanza))
        # A distributed module template is useful to freshly installed servers as well.
        target = root / "configs/modules/mod_reagent_bank_account.conf.dist"
        add(label, root, target,
            (REPO / "modules/mod-reagent-bank-account/conf/mod_reagent_bank_account.conf.dist").read_bytes())
        target = root / "Data/data/sql/updates/db_characters" / MIGRATION.name
        add(label, root, target, MIGRATION.read_bytes())
    save("deployment-plan.json", plan)
    print(f"Staged {len(plan)} scoped files for all three server roots; both options default to 0.", flush=True)


def world_closed():
    result = subprocess.run(["powershell", "-NoProfile", "-Command",
        "if (Get-Process -Name worldserver -ErrorAction SilentlyContinue) { exit 1 }"],
        capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
    assert result.returncode == 0, "Stop worldserver gracefully before publishing"
    assert query("SELECT COUNT(*) FROM characters WHERE online<>0") == [["0"]], "Players remain online"


def commits():
    return {str(repo.relative_to(REPO)) or ".": subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
        for repo in (REPO, *(REPO / "modules" / name for name in MODULE_BASES))}


def publish():
    with ExitStack() as locks:
        for name in ("Burning_Legacy_Bins-build.lock", "Burning_Legacy_Bins-build", "server-publish", "server-publish.lock"):
            locks.enter_context(lease(name))
        world_closed()
        receipt = json.loads((ROOT / "build.json").read_text())
        assert receipt["passed"] and receipt["sources_unchanged"]
        assert json.loads((ROOT / "build-inputs.json").read_text()) == inputs(), "Native source changed after building"
        for name in ("native", "database", "lint", "lua"):
            assert json.loads((ROOT / f"Verification/{name}.json").read_text())["passed"], name
        plan = json.loads((ROOT / "deployment-plan.json").read_text())
        for label, root in SERVERS.items():
            for suffix, product in receipt["products"].items():
                target = root / ("worldserver." + suffix)
                plan.append(dict(source=product["path"], destination=str(target), label=label,
                                 relative=target.name, before=sha(target), sha256=product["sha256"]))
        for row in plan:
            source, destination = Path(row["source"]), Path(row["destination"])
            assert sha(source) == row["sha256"], (str(source), "Staged file changed")
            assert (sha(destination) if destination.exists() else None) in (row["before"], row["sha256"]), (
                str(destination), "Destination changed since staging")
        original = json.loads((ROOT / "Database/backup.json").read_text())["tables"]
        assert bank_snapshot() == original, "Live bank changed; refresh backup before publishing"
        # Back up every affected destination before the first live write, outside deployment roots.
        for row in plan:
            target = Path(row["destination"])
            if target.exists():
                backup = ROOT / "Before" / row["label"] / row["relative"]
                assert not backup.exists(), "Keep original rollback files; use a separate deployment receipt for retries"
                backup.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, backup)
                assert sha(backup) == sha(target)
                row["backup"] = str(backup)
        save("before-files.json", plan)
        save("Database/challenges-before.json", query("SELECT guid,data FROM character_leveling_challenges ORDER BY guid"))
        # The migration only creates absent tables and is safe for the normal updater to replay.
        query(MIGRATION.read_text())
        assert bank_snapshot() == original
        save("Database/migration.json", dict(applied=True, migration=MIGRATION.name, sha256=sha(MIGRATION)))
        installed = []
        for row in plan:
            destination = Path(row["destination"])
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(row["source"], destination)
            assert sha(destination) == row["sha256"], str(destination)
            installed.append(row)
            save("publish-progress.json", installed)
        save("published.json", dict(files=installed, commits=commits(), gameplay_verified=False,
                                    utc=datetime.now(timezone.utc).isoformat()))
    verify()


def verify():
    receipt = json.loads((ROOT / "published.json").read_text())
    for row in receipt["files"]:
        assert sha(row["destination"]) == row["sha256"], row["destination"]
    for root in SERVERS.values():
        for path, key in ((root / "configs/worldserver.conf", WORLD_KEY),
                          (root / "configs/modules/mod_reagent_bank_account.conf", BANK_KEY)):
            values = re.findall(r"^\s*" + re.escape(key) + r"\s*=\s*(\d+)\s*$", path.read_text(encoding="utf-8-sig"), re.M)
            assert values == ["0"], (str(path), key)
    assert bank_snapshot() == json.loads((ROOT / "Database/backup.json").read_text())["tables"]
    save("Verification/deployment.json", dict(passed=True, files=len(receipt["files"]), roots=list(map(str, SERVERS.values())),
         both_options_disabled=True, bank_unchanged=True))
    print(f"Verified {len(receipt['files'])} deployed file hashes; both settings disabled and live bank retained.", flush=True)


if __name__ == "__main__":
    {"stage": stage, "publish": publish, "verify": verify}[sys.argv[1]]()
