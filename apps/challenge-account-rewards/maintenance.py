"""Reproducible tests, database backup and build for shared challenge rewards and bank startup clearing."""
from contextlib import ExitStack, contextmanager
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import msvcrt
import os
import re
import subprocess
import sys

REPO = Path(__file__).resolve().parents[2]
ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Account_Challenge_Rewards_20261014")
SERVER = Path(r"F:\Desktop\Dinklepack")
BUILD = Path(r"C:\AzerothCore\Burning_Legacy_Bins")
LOCKS = Path(r"G:\Codex_AtomicDeployment")
MIGRATION = REPO / "data/sql/updates/pending_db_characters/rev_20261014120000_account_challenge_rewards_zz_custom.sql"
BANK_TABLES = ("mod_reagent_bank_account", "mod_reagent_bank_account_meta",
               "mod_reagent_bank_share_members", "mod_reagent_bank_share_invites")
CMAKE = r"C:\Program Files\Microsoft Visual Studio\18\Insiders\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe"


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save(name, value):
    path = ROOT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def sql_command(database=None, dump=False):
    config = (SERVER / "configs/worldserver.conf").read_text(encoding="utf-8-sig")
    fields = re.search(r'^\s*CharacterDatabaseInfo\s*=\s*"([^"]+)"', config, re.M).group(1).split(";")
    environment = os.environ.copy()
    environment["MYSQL_PWD"] = fields[3]
    command = [str(SERVER / "mysql/bin" / ("mysqldump.exe" if dump else "mysql.exe")), "--protocol=TCP",
               "--host=" + fields[0], "--port=" + fields[1], "--user=" + fields[2], "--default-character-set=utf8mb4"]
    if dump:
        command += ["--single-transaction", "--skip-lock-tables", "--hex-blob", "--no-tablespaces",
                    database or fields[4], *BANK_TABLES]
    else:
        command += ["--batch", "--skip-column-names", "--database=" + (database or fields[4])]
    return command, environment


def query(sql, database=None):
    command, environment = sql_command(database)
    result = subprocess.run(command, input=sql, text=True, encoding="utf-8", capture_output=True,
                            env=environment, timeout=60, creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise RuntimeError("Database command failed: " + result.stderr)
    return [line.split("\t") for line in result.stdout.splitlines()]


def bank_snapshot(database=None):
    result = {}
    for table in BANK_TABLES:
        rows = query(f"SELECT * FROM `{table}` ORDER BY 1,2;", database)
        result[table] = dict(rows=len(rows), sha256=hashlib.sha256(json.dumps(rows).encode()).hexdigest())
    result["totals"] = query("SELECT COUNT(*),COALESCE(SUM(amount),0) FROM mod_reagent_bank_account;", database)[0]
    return result


def backup():
    path = ROOT / "Database/reagent-bank-before.sql"
    assert not path.exists(), "Keep the original backup; do not overwrite it"
    path.parent.mkdir(parents=True, exist_ok=True)
    before = bank_snapshot()
    command, environment = sql_command(dump=True)
    with path.open("wb") as output:
        result = subprocess.run(command, stdout=output, stderr=subprocess.PIPE, env=environment,
                                timeout=60, creationflags=subprocess.CREATE_NO_WINDOW)
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    assert before == bank_snapshot(), "Bank changed during backup; retain dump and capture a fresh snapshot"
    save("Database/backup.json", dict(path=str(path), sha256=sha(path), tables=before,
                                    utc=datetime.now(timezone.utc).isoformat()))
    print(f"Backed up {before['totals'][0]} reagent rows ({before['totals'][1]} items) and sharing metadata.", flush=True)


def prepared(name):
    source = (REPO / "src/server/database/Database/Implementation/CharacterDatabase.cpp").read_text()
    match = re.search(r"PrepareStatement\(" + name + r",\s*((?:\"[^\"]*\"\s*)+),\s*CONNECTION_\w+\)", source)
    assert match, name
    return "".join(re.findall(r'"([^"]*)"', match[1]))


def bind(sql, values):
    assert sql.count("?") == len(values)
    for value in values:
        assert isinstance(value, int) and value >= 0
        sql = sql.replace("?", str(value), 1)
    return sql + ";"


def database_tests():
    name = "codex_challenge_fixture_" + datetime.now().strftime("%Y%m%d%H%M%S")
    assert re.fullmatch(r"codex_challenge_fixture_\d{14}", name)
    query(f"CREATE DATABASE `{name}`;")
    try:
        query((ROOT / "Database/reagent-bank-before.sql").read_text(encoding="utf-8"), name)
        baseline = json.loads((ROOT / "Database/backup.json").read_text())["tables"]
        assert bank_snapshot(name) == baseline, "SQL backup did not restore exactly"
        for _ in range(2):
            query(MIGRATION.read_text(), name)
        assert bank_snapshot(name) == baseline, "Migration changed bank contents"
        upsert = prepared("CHAR_UPSERT_ACCOUNT_CHALLENGE_REWARDS")
        # Each character cleared four different challenges together; combined eight must remain tier two.
        first = [100, 15, 2, 15, 2, 15, 2, 15, 2]
        second = [100, 240, 2, 240, 2, 240, 2, 240, 2]
        query(bind(upsert, first) + bind(upsert, second) + bind(upsert, first), name)
        assert query(prepared("CHAR_SEL_ACCOUNT_CHALLENGE_REWARDS"), name) == [
            ["100", "255", "2", "255", "2", "255", "2", "255", "2"]]
        # Different accounts are isolated, and different bracket clears do not synthesize mastery.
        query(bind(upsert, [200, 511, 4, 0, 0, 0, 0, 0, 0]) +
              bind(upsert, [200, 0, 0, 511, 4, 0, 0, 0, 0]), name)
        assert query("SELECT mastery,full_stack FROM account_leveling_challenge_rewards WHERE account=200", name) == [["0", "0"]]
        # Atomic OR/GREATEST remains monotonic across independently connected writers.
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda i: query(bind(upsert, [300, 1 << i, 0, 0, 0, 0, 0, 0, 0]), name), range(9)))
        assert query("SELECT completed_azeroth,stack_azeroth FROM account_leveling_challenge_rewards WHERE account=300", name) == [["511", "0"]]
        # Clear all physical ownership modes, including shared bank owners, using production SQL.
        query("INSERT INTO mod_reagent_bank_account VALUES (4000000,0,2589,5,10),"
              "(0,4000001,2770,7,11),(4000002,0,2318,6,12);", name)
        metadata = {k: v for k, v in bank_snapshot(name).items() if k not in (BANK_TABLES[0], "totals")}
        query("START TRANSACTION;" + prepared("CHAR_DEL_ALL_REAGENT_BANK_ITEMS") + ";COMMIT;", name)
        assert query(prepared("CHAR_SEL_REAGENT_BANK_TOTALS"), name) == [["0", "0"]]
        assert {k: v for k, v in bank_snapshot(name).items() if k not in (BANK_TABLES[0], "totals")} == metadata
        assert bank_snapshot() == baseline, "Live bank contents changed during isolated verification"
        save("Verification/database.json", dict(passed=True, backup_restored=True, migration_idempotent=True,
             concurrent_reward_merges=True, no_synthetic_stacks=True, bank_clear_verified=True,
             live_bank_unchanged=True, fixture=name))
        print("Database tests passed: backup restoration, idempotence, concurrent reward merging and isolated bank clearing.", flush=True)
    finally:
        query(f"DROP DATABASE `{name}`;")


def function(source, signature):
    start = source.index(signature)
    brace = source.index("{", start)
    end, depth = brace + 1, 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]


def run(folder, name, command):
    result = subprocess.run(list(map(str, command)), cwd=folder, capture_output=True,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    (folder / (name + ".log")).write_bytes(result.stdout + result.stderr)
    assert result.returncode == 0, f"{name} failed; inspect {folder / (name + '.log')}"
    return result.stdout.decode(errors="replace")


def native():
    folder = ROOT / "Verification/Native"
    folder.mkdir(parents=True, exist_ok=True)
    bank = (REPO / "modules/mod-reagent-bank-account/src/ReagentBankAccount.cpp").read_text()
    manager = (REPO / "src/server/game/Challenges/LevelingChallengeMgr.cpp").read_text()
    fixture = Path(__file__).with_name("Lifecycle.cpp.in").read_text()
    for token, source in {
        "EMPTY_BANKS": function(bank, "    static bool EmptyBanksOnStartup()"),
        "BANK_WORLD": function(bank, "class mod_reagent_bank_account_worldscript") + ";",
        "GET_REWARDS": function(manager, "Rewards LevelingChallengeMgr::GetRewards("),
        "GET_BONUSES": function(manager, "Bonuses LevelingChallengeMgr::GetBonuses("),
        "PREPARE_MONEY": function(manager, "MoneyAward LevelingChallengeMgr::PrepareMoney("),
    }.items():
        fixture = fixture.replace("@" + token + "@", source)
    assert not re.search(r"@[A-Z_]+@", fixture)
    (folder / "Lifecycle.cpp").write_text(fixture)
    delivery = Path(__file__).with_name("RewardDelivery.cpp.in").read_text()
    for token, signature in {
        "SAVE_ACCOUNT": "    void SaveAccountRewards(", "UNLOCK": "    void Unlock(",
        "LOAD_ACCOUNT": "void LevelingChallengeMgr::LoadAccountRewards(",
        "SAVE": "void LevelingChallengeMgr::Save(", "CLOSE_CAMPAIGN": "void LevelingChallengeMgr::CloseCampaign(",
        "RECONCILE": "void LevelingChallengeMgr::Reconcile(", "GET_REWARDS": "Rewards LevelingChallengeMgr::GetRewards(",
        "GET_BONUSES": "Bonuses LevelingChallengeMgr::GetBonuses(",
    }.items():
        delivery = delivery.replace("@" + token + "@", function(manager, signature))
    assert not re.search(r"@[A-Z_]+@", delivery)
    (folder / "RewardDelivery.cpp").write_text(delivery)
    gtest = Path(r"G:\WoW Stuff\Tools-master\Leveling_Challenge_NPCBots_20261009\Verification\Native\build\_deps\googletest-src")
    assert (gtest / "CMakeLists.txt").exists()
    rules = REPO / "src/server/game/Challenges"
    tests = REPO / "src/test/server/game/Challenges/LevelingChallengeRulesTest.cpp"
    (folder / "CMakeLists.txt").write_text(f'''cmake_minimum_required(VERSION 3.25)
project(AccountChallenges LANGUAGES CXX)
set(CMAKE_CXX_STANDARD 20)
set(gtest_force_shared_crt ON CACHE BOOL "" FORCE)
add_subdirectory("{gtest.as_posix()}" googletest EXCLUDE_FROM_ALL)
add_executable(challenge_tests "{tests.as_posix()}" Lifecycle.cpp RewardDelivery.cpp
    "{rules.as_posix()}/LevelingChallengeRules.cpp")
target_include_directories(challenge_tests PRIVATE "{rules.as_posix()}" "{REPO.as_posix()}/src/common")
target_link_libraries(challenge_tests PRIVATE GTest::gtest_main)
''')
    run(folder, "configure", [CMAKE, "-S", folder, "-B", folder / "build", "-G", "Visual Studio 18 2026"])
    run(folder, "build", [CMAKE, "--build", folder / "build", "--config", "Debug", "--parallel", "2"])
    result = run(folder, "tests", [folder / "build/Debug/challenge_tests.exe"])
    print(result[-500:], flush=True)
    save("Verification/native.json", dict(passed=True, output=result))


@contextmanager
def lease(name):
    with (LOCKS / name).open("a+b") as stream:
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


def inputs():
    result = {}
    for top in ("src", "modules", "deps"):
        for base, dirs, files in os.walk(REPO / top):
            dirs[:] = [n for n in dirs if n not in (".git", ".vs", "build", "out", "node_modules", "__pycache__")]
            for name in files:
                path = Path(base) / name
                if path.suffix in (".cpp", ".c", ".h", ".hpp", ".inl", ".inc", ".in", ".cmake") or name == "CMakeLists.txt":
                    result[str(path)] = sha(path)
    result[str(REPO / "CMakeLists.txt")] = sha(REPO / "CMakeLists.txt")
    return result


def build():
    with ExitStack() as stack:
        for name in ("Burning_Legacy_Bins-build.lock", "Burning_Legacy_Bins-build"):
            stack.enter_context(lease(name))
        before = inputs()
        save("build-inputs.json", before)
        heads = {str(repo.relative_to(REPO)): subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
            for repo in (REPO, REPO / "modules/mod-ale", REPO / "modules/mod-reagent-bank-account")}
        environment = os.environ.copy()
        environment["_CL_"] = (environment.get("_CL_", "") + " /MP2").strip()
        with (ROOT / "build.log").open("w", encoding="utf-8") as output:
            revision = subprocess.run([CMAKE, "-S", str(REPO), "-B", str(BUILD)],
                stdout=output, stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW)
            assert revision.returncode == 0, "Revision generation failed; inspect build.log"
            result = subprocess.run([CMAKE, "--build", str(BUILD), "--config", "Release", "--target",
                "worldserver", "--parallel", "1", "--", "/p:BuildInParallel=false", "/p:CL_MPCount=2", "/nr:false"],
                env=environment, stdout=output, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
        unchanged = before == inputs()
        heads_unchanged = all(subprocess.check_output(["git", "rev-parse", "HEAD"],
            cwd=REPO / name, text=True).strip() == head for name, head in heads.items())
        receipt = dict(passed=result.returncode == 0 and unchanged and heads_unchanged, exit_code=result.returncode,
                       sources_unchanged=unchanged, commits=heads, commits_unchanged=heads_unchanged,
                       utc=datetime.now(timezone.utc).isoformat())
        if receipt["passed"]:
            receipt["products"] = {suffix: dict(path=str(BUILD / "bin/Release" / ("worldserver." + suffix)),
                sha256=sha(BUILD / "bin/Release" / ("worldserver." + suffix))) for suffix in ("exe", "pdb")}
        save("build.json", receipt)
        assert receipt["passed"], "Inspect build.log/build.json"
        print("Worldserver build passed with unchanged source inputs.", flush=True)


if __name__ == "__main__":
    ROOT.mkdir(parents=True, exist_ok=True)
    {"backup": backup, "database-tests": database_tests, "native": native, "build": build}[sys.argv[1]]()
