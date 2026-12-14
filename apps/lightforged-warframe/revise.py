"""Deploy the scoped Warframe refinement against known prior rows and owned archive members."""
import argparse
from contextlib import ExitStack
from hashlib import sha1, sha256
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys

import deploy as initial
from deploy import APP, BIN, CLIENTS, CONFIG, EDITOR, Effective, MIGRATION, REPO, ROOT, SCOPES, SERVERS
from deploy import Archive, connect, delivery, digest, load, publish, save, statements
from native_io import DBC
from death_knight_data import patch as patch_death_knight
sys.path.insert(0, str(REPO / "apps/shaman-elemental"))
from talent_position import EARTHQUAKES, LEVELS, patch as patch_shaman, verify_moonfire

REVISION = ROOT / "GameplayRevision"
PRIOR = ROOT / "BeforeGameplayRevision"
DK_MIGRATION = Path("data/sql/updates/pending_db_world/rev_20261012010000_dk_runic_surge_cleave_zz_custom.sql")
SHAMAN_MIGRATION = Path("data/sql/updates/pending_db_world/rev_20261012020000_earthquake_capstone_ranks_zz_custom.sql")
EXTRA_SOURCES = [Path(name) for name in (
    "src/server/game/Handlers/CombatHandler.cpp", "src/server/game/Entities/Player/Player.cpp",
    "src/server/game/AI/NpcBots/bot_death_knight_ai.cpp", "src/server/game/Spells/DeathKnightCustom.h",
    "src/server/scripts/Custom/dk_control.cpp", "apps/shaman-elemental/talent_position.py",
    "apps/shaman-elemental/prepare.py", "apps/shaman-elemental/verify.py",
    "apps/shaman-elemental/README.md")] + [DK_MIGRATION, SHAMAN_MIGRATION]


def dk_statements():
    return [sql.strip() for sql in (REPO / DK_MIGRATION).read_text().split(";") if sql.strip()]


def dk_sql_check():
    with connect() as connection, connection.cursor() as cursor:
        cursor.execute("CREATE TEMPORARY TABLE `_warframe_dk_bindings` LIKE `spell_script_names`")
        cursor.execute("INSERT INTO `_warframe_dk_bindings` SELECT * FROM `spell_script_names`")
        cursor.execute("SELECT * FROM `_warframe_dk_bindings` WHERE ScriptName NOT IN "
                       "('spell_dk_scourge_strike_cleave','spell_dk_scourge_cleave_damage',"
                       "'spell_dk_runic_surge_trigger','spell_dk_runic_surge','spell_dk_runic_surge_presence') "
                       "ORDER BY spell_id,ScriptName")
        before = cursor.fetchall()
        for _ in range(2):
            for sql in dk_statements():
                cursor.execute(sql.replace('`spell_script_names`', '`_warframe_dk_bindings`'))
        cursor.execute("SELECT * FROM `_warframe_dk_bindings` WHERE ScriptName NOT IN "
                       "('spell_dk_scourge_strike_cleave','spell_dk_scourge_cleave_damage',"
                       "'spell_dk_runic_surge_trigger','spell_dk_runic_surge','spell_dk_runic_surge_presence') "
                       "ORDER BY spell_id,ScriptName")
        assert before == cursor.fetchall()
        cursor.execute("SELECT COUNT(*) AS n FROM `_warframe_dk_bindings`")
        assert cursor.fetchone()["n"] == len(before) + 8
        connection.rollback()
    save(REVISION / "Reports/DK_SQL_Check.json", dict(passed=True, idempotent=True,
        unrelated_bindings_preserved=True, sql_sha256=digest(REPO / DK_MIGRATION)))


def merge_with_dk(name, raw, old_rows, new_rows, duration_raw):
    output, proof = merge(name, raw, old_rows, new_rows)
    if name == "Spell":
        output, proof["death_knight"] = patch_death_knight(output, duration_raw)
        output, proof["shaman"] = patch_shaman(name, output)
    return output, proof


def shaman_statements():
    text = re.sub(r"(?m)^\s*--.*$", "", (REPO / SHAMAN_MIGRATION).read_text())
    return [sql.strip() for sql in text.split(";") if sql.strip()]


def shaman_sql_check():
    with connect() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT * FROM spell_dbc WHERE ID BETWEEN 883258 AND 883262 ORDER BY ID")
        before = dict(spell_dbc=cursor.fetchall())
        assert len(before["spell_dbc"]) == 5, "Only update pre-existing runtime spell overrides"
        cursor.execute("SELECT * FROM trainer_spell WHERE SpellId BETWEEN 883258 AND 883262")
        before["trainer_spell"] = cursor.fetchall()
        cursor.execute("SELECT * FROM talent_dbc WHERE ID=2053")
        assert not cursor.fetchall(), "Review pre-existing talent override before deployment"
        cursor.execute("SELECT * FROM spell_ranks WHERE first_spell_id=883258 ORDER BY `rank`")
        assert [(row["spell_id"], row["rank"]) for row in cursor.fetchall()] == list(zip(EARTHQUAKES, range(1, 6)))
        for table, scope in (("spell_dbc", "ID BETWEEN 883258 AND 883262"),
                             ("trainer_spell", "TrainerId=14 AND SpellId BETWEEN 883259 AND 883262")):
            cursor.execute(f"CREATE TEMPORARY TABLE `_capstone_{table}` LIKE `{table}`")
            cursor.execute(f"INSERT INTO `_capstone_{table}` SELECT * FROM `{table}` WHERE {scope}")
            cursor.execute(f"INSERT INTO `_capstone_{table}` SELECT * FROM `{table}` WHERE NOT ({scope}) LIMIT 20")
            cursor.execute(f"SELECT * FROM `_capstone_{table}` WHERE NOT ({scope})")
            before["unrelated_" + table] = cursor.fetchall()
        for _ in range(2):
            for sql in shaman_statements():
                for table in ("spell_dbc", "trainer_spell"):
                    sql = sql.replace(f"`{table}`", f"`_capstone_{table}`")
                cursor.execute(sql)
        for table, scope in (("spell_dbc", "ID BETWEEN 883258 AND 883262"),
                             ("trainer_spell", "TrainerId=14 AND SpellId BETWEEN 883259 AND 883262")):
            cursor.execute(f"SELECT * FROM `_capstone_{table}` WHERE NOT ({scope})")
            assert cursor.fetchall() == before["unrelated_" + table]
        cursor.execute("SELECT ID,BaseLevel,SpellLevel,MaxLevel FROM `_capstone_spell_dbc` "
                       "WHERE ID BETWEEN 883258 AND 883262 ORDER BY ID")
        assert [(r["ID"], r["BaseLevel"], r["SpellLevel"], r["MaxLevel"]) for r in cursor.fetchall()] == \
               [(identifier, level, level, level) for identifier, level in zip(EARTHQUAKES, LEVELS)]
        cursor.execute("SELECT SpellId,ReqAbility1,ReqLevel FROM `_capstone_trainer_spell` "
                       "WHERE TrainerId=14 AND SpellId BETWEEN 883259 AND 883262 ORDER BY SpellId")
        assert [(r["SpellId"], r["ReqAbility1"], r["ReqLevel"]) for r in cursor.fetchall()] == \
               [(identifier, identifier - 1, level) for identifier, level in zip(EARTHQUAKES[1:], LEVELS[1:])]
        connection.rollback()
    save(REVISION / "Rollback/Shaman_SQL_Before.json", before)
    save(REVISION / "Reports/Shaman_SQL_Check.json", dict(passed=True, idempotent=True,
        unrelated_rows_preserved=True, new_dbc_overrides=0, sql_sha256=digest(REPO / SHAMAN_MIGRATION)))


def shaman_dependencies():
    base = SERVERS["dinklepack"] / "Data/dbc"
    tables = {name: DBC(name, (base / (name + ".dbc")).read_bytes())
              for name in ("SpellIcon", "SpellVisual", "SpellVisualKit", "SpellVisualEffectName", "SoundEntries")}
    rows = {"SpellIcon": [tables["SpellIcon"].rows[25365]],
            "SpellVisual": [tables["SpellVisual"].rows[983258]]}
    kits = {value for key, value in rows["SpellVisual"][0].items() if "Kit" in key and value > 0}
    rows["SpellVisualKit"] = [tables["SpellVisualKit"].rows[identifier] for identifier in sorted(kits)]
    effects = {value for row in rows["SpellVisualKit"] for key, value in row.items()
               if "Effect" in key and value > 0}
    sounds = {row["SoundID"] for row in rows["SpellVisualKit"] if row["SoundID"] > 0}
    rows["SpellVisualEffectName"] = [tables["SpellVisualEffectName"].rows[identifier] for identifier in sorted(effects)]
    rows["SoundEntries"] = [tables["SoundEntries"].rows[identifier] for identifier in sorted(sounds)]
    return rows


def extend_class_data():
    """Add the requested capstone repair to an existing, unpublished gameplay plan."""
    plan = load(REVISION / "Plan.json")
    assert not plan["installed"] and not plan.get("class_data_extended")
    old, new = load(PRIOR / "additions.json"), load(APP / "additions.json")
    reference = DBC("Spell", (SERVERS["dinklepack"] / "Data/dbc/Spell.dbc").read_bytes())
    dependencies = shaman_dependencies()
    spell_rows = [r for a in plan["archives"] for r in a["entries"]
                  if r["member"] == "DBFilesClient\\Spell.dbc"]
    spell_rows += [r for r in plan["files"] if Path(r["target"]).stem in new]
    for row in spell_rows:
        staged = Path(row.get("path", row.get("staged")))
        if digest(staged) != row["after"]:
            name = staged.stem
            original = Path(row["backup"]).read_bytes()
            output, _ = merge(name, original, old[name], new[name])
            if name == "Spell":
                output, _ = patch_death_knight(output,
                    (SERVERS["dinklepack"] / "Data/dbc/SpellDuration.dbc").read_bytes())
            assert sha256(output).hexdigest() == row["after"], "Unexpected staged changes"
            staged.write_bytes(output)
    moonfire = []
    for archive in plan["archives"]:
        if Path(archive["target"]).name.casefold() != "patch-i.mpq":
            continue
        label = archive["key"]
        spell = next(row for row in archive["entries"] if row["member"] == "DBFilesClient\\Spell.dbc")
        staged = Path(spell["path"])
        assert digest(staged) == spell["after"]
        output, proof = patch_shaman("Spell", staged.read_bytes(), reference)
        moonfire.append(dict(target=label, **verify_moonfire(output)))
        staged.write_bytes(output)
        spell["after"], spell["proof"]["shaman"] = digest(staged), proof
        with Effective(CLIENTS[label]) as effective:
            raw, origin = effective.read("DBFilesClient\\Talent.dbc")
        output, proof = patch_shaman("Talent", raw)
        staged = ROOT / "Staged/Archives" / label / "Talent.dbc"
        staged.write_bytes(output)
        backup = REVISION / "Rollback/ArchiveMembers" / label / "Talent.dbc"
        backup.write_bytes(raw)
        with Archive(Path(archive["target"])) as current:
            before = sha256(current.read("DBFilesClient\\Talent.dbc")).hexdigest() \
                     if current.has("DBFilesClient\\Talent.dbc") else None
        archive["entries"].append(dict(member="DBFilesClient\\Talent.dbc", path=str(staged),
            backup=str(backup), before=before, after=digest(staged), proof=proof,
            previous_effective_archive=str(origin)))
    for row in plan["files"]:
        name = Path(row["target"]).stem
        if Path(row["target"]).is_relative_to(EDITOR) and name in dependencies:
            staged = Path(row["staged"])
            table = DBC(name, staged.read_bytes())
            added = []
            for definition in dependencies[name]:
                if definition["ID"] not in table.rows:
                    table.put(definition)
                    added.append(definition["ID"])
            if added:
                table.verify_preserved()
                staged.write_bytes(table.encode())
                row["after"] = digest(staged)
                row["proof"]["shaman_missing_references"] = added
        if Path(row["target"]).name != "Spell.dbc":
            continue
        staged = Path(row["staged"])
        assert digest(staged) == row["after"]
        output, proof = patch_shaman("Spell", staged.read_bytes(), reference)
        moonfire.append(dict(target=row["target"], **verify_moonfire(output)))
        staged.write_bytes(output)
        row["after"], row["proof"]["shaman"] = digest(staged), proof
    targets = [(label + "/Data/dbc/Talent.dbc", server / "Data/dbc/Talent.dbc")
               for label, server in SERVERS.items()]
    for directory in (EDITOR / "WoW Spell Editor/DBC_335_wotlk", EDITOR / "Export", EDITOR / "WoW Spell Editor/Export"):
        target = directory / "Talent.dbc"
        if target.is_file():
            targets.append(("editor/" + str(target.relative_to(EDITOR)), target))
    for label, target in targets:
        raw = target.read_bytes()
        output, proof = patch_shaman("Talent", raw)
        staged, backup = REVISION / "Staged" / label, REVISION / "Rollback/Files" / label
        staged.parent.mkdir(parents=True, exist_ok=True)
        backup.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(output)
        backup.write_bytes(raw)
        plan["files"].append(dict(target=str(target), staged=str(staged), backup=str(backup),
            before=digest(target), after=digest(staged), proof=proof))
    shaman_sql_check()
    dk_sql_check()
    save(REVISION / "Reports/Moonfire_Forms.json", dict(passed=True, copies=moonfire,
        gameplay_edits_required=False, older_editor_exports_aligned=True))
    plan["class_data_extended"] = True
    save(REVISION / "Plan.json", plan)
    print(json.dumps(dict(class_data_extended=True, talent_copies=3 + len(targets),
                         moonfire_copies_verified=len(moonfire))))


def same(table, first, second):
    return all(struct.pack("<f", first[key]) == struct.pack("<f", second[key]) if kind == "float"
               else first[key] == second[key] for key, kind, _ in table.fields)


def merge(name, raw, old_rows, new_rows):
    table = DBC(name, raw)
    previous = {row["ID"]: row for row in old_rows}
    changed = []
    for row in new_rows:
        identifier = row["ID"]
        prior, current = previous.get(identifier), table.rows.get(identifier)
        if prior and same(table, prior, row):
            assert current and same(table, current, row), (name, identifier, "Unrelated definition changed")
            continue
        if current:
            assert same(table, current, row) or (prior and same(table, current, prior)), (name, identifier)
        if not current or not same(table, current, row):
            table.put(row)
            changed.append(identifier)
    output = table.encode() if changed else raw
    check = DBC(name, output)
    for identifier, record in table.original_records.items():
        if identifier not in changed:
            assert check.records[identifier] == record, (name, identifier, "Unrelated row changed")
    assert check.strings[:len(table.original) - 20 - len(table.original_records) * table.size] == \
        DBC(name, raw).strings
    return output, dict(changed=changed, unrelated_records_exact=True, original_string_block_exact=True)


def prepare():
    assert not (REVISION / "Plan.json").exists()
    assert load(ROOT / "Reports/Asset_Validation.json")["passed"]
    assert load(ROOT / "Reports/Data_Validation.json")["passed"]
    old, new = load(PRIOR / "additions.json"), load(APP / "additions.json")
    old_assets = load(PRIOR / "Assets.json")
    owned = {model["member"]: model["sha256"] for model in old_assets["models"]}
    for model in old_assets["models"]:
        owned.update({model["member"][:-3] + f"{i:02d}.skin": skin["sha256"]
                      for i, skin in enumerate(model["skins"])})
    plan = dict(archives=[], files=[], protected=[], installed=False)

    def file(label, target, raw):
        staged = REVISION / "Staged" / label
        backup = REVISION / "Rollback/Files" / label
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(raw)
        if target.exists():
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup)
        plan["files"].append(dict(target=str(target), staged=str(staged), backup=str(backup),
            before=digest(target) if target.exists() else None, after=digest(staged)))

    for label, client in CLIENTS.items():
        with Effective(client) as effective:
            for archive_name in ("patch-ZB.mpq", "Patch-I.mpq"):
                target = client / "Data" / archive_name
                entries = []
                with Archive(target) as archive:
                    if archive_name == "patch-ZB.mpq":
                        for source in sorted((APP / "assets").rglob("*")):
                            if not source.is_file():
                                continue
                            member = str(source.relative_to(APP / "assets")).replace("/", "\\")
                            before = sha256(archive.read(member)).hexdigest() if archive.has(member) else None
                            if before == digest(source):
                                continue
                            assert before is None or before == owned.get(member), (label, member, before)
                            backup = REVISION / "Rollback/ArchiveMembers" / label / member.replace("\\", "/")
                            if before is not None:
                                backup.parent.mkdir(parents=True, exist_ok=True)
                                backup.write_bytes(archive.read(member))
                            entries.append(dict(member=member, path=str(source), backup=str(backup),
                                                before=before, after=digest(source)))
                    else:
                        for name, rows in new.items():
                            member = "DBFilesClient\\" + name + ".dbc"
                            raw, origin = effective.read(member)
                            duration_raw = effective.read("DBFilesClient\\SpellDuration.dbc")[0]
                            output, proof = merge_with_dk(name, raw, old[name], rows, duration_raw)
                            staged = ROOT / "Staged/Archives" / label / (name + ".dbc")
                            staged.parent.mkdir(parents=True, exist_ok=True)
                            staged.write_bytes(output)
                            if output == raw:
                                continue
                            backup = REVISION / "Rollback/ArchiveMembers" / label / (name + ".dbc")
                            backup.parent.mkdir(parents=True, exist_ok=True)
                            backup.write_bytes(raw)
                            entries.append(dict(member=member, path=str(staged), backup=str(backup), proof=proof,
                                before=sha256(archive.read(member)).hexdigest() if archive.has(member) else None,
                                after=sha256(output).hexdigest(), previous_effective_archive=str(origin)))
                if entries:
                    plan["archives"].append(dict(key=label, target=str(target), entries=entries,
                        stamp=[target.stat().st_size, target.stat().st_mtime_ns]))
        for relative in ("Wow.exe", "WarcraftXL.dll", "Utils/WarcraftXL/WarcraftXL.dll"):
            path = client / relative
            if path.is_file():
                plan["protected"].append(dict(path=str(path), sha256=digest(path)))
    for label, server in SERVERS.items():
        for name, rows in new.items():
            target = server / "Data/dbc" / (name + ".dbc")
            output, proof = merge_with_dk(name, target.read_bytes(), old[name], rows,
                (server / "Data/dbc/SpellDuration.dbc").read_bytes())
            if output != target.read_bytes():
                file(label + "/Data/dbc/" + target.name, target, output)
                plan["files"][-1]["proof"] = proof
        target = server / "configs/worldserver.conf"
        raw = target.read_bytes()
        for key, value in (("FreeFlight", b"0"), ("Health", b"20000")):
            pattern = rb"(?m)^(\s*LightforgedWarframe\." + key.encode() + rb"\s*=\s*)\d+"
            raw, count = re.subn(pattern, lambda match: match[1] + value, raw)
            assert count == 1, (target, key, count)
        raw = raw.replace(b"# Spell damage remains in Spell.dbc, using the original Legion combat values.",
                          b"# Level-70 spell damage is defined in Spell.dbc.")
        if not re.search(rb"(?m)^\s*LightforgedWarframe\.HealthPerStamina\s*=", raw):
            raw += b"\n# Bonus health per point of pilot Stamina at summon.\nLightforgedWarframe.HealthPerStamina = 10\n"
        file(label + "/configs/worldserver.conf", target, raw)
    for directory in (EDITOR / "WoW Spell Editor/DBC_335_wotlk", EDITOR / "Export", EDITOR / "WoW Spell Editor/Export"):
        for name, rows in new.items():
            target = directory / (name + ".dbc")
            if target.is_file():
                duration_path = directory / "SpellDuration.dbc"
                output, proof = merge_with_dk(name, target.read_bytes(), old[name], rows,
                    (duration_path if duration_path.exists() else
                     SERVERS["dinklepack"] / "Data/dbc/SpellDuration.dbc").read_bytes())
                if output != target.read_bytes():
                    file("editor/" + str(target.relative_to(EDITOR)), target, output)
                    plan["files"][-1]["proof"] = proof
    initial.sql_check()
    dk_sql_check()
    save(REVISION / "Plan.json", plan)
    extend_class_data()
    print(json.dumps(dict(prepared=True, archives=len(plan["archives"]), files=len(plan["files"]))))


def install():
    delivery.idle()
    (REVISION / "Reports").mkdir(parents=True, exist_ok=True)
    plan = load(REVISION / "Plan.json")
    assert not plan["installed"]
    build = load(ROOT / "Reports/Build.json")
    assert build["passed"] and build["binary_sha256"] == digest(BIN / "worldserver.exe")
    assert build["script_sha256"] == digest(REPO / initial.SCRIPT)
    assert all(digest(REPO / name) == value for name, value in build["source_hashes"].items())
    assert load(ROOT / "Reports/SQL_Check.json")["sql_sha256"] == digest(REPO / MIGRATION)
    assert load(REVISION / "Reports/DK_SQL_Check.json")["sql_sha256"] == digest(REPO / DK_MIGRATION)
    assert load(REVISION / "Reports/Shaman_SQL_Check.json")["sql_sha256"] == digest(REPO / SHAMAN_MIGRATION)
    assert plan["class_data_extended"]
    for row in plan["files"]:
        path = Path(row["target"])
        assert (digest(path) if path.exists() else None) == row["before"], str(path)
    published = []
    with ExitStack() as stack:
        for name in ("client-archive-write", "client-archive-write.lock", "server-publish", "server-publish.lock",
                     "server-dbc-write", "server-dbc-write.lock"):
            stack.enter_context(delivery.lease(name))
        delivery.idle()
        for row in plan["archives"]:
            if row.get("installed"):
                continue
            delivery.archive(REVISION, row)
            save(REVISION / "Plan.json", plan)
        delivery.idle()
        for row in plan["files"]:
            publish(Path(row["target"]), Path(row["staged"]).read_bytes(),
                    Path("gameplay") / Path(row["staged"]).relative_to(REVISION / "Staged"), published)
        sources = [p for p in APP.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
        sources += [REPO / p for p in (initial.SCRIPT, initial.LOADER, MIGRATION, CONFIG)]
        sources += [REPO / path for path in EXTRA_SOURCES]
        for label, server in SERVERS.items():
            for source in sources:
                relative = source.relative_to(REPO)
                publish(server / "Source/AzerothCore" / relative, source.read_bytes(),
                        Path("gameplay") / label / "Source/AzerothCore" / relative, published)
            for relative, source in ((Path("Data/data/sql/updates/db_world") / MIGRATION.name, REPO / MIGRATION),
                                     (Path("configs") / CONFIG.name, REPO / CONFIG)):
                publish(server / relative, source.read_bytes(), Path("gameplay") / label / relative, published)
            for name in ("worldserver.exe", "worldserver.pdb"):
                publish(server / name, (BIN / name).read_bytes(), Path("gameplay") / label / name, published)
            publish(server / "Data/data/sql/updates/db_world" / DK_MIGRATION.name,
                (REPO / DK_MIGRATION).read_bytes(), Path("gameplay") / label / DK_MIGRATION.name, published)
            publish(server / "Data/data/sql/updates/db_world" / SHAMAN_MIGRATION.name,
                (REPO / SHAMAN_MIGRATION).read_bytes(), Path("gameplay") / label / SHAMAN_MIGRATION.name, published)
        with connect() as connection, connection.cursor() as cursor:
            before = {}
            for table, scope in SCOPES.items():
                cursor.execute(f"SELECT * FROM `{table}` WHERE {scope}")
                before[table] = cursor.fetchall()
            save(REVISION / "Rollback/Database.json", before)
            cursor.execute("SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online<>0")
            assert cursor.fetchone()["n"] == 0
            cursor.execute("SELECT * FROM spell_script_names WHERE ScriptName IN "
                "('spell_dk_scourge_strike_cleave','spell_dk_scourge_cleave_damage',"
                "'spell_dk_runic_surge_trigger','spell_dk_runic_surge','spell_dk_runic_surge_presence')")
            save(REVISION / "Rollback/DK_Bindings.json", cursor.fetchall())
            for sql in statements():
                cursor.execute(sql)
            sql_hash = sha1((REPO / MIGRATION).read_bytes()).hexdigest().upper()
            cursor.execute("UPDATE updates SET hash=%s WHERE name=%s", (sql_hash, MIGRATION.name))
            for sql in dk_statements():
                cursor.execute(sql)
            cursor.execute("DELETE FROM updates WHERE name=%s", (DK_MIGRATION.name,))
            cursor.execute("INSERT INTO updates (name,hash,state,speed) VALUES (%s,%s,'RELEASED',0)",
                (DK_MIGRATION.name, sha1((REPO / DK_MIGRATION).read_bytes()).hexdigest().upper()))
            for sql in shaman_statements():
                cursor.execute(sql)
            cursor.execute("DELETE FROM updates WHERE name=%s", (SHAMAN_MIGRATION.name,))
            cursor.execute("INSERT INTO updates (name,hash,state,speed) VALUES (%s,%s,'RELEASED',0)",
                (SHAMAN_MIGRATION.name, sha1((REPO / SHAMAN_MIGRATION).read_bytes()).hexdigest().upper()))
            connection.commit()
        for row in plan["protected"]:
            assert digest(row["path"]) == row["sha256"], row["path"]
    plan.update(installed=True, published_files=published, binary_sha256=build["binary_sha256"],
                source_commit_pending=True, rendered=False, listening=False)
    save(REVISION / "Plan.json", plan)
    installed = load(ROOT / "Reports/Installed.json")
    installed.update(refinement=str(REVISION / "Plan.json"), binary_sha256=build["binary_sha256"],
                     source_commit_pending=True)
    save(ROOT / "Reports/Installed.json", installed)
    print(json.dumps(dict(installed=True, clients=3, servers=3, spell_overrides_added=0)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("prepare", "extend", "install"))
    {"prepare": prepare, "extend": extend_class_data, "install": install}[parser.parse_args().action]()
