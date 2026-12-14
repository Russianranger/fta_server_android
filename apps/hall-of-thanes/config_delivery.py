"""Append only missing Hall/MCR and Questie settings; preserve each deployment's existing values."""
from contextlib import ExitStack
import hashlib
import os
from pathlib import Path
import re
import shutil

from common import LEVEL_MIGRATION, REPO, ROOT, SERVERS, save
from publish import digest, lease


def merge(raw, fragment):
    raw = raw.replace(b"HALL OF THANES - level 30, normal five-player dungeon, map 903",
                      b"HALL OF THANES - level 13, minimum level 10, normal five-player dungeon, map 903")
    existing = set(re.findall(rb"(?m)^\s*([\w.]+)\s*=", raw))
    missing = []
    for line in fragment.splitlines():
        match = re.match(rb"\s*([\w.]+)\s*=", line)
        if match and match[1] not in existing:
            missing.append(line)
    if not missing:
        return raw
    return raw + b"\n\n# Hall of Thanes map rates and Questie server bridge\n" + b"\n".join(missing) + b"\n"


def main():
    fragment = (REPO / "apps/hall-of-thanes/config/worldserver.conf.fragment").read_bytes()
    plan = []
    with ExitStack() as stack:
        for name in ("server-publish", "server-publish.lock"):
            stack.enter_context(lease(name))
        for profile, root in SERVERS.items():
            mirror = root / "Source/AzerothCore"
            candidates = [root / "configs/worldserver.conf", root / "configs/worldserver.conf.dist",
                          mirror / "src/server/apps/worldserver/worldserver.conf.dist"]
            files = []
            for target in candidates:
                if target.exists():
                    files.append((target, merge(target.read_bytes(), fragment)))
            source = REPO / "src/server/scripts/Custom/Custom_NPC/MapCreatureRates.cpp"
            target = mirror / source.relative_to(REPO)
            raw = target.read_bytes()
            if b'"HallOfThanes"' not in raw:
                pattern = rb'(?m)^(\s*\{ 902, "DarkPortalVanguard"[^\r\n]+\r?\n)'
                updated, count = re.subn(pattern,
                    rb'\1        { 903, "HallOfThanes",           "Hall of Thanes" },\n', raw)
                assert count == 1, target
                files.append((target, updated))
            for source in (REPO / "apps/hall-of-thanes").rglob("*"):
                if source.is_file() and "__pycache__" not in source.parts:
                    files.append((mirror / source.relative_to(REPO), source.read_bytes()))
            source = REPO / "src/server/scripts/Custom/HallOfThanes/instance_hall_of_thanes.cpp"
            files.append((mirror / source.relative_to(REPO), source.read_bytes()))
            source = REPO / "data/sql/updates/pending_db_world" / LEVEL_MIGRATION
            for target in (mirror / source.relative_to(REPO), root / "Data/data/sql/updates/db_world" / source.name):
                files.append((target, source.read_bytes()))
            for target, raw in files:
                before = digest(target) if target.exists() else None
                after = hashlib.sha256(raw).hexdigest()
                if before == after:
                    continue
                backup = ROOT / "Rollback/Final_Config_Source" / before if before else None
                if backup and not backup.exists():
                    backup.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(target, backup)
                staging = Path(r"F:\Codex_Deployment_Staging\HallOfThanes_20261019") if target.drive.upper() == "F:" \
                    else Path(r"G:\Codex_AtomicDeployment\HallOfThanes_20261019")
                staging = staging / "Final_Config_Source" / after
                staging.parent.mkdir(parents=True, exist_ok=True)
                target.parent.mkdir(parents=True, exist_ok=True)
                staging.write_bytes(raw)
                os.replace(staging, target)
                assert digest(target) == after
                plan.append(dict(profile=profile, target=str(target), before=before, after=after,
                                 backup=str(backup) if backup else None))
            print("Merged Hall/MCR and Questie settings and scoped source:", profile, flush=True)
    save(ROOT / "Reports/Config_Source_Installed.json", dict(files=plan, preexisting_config_values_preserved=True))


if __name__ == "__main__":
    main()
