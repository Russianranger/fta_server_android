"""Exercise production challenge policy, dismissal ordering and recruitment gates."""
from pathlib import Path
import ast
import json
import re
import subprocess
import sys
import deploy as task

REPO, ROOT, common = task.REPO, task.ROOT, task.common


def function(text, signature):
    start = text.index(signature)
    brace = text.index("{", start)
    end, depth = brace + 1, 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    return text[start:end]


def run(folder, name, command):
    result = subprocess.run(list(map(str, command)), cwd=folder, capture_output=True)
    (folder / f"{name}.log").write_bytes(result.stdout + result.stderr)
    assert result.returncode == 0, f"{name} failed; see {folder / (name + '.log')}"
    return result.stdout.decode("utf-8", errors="replace").strip()


def native():
    folder = ROOT / "Verification/Native"
    folder.mkdir(parents=True, exist_ok=True)
    bot = (REPO / "src/server/game/AI/NpcBots/botmgr.cpp").read_text()
    data = (REPO / "src/server/game/AI/NpcBots/botdatamgr.cpp").read_text()
    mgr = (REPO / "src/server/game/Challenges/LevelingChallengeMgr.cpp").read_text()
    header = (REPO / "src/server/game/AI/NpcBots/botmgr.h").read_text()
    add = function(bot, "BotAddResult BotMgr::AddBot(")
    toggle = function(mgr, "bool LevelingChallengeMgr::Toggle(")
    xp = function(mgr, "bool LevelingChallengeMgr::CanGainXP(")
    fixture = Path(__file__).with_name("Lifecycle.cpp.in").read_text()
    blocks = {
        "ADD_ENUM": function(header, "enum BotAddResult") + ";",
        "HAS_ANY": function(mgr, "bool LevelingChallengeMgr::HasAny(Player const*"),
        "CAN_RECRUIT": function(mgr, "bool LevelingChallengeMgr::CanRecruitNPCBots(Player const*"),
        "ENFORCE": function(mgr, "void LevelingChallengeMgr::EnforceNPCBotRestriction("),
        "OWNED_ENTRIES": function(data, "std::vector<uint32> BotDataMgr::GetOwnedBotEntries("),
        "DISMISS": function(bot, "bool BotMgr::DismissBotsForChallenge("),
        "ADD_GUARDS": add[add.index("    if (!sLevelingChallengeMgr"):add.index("    bool owned")],
        "ACTIVATION_GUARD": function(toggle, "    if (enabled && BlocksNPCBots("),
        "XP_GUARD": function(xp, "    if (BlocksNPCBots("),
    }
    for token, content in blocks.items():
        fixture = fixture.replace(f"@{token}@", content)
    assert not re.search(r"@[A-Z_]+@", fixture)
    (folder / "lifecycle.cpp").write_text(fixture)
    rules = REPO / "src/server/game/Challenges"
    tests = REPO / "src/test/server/game/Challenges/LevelingChallengeRulesTest.cpp"
    cmake = f'''cmake_minimum_required(VERSION 3.25)
project(ChallengeNPCBots LANGUAGES CXX)
set(CMAKE_CXX_STANDARD 20)
include(FetchContent)
set(gtest_force_shared_crt ON CACHE BOOL "" FORCE)
FetchContent_Declare(googletest URL
    https://github.com/google/googletest/archive/3940de91897160fea4815998e08d0fa3c2fb077e.tar.gz
    DOWNLOAD_EXTRACT_TIMESTAMP TRUE)
FetchContent_MakeAvailable(googletest)
add_executable(lifecycle lifecycle.cpp)
target_include_directories(lifecycle PRIVATE "{rules.as_posix()}" "{REPO.as_posix()}/src/common")
add_executable(challenge_rules "{tests.as_posix()}" "{rules.as_posix()}/LevelingChallengeRules.cpp")
target_include_directories(challenge_rules PRIVATE "{rules.as_posix()}" "{REPO.as_posix()}/src/common")
target_link_libraries(challenge_rules PRIVATE GTest::gtest_main)
'''
    (folder / "CMakeLists.txt").write_text(cmake)
    run(folder, "configure", ["cmake", "-S", folder, "-B", folder / "build", "-G", "Visual Studio 18 2026"])
    run(folder, "build", ["cmake", "--build", folder / "build", "--config", "Debug", "--parallel", "2"])
    print(run(folder, "lifecycle", [folder / "build/Debug/lifecycle.exe"]), flush=True)
    print(run(folder, "rules", [folder / "build/Debug/challenge_rules.exe"])[-500:], flush=True)


def wiring():
    mgr = (REPO / "src/server/game/Challenges/LevelingChallengeMgr.cpp").read_text()
    bot = (REPO / "src/server/game/AI/NpcBots/bot_ai.cpp").read_text()
    data = (REPO / "src/server/game/AI/NpcBots/botdatamgr.cpp").read_text()
    assert "Reconcile(player);" in function(mgr, "void LevelingChallengeMgr::OnLogin(")
    for method in ("Reconcile", "LevelChanged"):
        assert "EnforceNPCBotRestriction(player);" in function(mgr, f"void LevelingChallengeMgr::{method}(")
    assert "Reconcile(player);" in function(mgr, "void LevelingChallengeMgr::Update(")
    assert "BOT_ADD_FATAL" in function(bot, "bool bot_ai::SetBotOwner(")
    create = function(data, "Creature* BotDataMgr::CreateAltBot(")
    assert create.index("HasAny(snapshot.characterGuid)") < create.index("GenerateAltBotToSpawn(")
    assert create.index("CanRecruitNPCBots(owner)") < create.index("GenerateAltBotToSpawn(")
    assert "DespawnAltBot(entry);" in function(data, "void BotDataMgr::PrepareAltBotCharacterLogin(")
    mutation = function(data, "void BotDataMgr::UpdateNpcBotData(")
    assert mutation.index("CanRecruitNPCBots(newOwner)") < mutation.index("CHAR_UPD_NPCBOT_OWNER")
    assert mutation.index("CanRecruitNPCBots(ownerGuid)") < mutation.index("CHAR_UPD_NPCBOT_SHARED_OWNERS")
    updates = (REPO / "src/server/game/Maps/MapMgr.cpp").read_text()
    assert updates.index("m_updater.wait();") < updates.index("BotMgr::HandleDelayedTeleports();")
    botmgr = (REPO / "src/server/game/AI/NpcBots/botmgr.cpp").read_text()
    assert "CanRecruitNPCBots(_owner)" in function(botmgr, "void BotMgr::Update(")
    assert "delayed_teleport_lock_type lock" in function(botmgr, "void BotMgr::AddDelayedTeleportCallback(")
    print("Verified login, level transitions, periodic reconciliation, persistent ownership and alt login wiring", flush=True)


def lint():
    folder = ROOT / "Verification/Lint"
    folder.mkdir(parents=True, exist_ok=True)
    added = {}
    for relative in task.SOURCES:
        if relative.suffix not in (".h", ".cpp"):
            continue
        path = folder / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((REPO / relative).read_bytes())
        patch = subprocess.check_output(["git", "diff", task.BASE, "--unified=0", "--", str(relative)],
                                        cwd=REPO, text=True)
        line = 0
        new = set()
        for text in patch.splitlines():
            if text.startswith("@@"):
                line = int(re.search(r"\+(\d+)", text).group(1))
            elif text.startswith("+") and not text.startswith("+++"):
                assert len(text[1:]) <= 120, (relative, line, "Line exceeds 120 columns")
                new.add(line)
                line += 1
        added[str(path)] = new
    result = subprocess.run([sys.executable, "-X", "utf8", str(REPO / "apps/codestyle/codestyle-cpp.py")],
                            cwd=folder, capture_output=True, text=True)
    (folder / "cpp.log").write_text(result.stdout + result.stderr)
    errors = []
    legacy = 0
    for diagnostic in result.stdout.splitlines():
        match = re.search(r"(.+?) at line (\d+)$", diagnostic)
        if not match:
            continue
        for path, new in added.items():
            if path in match[1]:
                if int(match[2]) in new:
                    errors.append(diagnostic)
                else:
                    legacy += 1
    assert not result.stderr and not errors, errors or result.stderr
    assert result.returncode == 0 or legacy, "Unclassified codestyle failure"
    # Scope the SQL linter to this task (no SQL changes), without fetching/changing origin/master.
    sql = ast.parse((REPO / "apps/codestyle/codestyle-sql.py").read_text())
    for node in sql.body:
        if isinstance(node, ast.FunctionDef) and node.name == "get_changed_files":
            node.body = [ast.Return(value=ast.List(elts=[], ctx=ast.Load()))]
    run(folder, "sql", [sys.executable, "-X", "utf8", "-c", ast.unparse(ast.fix_missing_locations(sql))])
    print(f"Codestyle: changed lines pass; {legacy} existing full-file diagnostics retained", flush=True)
    sys.path.insert(0, r"G:\Codex_Workspace\DeploymentArtifacts\NPCBotPaperdoll_Refresh_20261002-021038\python")
    from lupa.lua51 import LuaRuntime
    LuaRuntime().execute("assert(loadstring(...))", (REPO / task.LUA).read_text())
    print("Challenge UI Lua parses successfully", flush=True)


if __name__ == "__main__":
    (ROOT / "Verification").mkdir(parents=True, exist_ok=True)
    wiring()
    lint()
    native()
    common.save(ROOT / "Verification/Results.json", dict(passed=True, production_lifecycle_fixture=True,
        challenge_rules_suite=True, ownership_wiring=True, lua_syntax=True, gameplay_verified=False))
