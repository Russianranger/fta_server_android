"""Verify and publish the delayed Peroth'arn eye dispersal; no database or client edits."""
from collections import Counter
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
from types import SimpleNamespace
import argparse
import ast
import contextlib
import io
import json
import re
import socket
import subprocess
import sys

REPO = Path(__file__).resolve().parents[2]
ROOT = Path(r"G:\WoW Stuff\Tools-master\Well_Of_Eternity_Eyes_20261010")
BASE = "60bac91728ad85e8f28414e34345bcb6066f63f6"
BOSS = Path("src/server/scripts/Custom/WellOfEternity/boss_fta_perotharn.cpp")
OWNED = [BOSS] + [Path("apps/well-of-eternity-palace") / name for name in
                  ("perotharn_eyes.py", "perotharn_eyes_test.cpp.in", "Perotharn_Eyes.md")]
sys.path.insert(0, str(REPO / "apps/hunter-cobra-range"))
import cobra as common


def builder():
    path = REPO / "apps/questie-server-bridge/deploy.py"
    tree = ast.parse(path.read_text())
    tree.body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and
                 n.name in ("head", "native_inputs", "build", "ready")]
    scope = dict(Path=Path, subprocess=subprocess, common=common, datetime=datetime, timezone=timezone,
                 REPO=REPO, ROOT=ROOT, BUILD=Path(r"C:\AzerothCore\Burning_Legacy_Bins"))
    exec(compile(tree, str(path), "exec"), scope)
    return SimpleNamespace(**scope)


def function(source, signature):
    start = source.index(signature)
    end = source.index("{", start) + 1
    depth = 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end].replace(" override", "")


def lint():
    source = (REPO / BOSS).read_text()
    before = subprocess.check_output(["git", "show", BASE + ":" + BOSS.as_posix()], cwd=REPO).decode()
    diagnostics = []
    for language in ("cpp", "sql"):
        path = REPO / f"apps/codestyle/codestyle-{language}.py"
        tree = ast.parse(path.read_text())
        tree.body = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom, ast.FunctionDef)) or
                     isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id.endswith("_regex")
                                                       for t in n.targets)]
        scope = {}
        exec(compile(tree, str(path), "exec"), scope)
        if language == "sql":
            continue  # This change has no SQL files or database writes.
        for check in ("multiple_blank_lines_check", "trailing_whitespace_check", "get_counter_check",
                      "get_typeid_check", "npcflags_helpers_check", "itemflag_helpers_check",
                      "itemtemplateflag_helpers_check", "qualifier_alignment_check", "misc_codestyle_check"):
            outputs = []
            for content in (before, source):
                scope.update(error_handler=False, results={})
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    scope[check](io.StringIO(content), str(BOSS))
                outputs.append(Counter(re.sub(r"(?i)(line[: ]+)[0-9]+", r"\1N", output.getvalue()).splitlines()))
            assert not outputs[1] - outputs[0], (check, outputs[1] - outputs[0])
            if outputs[1]:
                diagnostics.append(dict(check=check, reason="Unchanged baseline diagnostic"))
    subprocess.run(["git", "diff", "--check"], cwd=REPO, check=True)
    common.save(ROOT / "Lint.json", dict(passed=True, reviewed_baseline_diagnostics=diagnostics, sql_files=0))


def verify():
    lint()
    source = (REPO / BOSS).read_text()
    boss, eye = source.split("struct npc_fta_hunting_eye :", 1)
    for signature in ("void CleanupEncounter()", "void EndHunt("):
        assert "events.CancelEvent(EVENT_SUMMON_EYES);" in function(boss, signature)
    for signature in ("void Reset()", "void EnterEvadeMode(", "void JustDied("):
        assert "CleanupEncounter();" in function(boss, signature)
    assert "case EVENT_SUMMON_EYES:\n                    SummonEyes();" in boss
    assert "_dispersing = true;" in function(eye, "void Reset()")
    assert "events.ScheduleEvent(EVENT_EYE_MOVE, 1ms);" in function(eye, "void Reset()")
    assert "constexpr uint32 HuntDuration = 20000;" in source
    old = subprocess.check_output(["git", "show", BASE + ":" + BOSS.as_posix()], cwd=REPO).decode()
    old_eye = old.split("struct npc_fta_hunting_eye :", 1)[1]
    assert function(old_eye, "void UpdateAI(") == function(eye, "void UpdateAI(")
    fixture = Path(__file__).with_name("perotharn_eyes_test.cpp.in").read_text()
    events_header = (REPO / "src/common/Utilities/EventMap.h").read_text()
    events_cpp = (REPO / "src/common/Utilities/EventMap.cpp").read_text()
    events_header = re.sub(r'#include "(?:Define|Duration).h"', '', events_header)
    events_cpp = re.sub(r'#include "(?:EventMap|Random).h"', '', events_cpp)
    replacements = {
        "EVENT_MAP": events_header + "\n" + events_cpp,
        "ENUMS": "\n".join(function(source, token) + ";" for token in
                           ("enum Events :", "enum Texts :", "enum class Phase :")),
        "CONSTANTS": source[source.index("Position const ArenaCenter"):source.index("// Roster pointers")],
        "BOSS_METHODS": "\n".join(function(boss, token) for token in
                                 ("uint32 GetData(", "void BeginHunt()", "void SummonEyes()")),
        "EYE_METHODS": function(eye, "void SearchArena()"),
    }
    for key, value in replacements.items():
        fixture = fixture.replace("@" + key + "@", value)
    folder = ROOT / "Verification"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "eyes.cpp").write_text(fixture)
    (folder / "CMakeLists.txt").write_text('cmake_minimum_required(VERSION 3.25)\n'
        'project(PerotharnEyes LANGUAGES CXX)\nset(CMAKE_CXX_STANDARD 20)\n'
        'add_executable(eyes eyes.cpp)\ntarget_compile_definitions(eyes PRIVATE _USE_MATH_DEFINES)\n')
    for label, args in (
        ("configure", ["cmake", "-S", folder, "-B", folder / "build", "-G", "Visual Studio 18 2026"]),
        ("build", ["cmake", "--build", folder / "build", "--config", "Debug", "--parallel", "1", "--", "/nr:false"]),
        ("run", [folder / "build/Debug/eyes.exe"]),
    ):
        result = subprocess.run(list(map(str, args)), capture_output=True)
        (folder / (label + ".log")).write_bytes(result.stdout + result.stderr)
        assert result.returncode == 0, (label, result.stdout[-4000:], result.stderr[-1000:])
    common.save(ROOT / "Verification.json", dict(passed=True, native=result.stdout.decode().strip(),
        source_hashes={str(p): common.digest(REPO / p) for p in OWNED}, gameplay_verified=False))
    print(result.stdout.decode().strip(), flush=True)


def stage():
    plan = []
    for label, root in common.SERVERS.items():
        for relative in OWNED:
            destination = root / "Source/AzerothCore" / relative
            current = destination.read_bytes() if destination.exists() else None
            result = (REPO / relative).read_bytes()
            if relative == BOSS and current is not None:
                before = subprocess.check_output(["git", "show", BASE + ":" + relative.as_posix()], cwd=REPO)
                a = before.decode("utf-8-sig").replace("\r\n", "\n").splitlines(True)
                b = result.decode("utf-8-sig").replace("\r\n", "\n").splitlines(True)
                text = current.decode("utf-8-sig").replace("\r\n", "\n")
                for group in SequenceMatcher(a=a, b=b, autojunk=False).get_grouped_opcodes(3):
                    old = "".join(a[group[0][1]:group[-1][2]])
                    new = "".join(b[group[0][3]:group[-1][4]])
                    if text.count(old) == 1:
                        text = text.replace(old, new, 1)
                    else:
                        assert text.count(new) == 1, (destination, "Source mirror drift")
                result = text.replace("\n", "\r\n" if b"\r\n" in current else "\n").encode()
            candidate = ROOT / "Staged" / label / relative
            common.publisher.install_bytes(candidate, result)
            plan.append(dict(source=str(candidate), destination=str(destination), sha256=common.sha(result),
                             before=common.sha(current) if current is not None else None))
    common.save(ROOT / "Source_Plan.json", plan)
    with common.connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT entry, name, ScriptName FROM creature_template WHERE entry IN (939001,939020)")
        rows = list(cur.fetchall())
        assert {r["ScriptName"] for r in rows} == {"boss_fta_perotharn", "npc_fta_hunting_eye"}
        common.save(ROOT / "Bindings.json", rows)
    print("All three source mirrors staged; live eye/boss bindings verified", flush=True)


def publish():
    receipt = builder().ready()
    checks = common.load(ROOT / "Verification.json")
    assert checks["passed"]
    assert all(common.digest(REPO / p) == digest for p, digest in checks["source_hashes"].items())
    plan = common.load(ROOT / "Source_Plan.json")
    with common.lease("server-publish"):
        common.publisher.closed(("worldserver",))
        for row in plan:
            target = Path(row["destination"])
            actual = common.digest(target) if target.exists() else None
            assert actual in (row["before"], row["sha256"]), (target, "Source drift")
            assert common.digest(row["source"]) == row["sha256"]
        with common.connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online<>0")
            assert cur.fetchone()["n"] == 0
        files = [common.copy(r["source"], r["destination"]) for r in plan]
        for root in common.SERVERS.values():
            for extension, product in receipt["products"].items():
                files.append(common.copy(product["path"], root / f"worldserver.{extension}"))
        common.save(ROOT / "Published.json", dict(files=files, source_head=receipt["source_head"],
            worldserver_sha256=receipt["products"]["exe"]["sha256"], gameplay_verified=False))
    print("Published binaries, symbols and scoped source updates to all three F:/G: servers", flush=True)


def start():
    receipt = common.load(ROOT / "Published.json")
    with common.lease("server-publish"):
        common.publisher.closed(("worldserver",))
        assert common.digest(common.SERVERS["dinklepack"] / "worldserver.exe") == receipt["worldserver_sha256"]
        command = "$eyeProcess=Start-Process -FilePath 'F:\\Desktop\\Dinklepack\\worldserver.exe' "
        command += "-ArgumentList @('-c','configs/worldserver.conf') -WorkingDirectory 'F:\\Desktop\\Dinklepack' "
        command += "-WindowStyle Hidden -PassThru; $eyeProcess.Id"
        pid = int(subprocess.check_output(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                                         text=True, stdin=subprocess.DEVNULL).strip())
        common.save(ROOT / "Started.json", dict(pid=pid, utc=datetime.now(timezone.utc).isoformat()))
    print("Updated worldserver started", flush=True)


def installed():
    receipt = common.load(ROOT / "Published.json")
    assert all(common.digest(r["path"]) == r["sha256"] for r in receipt["files"])
    started = common.load(ROOT / "Started.json")
    command = "Get-CimInstance Win32_Process -Filter \"Name='worldserver.exe'\" | "
    command += "Select-Object ProcessId,ExecutablePath | ConvertTo-Json -Compress"
    process = json.loads(subprocess.check_output(["powershell.exe", "-NoProfile", "-Command", command], text=True))
    root = common.SERVERS["dinklepack"]
    assert process["ProcessId"] == started["pid"] and process["ExecutablePath"] == str(root / "worldserver.exe")
    log = root / "Logs/Server.log"
    assert log.stat().st_mtime >= datetime.fromisoformat(started["utc"]).timestamp()
    assert "(worldserver-daemon) ready..." in log.read_text(errors="replace")
    errors = (root / "Logs/Errors.log").read_text(errors="replace")
    assert not errors.strip(), errors[-3000:]
    with socket.create_connection(("127.0.0.1", 8085), timeout=5) as stream:
        header = b""
        while len(header) < 4:
            part = stream.recv(4 - len(header))
            assert part
            header += part
        assert int.from_bytes(header[2:4], "little") == 0x01EC
    common.save(ROOT / "Final_Verification.json", dict(passed=True, process=process,
        source_head=receipt["source_head"], files=len(receipt["files"]), startup_ready=True, gameplay_verified=False))
    print("All deployed hashes, active process, clean startup and world socket verified", flush=True)


if __name__ == "__main__":
    ROOT.mkdir(parents=True, exist_ok=True)
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("verify", "stage", "build", "publish", "start", "installed"))
    {"verify": verify, "stage": stage, "build": lambda: builder().build(), "publish": publish,
     "start": start, "installed": installed}[parser.parse_args().mode]()
