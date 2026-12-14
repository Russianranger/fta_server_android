"""Exercise access boundaries, isolated SQL migrations and lossless asset contracts."""

from collections import Counter
from pathlib import Path
import ast
import contextlib
import io
import re
import struct
import subprocess
from woe_loot import ROOT, REPO, common

authoring = common.module("woe_authoring", Path(__file__).with_name("author.py"))
SQL, MELEE, predicate = authoring.SQL, authoring.MELEE, authoring.predicate

MODULE = REPO / "modules/mod-individual-progression"
CPP = MODULE / "src/IndividualProgressionPlayer.cpp"
MODULE_BASE = "4db2a2efbc4fa013ed187533605c98f72a58581c"
TABLES = ("item_template", "reference_loot_template", "creature_template", "dungeon_access_template")


def statements():
    text = re.sub(r"(?m)^\s*--.*$", "", SQL.read_text())
    return [s.strip() for s in text.split(";") if s.strip() not in ("", "START TRANSACTION", "COMMIT")]


def snapshot(cursor):
    result = {}
    for name in TABLES:
        cursor.execute(f"SELECT * FROM `{name}` WHERE " + predicate(name))
        result[name] = sorted(cursor.fetchall(), key=repr)
    return result


def database():
    owned = common.load(ROOT / "Owned_SQL_Rows.json")
    report = {}
    previous = None
    with common.connect() as conn, conn.cursor() as cur:
        before = snapshot(cur)
        schema = {}
        keys = {}
        audited = common.load(ROOT / "Audit/Database.json")
        assert {r["entry"] for r in before["item_template"]} == {r["entry"] for r in audited["existing_items"]}
        for r in before["item_template"]:
            old = next(x for x in audited["existing_items"] if x["entry"] == r["entry"])
            assert r == old, ("Live item changed during authoring", r["entry"])
        for name in TABLES:
            cur.execute(f"SHOW COLUMNS FROM `{name}`")
            schema[name] = [r["Field"] for r in cur.fetchall()]
            cur.execute(f'SHOW KEYS FROM `{name}` WHERE Key_name="PRIMARY"')
            keys[name] = [r["Column_name"] for r in sorted(cur.fetchall(), key=lambda r: r["Seq_in_index"])]
            cur.execute(f"SHOW CREATE TABLE `{name}`")
            create = cur.fetchone()["Create Table"]
            create = create.replace(f"CREATE TABLE `{name}`", f"CREATE TEMPORARY TABLE `_woe6_{name}`", 1)
            create = re.sub(r"(?m)^\s*FULLTEXT KEY[^\n]*\n", "", create)
            create = re.sub(r",\n\)", r"\n)", create)
            cur.execute(create)
            cur.execute(f"INSERT INTO `_woe6_{name}` SELECT * FROM `{name}`")
        for attempt in range(2):
            for command in statements():
                assert command.split("`")[1] in TABLES
                for name in TABLES:
                    command = command.replace(f"`{name}`", f"`_woe6_{name}`")
                cur.execute(command)
            actual = {}
            for name in TABLES:
                where = predicate(name)
                cur.execute(f"SELECT * FROM `_woe6_{name}` WHERE {where}")
                actual[name] = sorted(cur.fetchall(), key=repr)
                if name in owned:
                    assert len(actual[name]) == len(owned[name])
                    for expected in owned[name]:
                        key = "entry" if name == "item_template" else "Item"
                        row = next(x for x in actual[name] if x[key] == expected[key])
                        for field, value in expected.items():
                            assert row[field] == value or (
                                isinstance(value, float) and abs(row[field] - value) < 1e-3
                            ), (name, expected[key], field, value, row[field])
                else:
                    expected = [
                        dict(
                            r,
                            **(
                                {"DamageModifier": MELEE[r["entry"]]}
                                if name == "creature_template"
                                else {"comment": "Well of Eternity - level 70, 10 players, IP stage 10"}
                            ),
                        )
                        for r in before[name]
                    ]
                    assert sorted(expected, key=repr) == actual[name]
                join = " AND ".join(f"a.`{k}`=b.`{k}`" for k in keys[name])
                equals = " AND ".join(f"(a.`{k}` <=> b.`{k}`)" for k in schema[name])
                outer = re.sub(r"`([^`]+)`", r"a.`\1`", where)
                cur.execute(
                    f"SELECT COUNT(*) AS n FROM `{name}` a LEFT JOIN `_woe6_{name}` b ON {join} "
                    f"WHERE NOT ({outer}) AND NOT ({equals})"
                )
                assert cur.fetchone()["n"] == 0, (name, "Unrelated row changed")
                cur.execute(f"SELECT COUNT(*) AS n FROM `{name}` WHERE NOT ({where})")
                n = cur.fetchone()["n"]
                cur.execute(f"SELECT COUNT(*) AS n FROM `_woe6_{name}` WHERE NOT ({where})")
                assert cur.fetchone()["n"] == n
                report[name] = dict(owned=len(actual[name]), unrelated_preserved=n)
            if previous is not None:
                assert previous == actual, "Not idempotent"
            previous = actual
    common.save(ROOT / "Before_SQL.json", before)
    common.save(ROOT / "Expected_SQL.json", actual)
    common.save(ROOT / "Verification/SQL.json", dict(passed=True, two_isolated_runs=True, tables=report))
    print("SQL isolation and idempotency passed", flush=True)


def function(source, signature):
    start = source.index(signature)
    end = source.index("{", start) + 1
    depth = 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end].replace(" override", "")


def access():
    source = CPP.read_text()
    ip = (MODULE / "src/IndividualProgression.cpp").read_text()
    helpers = source[
        source.index("    constexpr uint32 WellOfEternityMapId") : source.index("    bool HasTBCStartingZone")
    ]
    fixture = Path(__file__).with_name("access_test.cpp.in").read_text()
    fixture = fixture.replace("@HELPERS@", helpers).replace(
        "@PASSED@", function(ip, "bool IndividualProgression::hasPassedProgression(")
    )
    for hook in ("void OnPlayerLogin(", "void OnPlayerMapChanged("):
        assert "CheckWellOfEternityAccess(player);" in function(source, hook)
    teleport = function(source, "bool OnPlayerBeforeTeleport(")
    assert "mapid == WellOfEternityMapId && IsWellOfEternityLocked(player)" in teleport
    assert teleport.index("ExplainWellOfEternityRequirement(player);") < teleport.index("mapid == MAP_BLACKWING_LAIR")
    out = ROOT / "Verification/Access"
    out.mkdir(parents=True, exist_ok=True)
    (out / "access.cpp").write_text(fixture)
    (out / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.25)\nproject(WoeAccess LANGUAGES CXX)\n"
        "set(CMAKE_CXX_STANDARD 20)\nadd_executable(access access.cpp)\n"
    )
    for name, args in [
        ("configure", ["cmake", "-S", out, "-B", out / "build", "-G", "Visual Studio 18 2026"]),
        ("build", ["cmake", "--build", out / "build", "--config", "Debug", "--parallel", "1", "--", "/nr:false"]),
        ("run", [out / "build/Debug/access.exe"]),
    ]:
        result = subprocess.run(list(map(str, args)), capture_output=True)
        (out / (name + ".log")).write_bytes(result.stdout + result.stderr)
        assert result.returncode == 0, (name, result.stdout[-3000:], result.stderr[-1000:])
    common.save(ROOT / "Verification/Access.json", dict(passed=True, output=result.stdout.decode().strip()))
    print(result.stdout.decode().strip(), flush=True)


def assets():
    pack_art = common.module("woe_packaging", Path(__file__).with_name("pack_art.py"))
    proof = common.load(ROOT / "Art/Proof.json")
    bindings = common.load(ROOT / "Art/Bindings.json")
    assets = []
    required = set()
    for t in proof["textures"]:
        raw = Path(t["path"]).read_bytes()
        assert common.sha(raw) == t["sha256"]
        mips = pack_art.codec.levels(raw)
        assert [common.sha(im.getchannel("A").tobytes()) for im in mips] == t["alpha_sha256"]
        assert max(mips[0].size) <= (1024 if "\\Weapon\\" in t["member"] else 512)
        assets.append(dict(member=t["member"], path=t["path"], sha256=t["sha256"]))
    for model in proof["models"]:
        path = ROOT / "Payload/assets" / model["member"].replace("\\", "/")
        assert common.digest(path) == model["sha256"]
        assets.append(dict(member=model["member"], path=str(path), sha256=model["sha256"]))
        b = path.read_bytes()
        b = b[8 : 8 + struct.unpack_from("<I", b, 4)[0]] if b[:4] == b"MD21" else b
        n, o = struct.unpack_from("<II", b, 80)
        for index in range(n):
            kind, flags, length, start = struct.unpack_from("<4I", b, o + index * 16)
            if kind == 0 and length:
                required.add(b[start : start + length].rstrip(b"\0").decode().lower())
        for i in range(struct.unpack_from("<I", b, 68)[0]):
            member = model["member"][:-3] + f"{i:02d}.skin"
            skin = ROOT / "Payload/assets" / member.replace("\\", "/")
            assert skin.read_bytes()[:4] == b"SKIN"
            assets.append(dict(member=member, path=str(skin), sha256=common.digest(skin)))
        physics = pack_art.codec.companion_asset(model, ROOT / "Payload/assets")
        if physics:
            assets.append(physics)
    assert len({r["member"].lower() for r in assets}) == len(assets)
    # Native supporting textures are intentionally shared; prove every maintained client has identical bytes.
    plan = common.load(ROOT / "Art/Plan.json")
    native = plan["assets"]
    new = {r["member"].lower() for r in assets}
    dependencies = {key: native[key] for key in required - new}
    with contextlib.ExitStack() as stack:
        readers = {label: stack.enter_context(common.Effective(root)) for label, root in common.CLIENTS.items()}
        for label, reader in readers.items():
            for dep in dependencies.values():
                raw, _ = reader.read(dep["member"])
                assert raw is None or common.sha(raw) == dep["sha256"], (label, dep["member"])
        for r in common.load(ROOT / "Druid/Plan.json")["assets"]:
            before = Path(r["before_path"]).read_bytes()
            after = Path(r["path"]).read_bytes()
            assert common.sha(before) == r["before_sha256"] and common.sha(after) == r["sha256"]
            assert before[:296] == after[:296] and before[304:] == after[304:] and after[296:304] == bytes(8)
            assert common.sha(readers[r["label"]].read(r["member"])[0]) == r["before_sha256"]
    assets.extend(
        dict(member=d["member"], path=d["path"], sha256=d["sha256"], native_dependency=True)
        for d in dependencies.values()
    )
    common.save(ROOT / "Asset_Plan.json", assets)
    common.save(
        ROOT / "Verification/Assets.json",
        dict(
            passed=True,
            assets=len(assets),
            textures=len(proof["textures"]),
            model_clones=len(proof["models"]),
            druid_models=7,
            all_mip_alpha_exact=True,
            shared_dependencies_verified=True,
        ),
    )
    print("Native UV, texture, alpha, model and druid contracts passed", flush=True)


def lint():
    diagnostics = []
    dark = common.module("woe_lint_dark", Path(__file__).with_name("dark_portal.py"))
    for language, path in [("cpp", CPP), ("cpp", REPO / dark.CPP), ("sql", SQL), ("sql", dark.SQL)]:
        tool = REPO / f"apps/codestyle/codestyle-{language}.py"
        tree = ast.parse(tool.read_text())
        tree.body = [
            n
            for n in tree.body
            if isinstance(n, (ast.Import, ast.ImportFrom, ast.FunctionDef))
            or isinstance(n, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id.endswith("_regex") for t in n.targets)
        ]
        scope = {}
        exec(compile(tree, str(tool), "exec"), scope)
        checks = (
            (
                "multiple_blank_lines_check",
                "trailing_whitespace_check",
                "sql_check",
                "insert_delete_safety_check",
                "semicolon_check",
                "backtick_check",
                "non_innodb_engine_check",
            )
            if language == "sql"
            else (
                "multiple_blank_lines_check",
                "trailing_whitespace_check",
                "get_counter_check",
                "get_typeid_check",
                "npcflags_helpers_check",
                "itemflag_helpers_check",
                "itemtemplateflag_helpers_check",
                "qualifier_alignment_check",
                "misc_codestyle_check",
            )
        )
        for check in checks:
            scope.update(error_handler=False, results={})
            out = io.StringIO()
            with path.open() as stream, contextlib.redirect_stdout(out):
                scope[check](stream, str(path))
            if not scope["error_handler"]:
                continue
            message = out.getvalue()
            if language == "cpp":
                revision = (MODULE_BASE + ":src/IndividualProgressionPlayer.cpp" if path == CPP else
                            "14f136366d76abd8b5187b1a31f907cc84f2807a:" + dark.CPP.as_posix())
                before = subprocess.check_output(["git", "show", revision], cwd=MODULE if path == CPP else REPO).decode()
                scope.update(error_handler=False, results={})
                old = io.StringIO()
                with contextlib.redirect_stdout(old):
                    scope[check](io.StringIO(before), str(path))
                clean = lambda s: Counter(re.sub(r"(?i)(line[: ]+)[0-9]+", r"\1N", s).splitlines())
                assert not clean(message) - clean(old.getvalue()), message
            else:
                assert (
                    check == "insert_delete_safety_check" and message.count("❌") == 2 and "item_template" in message
                ), message
                if path == SQL:
                    assert "No DELETE keyword found before the INSERT" in message
                    # The checker only inspects the preceding physical line; this DELETE is multiline.
                    assert "DELETE FROM `item_template`" in statements()[0]
                else:
                    assert message.count("Entries from item_template should not be deleted!") == 2
                    deletes = [s for s in dark.commands() if s.startswith("DELETE FROM `item_template`")]
                    assert deletes == [f"DELETE FROM `item_template` WHERE `entry` = {i}" for i in (564200, 564201)]
            diagnostics.append(
                dict(
                    check=check,
                    message=message,
                    reason="Existing C++ baseline or reviewed idempotent replacement of precisely owned raid items.",
                )
            )
    for folder in (REPO, MODULE):
        subprocess.run(["git", "diff", "--check"], cwd=folder, check=True)
    common.save(ROOT / "Verification/Lint.json", dict(passed=True, reviewed_diagnostics=diagnostics))


if __name__ == "__main__":
    import sys

    {"sql": database, "access": access, "assets": assets, "lint": lint}[sys.argv[1]]()
