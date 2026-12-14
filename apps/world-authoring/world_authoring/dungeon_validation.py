"""Read-only WotLK registration audits and isolated, append-only DBC staging.

This module never deploys a patch, connects to an active server automatically,
or treats extraction/rendering as native actor reachability proof.
"""

from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile

from .library import atomic_json, stable_id
from .source_metrics import ClientAssetReader, _chunks


DUNGEON_ROOT = Path("G:/WoW Stuff/Tools-master/World Authoring/dungeon-lab")
_SOURCE_REPOSITORY = next((parent for parent in Path(__file__).resolve().parents
                           if (parent / ".git").exists() and (parent / "src/server").is_dir()), None)
PROTECTED_ROOTS = (Path("G:/WoW Stuff/ChromieCraft_3.3.5a"), Path("F:/Desktop/Dinklepack")) + (
    (_SOURCE_REPOSITORY,) if _SOURCE_REPOSITORY else ())
SCHEMAS = {
    "Map": (66, (1, *range(5, 21), *range(23, 39), *range(40, 56))),
    "MapDifficulty": (23, (*range(3, 19), 22)),
}
MAX_DBC_BYTES = 16 * 1024 * 1024


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _integer(value, name, maximum=65535):
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError(f"{name} must be an integer in 0..{maximum}")
    return value


def _directory(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{1,63}", value):
        raise ValueError("map directory must be a unique ASCII identifier of 2..64 characters")
    return value


def _isolated(path):
    root, target = DUNGEON_ROOT.resolve(), Path(path).resolve()
    if root not in target.parents:
        raise ValueError("registration outputs must stay beneath the isolated dungeon-lab directory")
    if any(protected.resolve() == target or protected.resolve() in target.parents
           for protected in PROTECTED_ROOTS):
        raise ValueError("registration path resolved into a protected client, server or source root")
    return target


def _wdbc(data, schema):
    if schema not in SCHEMAS or not isinstance(data, bytes) or not 20 <= len(data) <= MAX_DBC_BYTES:
        raise ValueError("unsupported DBC schema or byte size")
    magic, count, fields, stride, string_size = struct.unpack_from("<4s4I", data)
    expected, strings = SCHEMAS[schema]
    if magic != b"WDBC" or fields != expected or stride != expected * 4 or count > 100000:
        raise ValueError(f"{schema}.dbc must use the exact WotLK WDBC {expected}-field layout")
    start = 20 + count * stride
    if start + string_size != len(data) or not string_size or data[start] != 0 or data[-1] != 0:
        raise ValueError("DBC record/string sizes disagree or string block is not null terminated")
    block = data[start:]
    rows = [list(struct.unpack_from(f"<{fields}I", data, 20 + index * stride)) for index in range(count)]
    ids = [row[0] for row in rows]
    if len(set(ids)) != count:
        raise ValueError("DBC contains duplicate record IDs")
    for row in rows:
        for field in strings:
            offset = row[field]
            if offset >= string_size or b"\0" not in block[offset:]:
                raise ValueError("DBC string offset is outside a complete string")
            block[offset:block.index(0, offset)].decode("utf-8", "strict")
    if schema == "Map":
        for row in rows:
            for field in (58, 60, 61):
                if not math.isfinite(struct.unpack("<f", struct.pack("<I", row[field]))[0]):
                    raise ValueError("Map.dbc contains a non-finite float")
    else:
        pairs = [(row[1], row[2]) for row in rows]
        if len(set(pairs)) != len(pairs):
            raise ValueError("MapDifficulty.dbc contains duplicate map/difficulty pairs")
    return rows, block, stride


def _string(block, offset):
    return block[offset:block.index(0, offset)].decode("utf-8")


def inspect_map_dbc(data, source=None):
    rows, block, _ = _wdbc(data, "Map")
    return {
        "id": "map-dbc:" + _sha(data)[:32], "schema": "WotLK WDBC / 66 fields / 264 bytes",
        "sha256": _sha(data), "source": source or {}, "record_count": len(rows),
        "entries": [{"id": row[0], "directory": _string(block, row[1]), "instance_type": row[2],
                     "name_enUS": _string(block, row[5]), "linked_area_id": row[22],
                     "max_players": row[65]} for row in rows],
    }


def inspect_mapdifficulty_dbc(data, source=None):
    rows, _, _ = _wdbc(data, "MapDifficulty")
    return {
        "id": "mapdifficulty-dbc:" + _sha(data)[:32], "sha256": _sha(data), "source": source or {},
        "schema": "WotLK WDBC / 23 fields / 92 bytes", "record_count": len(rows),
        "entries": [{"id": row[0], "map_id": row[1], "difficulty": row[2], "reset_time": row[20],
                     "max_players": row[21]} for row in rows],
    }


def _inspect_legacy_map(data, source):
    """Older archive rows participate in ID/directory conflicts, never staging."""
    if not 20 <= len(data) <= MAX_DBC_BYTES:
        raise ValueError("legacy Map.dbc exceeds bounded audit size")
    magic, count, fields, stride, size = struct.unpack_from("<4s4I", data)
    # These locally observed base/patch layouts retain ID and directory at0/1.
    if magic != b"WDBC" or fields not in (65, 126) or stride != fields * 4 or count > 100000:
        raise ValueError("unrecognized older Map.dbc layout")
    start = 20 + count * stride
    if start + size != len(data) or not size or data[start] != 0 or data[-1] != 0:
        raise ValueError("legacy Map.dbc length/string block invalid")
    block, entries = data[start:], []
    for index in range(count):
        row = struct.unpack_from(f"<{fields}I", data, 20 + index * stride)
        if row[1] >= size or b"\0" not in block[row[1]:]:
            raise ValueError("legacy Map.dbc directory offset invalid")
        entries.append({"id": row[0], "directory": _string(block, row[1])})
    if len({row["id"] for row in entries}) != count:
        raise ValueError("legacy Map.dbc duplicate IDs")
    return {"id": "map-dbc:" + _sha(data)[:32], "sha256": _sha(data), "source": source,
            "record_count": count, "entries": entries,
            "schema": f"older Map archive / {fields} fields / ID-directory conflict audit only",
            "usable_for_staging": False}


def audit_client_archives(reader):
    """Audit every supplied archive independently, then expose the explicit first match.

    Absence from the union is independent of uncertain client loader ordering.
    The caller must supply all active Data and locale archives; this cannot prove
    that an omitted archive or loose override does not contain another record.
    """
    result = {"schema_version": 1, "status": "measured", "archives": [], "sources": {},
              "precedence": [str(path) for path in reader.archive_paths],
              "precedence_verified_by_client_runtime": False, "unknowns": [
                  "Loose file overrides and the actual running client's loader precedence are unverified."]}
    for path in reader.archive_paths:
        single = ClientAssetReader(reader.client_data_dir, archive_paths=[path], stormlib_path=reader.dll_path)
        archive = {"path": str(path), "size_bytes": path.stat().st_size, "mtime_ns": path.stat().st_mtime_ns,
                   "members": {}}
        for name, parser in (("Map", inspect_map_dbc), ("MapDifficulty", inspect_mapdifficulty_dbc)):
            try:
                data, source = single.read(f"DBFilesClient/{name}.dbc", max_bytes=MAX_DBC_BYTES)
                try:
                    parsed = parser(data, source)
                except ValueError:
                    if name != "Map":
                        raise
                    parsed = _inspect_legacy_map(data, source)
                archive["members"][name] = {"status": "measured", "id": parsed["id"],
                                            "sha256": parsed["sha256"], "record_count": parsed["record_count"]}
                result["sources"].setdefault(name, []).append(parsed)
            except FileNotFoundError:
                archive["members"][name] = {"status": "absent"}
            except (OSError, ValueError, UnicodeError):
                archive["members"][name] = {"status": "unknown", "reason": "member read or schema validation failed"}
                result["status"] = "incomplete"
        result["archives"].append(archive)
    result["id"] = stable_id("client-registration-audit", result)
    return result


def audit_database_registration(connect, *, minimum_id=900, maximum_id=999, map_directory=None, source=None):
    """Bounded fresh DB-API read-only transaction; no credentials enter the receipt."""
    _integer(minimum_id, "minimum_id")
    _integer(maximum_id, "maximum_id")
    if maximum_id < minimum_id or maximum_id - minimum_id > 1000:
        raise ValueError("map ID audit range must contain at most 1001 IDs")
    if map_directory is not None:
        _directory(map_directory)
    result = {"status": "unknown", "source": source or {},
              "measured_at_utc": datetime.now(timezone.utc).isoformat(), "tables": {},
              "range": [minimum_id, maximum_id]}
    connection, error = connect()
    if connection is None:
        result["reason"] = error or "database unavailable"
        result["id"] = stable_id("database-registration-audit", result)
        return result
    try:
        with connection.cursor() as cursor:
            cursor.execute("SET SESSION TRANSACTION READ ONLY")
            cursor.execute("START TRANSACTION READ ONLY")
            queries = {
                "map_dbc": "SELECT ID,Directory,InstanceType FROM map_dbc WHERE ID BETWEEN %s AND %s",
                "mapdifficulty_dbc": "SELECT ID,MapID,Difficulty FROM mapdifficulty_dbc "
                                     "WHERE MapID BETWEEN %s AND %s",
                "instance_template": "SELECT map,parent,script,allowMount FROM instance_template "
                                     "WHERE map BETWEEN %s AND %s",
            }
            for table, query in queries.items():
                params = (minimum_id, maximum_id)
                if table == "map_dbc" and map_directory:
                    query += " OR Directory = %s"
                    params += (map_directory,)
                cursor.execute(query, params)
                result["tables"][table] = list(cursor.fetchall())
            cursor.execute("SELECT MAX(ID) AS maximum_id FROM mapdifficulty_dbc")
            result["maximum_difficulty_record_id"] = cursor.fetchone()["maximum_id"] or 0
        result["status"] = "measured"
    except Exception:
        # Driver exceptions can contain sensitive connection information.
        result["reason"] = "one or more registration tables could not be read"
    finally:
        connection.rollback()
        connection.close()
    result["id"] = stable_id("database-registration-audit", result)
    return result


def audit_database_mysql(config_path, mysql_path, *, output_dir, map_directory, minimum_id=900, maximum_id=999):
    """Use an installed MySQL CLI when the optional Python connector is absent.

    Credentials live only in a temporary defaults file, removed in finally.
    Raw connector stderr is never copied into the audit or exception message.
    """
    _directory(map_directory)
    _integer(minimum_id, "minimum_id")
    _integer(maximum_id, "maximum_id")
    if not minimum_id <= maximum_id <= minimum_id + 1000:
        raise ValueError("map ID audit range must contain at most 1001 IDs")
    temporary_dir = _isolated(output_dir)
    config, executable = Path(config_path).resolve(), Path(mysql_path).resolve()
    result = {"status": "unknown", "range": [minimum_id, maximum_id], "tables": {},
              "measured_at_utc": datetime.now(timezone.utc).isoformat(),
              "source": {"config_path": str(config), "connector_path": str(executable),
                         "transaction": "START TRANSACTION READ ONLY; ROLLBACK"}}
    secret_path = None
    try:
        config_bytes = config.read_bytes()
        text = config_bytes.decode("utf-8-sig")
        result["source"]["config_sha256"] = _sha(config_bytes)
        result["source"]["connector_sha256"] = _sha(executable.read_bytes())
        assignments = re.findall(r'^\s*WorldDatabaseInfo\s*=\s*"([^"\r\n]*)"\s*(?:#.*)?$', text, re.MULTILINE)
        if len(assignments) != 1 or len(assignments[0].split(";")) != 5:
            raise ValueError("unsupported connection configuration")
        host, port, user, password, database = assignments[0].split(";")
        if not host or not user or not database or not 1 <= int(port) <= 65535:
            raise ValueError("invalid connection configuration")
        quote = lambda value: '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'
        options = ("[client]\nhost=" + quote(host) + "\nport=" + str(int(port))
                   + "\nuser=" + quote(user) + "\npassword=" + quote(password) + "\n")
        temporary_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", suffix=".cnf", dir=temporary_dir,
                                         delete=False) as output:
            secret_path = Path(output.name)
            output.write(options)
        query = (
            "SET SESSION TRANSACTION READ ONLY; START TRANSACTION READ ONLY; "
            f"SELECT 'map_dbc',ID,Directory,InstanceType FROM map_dbc WHERE ID BETWEEN {minimum_id} "
            f"AND {maximum_id} OR Directory='{map_directory}'; "
            f"SELECT 'mapdifficulty_dbc',ID,MapID,Difficulty FROM mapdifficulty_dbc WHERE MapID BETWEEN "
            f"{minimum_id} AND {maximum_id}; SELECT 'instance_template',map,parent,script,allowMount "
            f"FROM instance_template WHERE map BETWEEN {minimum_id} AND {maximum_id}; "
            "SELECT 'max_difficulty_id',COALESCE(MAX(ID),0) FROM mapdifficulty_dbc; "
            "SELECT 'schema',TABLE_NAME,COLUMN_NAME,COLUMN_TYPE FROM information_schema.columns "
            "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='instance_template'; ROLLBACK;"
        )
        process = subprocess.run([str(executable), "--defaults-extra-file=" + str(secret_path), "--batch",
                                  "--raw", "--skip-column-names", "--connect-timeout=3", database],
                                 input=query, text=True, capture_output=True, timeout=15)
        if process.returncode != 0:
            raise ValueError("read-only registration query failed")
        tables = {"map_dbc": [], "mapdifficulty_dbc": [], "instance_template": []}
        schema, maximum_difficulty_id = [], None
        for line in process.stdout.splitlines():
            parts = line.split("\t")
            tag = parts[0]
            if tag == "map_dbc":
                tables[tag].append(dict(ID=int(parts[1]), Directory=parts[2], InstanceType=int(parts[3])))
            elif tag == "mapdifficulty_dbc":
                tables[tag].append(dict(ID=int(parts[1]), MapID=int(parts[2]), Difficulty=int(parts[3])))
            elif tag == "instance_template":
                tables[tag].append(dict(map=int(parts[1]), parent=int(parts[2]), script=parts[3],
                                        allowMount=int(parts[4])))
            elif tag == "max_difficulty_id":
                maximum_difficulty_id = int(parts[1])
            elif tag == "schema":
                schema.append({"table": parts[1], "column": parts[2], "type": parts[3]})
            else:
                raise ValueError("unexpected read-only audit output")
        if maximum_difficulty_id is None or {row["column"] for row in schema} != {
                "map", "parent", "script", "allowMount"}:
            raise ValueError("registration audit response is incomplete")
        if (_sha(config.read_bytes()) != result["source"]["config_sha256"]
                or _sha(executable.read_bytes()) != result["source"]["connector_sha256"]):
            raise ValueError("registration audit dependency changed during the read")
        result.update(status="measured", tables=tables, instance_template_schema=schema,
                      maximum_difficulty_record_id=maximum_difficulty_id)
    except (OSError, ValueError, UnicodeError, IndexError, subprocess.TimeoutExpired):
        result["reason"] = "configured read-only database audit unavailable or incomplete"
    finally:
        if secret_path:
            secret_path.unlink(missing_ok=True)
    result["id"] = stable_id("database-registration-audit", result)
    return result


def audit_map_registration(client_audit, server_map, server_difficulty, database_audit, *, map_id, map_directory):
    _integer(map_id, "map_id")
    _directory(map_directory)
    maps = client_audit.get("sources", {}).get("Map", []) + [server_map]
    difficulties = client_audit.get("sources", {}).get("MapDifficulty", []) + [server_difficulty]
    conflicts = []
    for snapshot in maps:
        for entry in snapshot["entries"]:
            if entry["id"] == map_id or entry["directory"].casefold() == map_directory.casefold():
                conflicts.append({"source_id": snapshot["id"], "kind": "Map", "entry": entry})
    for snapshot in difficulties:
        for entry in snapshot["entries"]:
            if entry["map_id"] == map_id:
                conflicts.append({"source_id": snapshot["id"], "kind": "MapDifficulty", "entry": entry})
    for table, rows in database_audit.get("tables", {}).items():
        for row in rows:
            recorded_id = row.get("ID") if table == "map_dbc" else row.get("MapID", row.get("map"))
            directory = row.get("Directory", "") or ""
            if recorded_id == map_id or directory.casefold() == map_directory.casefold():
                conflicts.append({"source_id": database_audit["id"], "kind": table, "entry": row})
    complete = (client_audit.get("status") == "measured" and database_audit.get("status") == "measured"
                and database_audit["range"][0] <= map_id <= database_audit["range"][1]
                and bool(client_audit.get("sources", {}).get("Map"))
                and bool(client_audit.get("sources", {}).get("MapDifficulty")))
    result = {"schema_version": 1, "map_id": map_id, "map_directory": map_directory,
              "status": "conflict" if conflicts else "unused_in_audited_sources" if complete else "unknown",
              "conflicts": conflicts, "evidence_ids": [client_audit["id"], server_map["id"],
                                                        server_difficulty["id"], database_audit["id"]],
              "deployment_reserved": False, "in_game_validated": False, "unknowns": [
                  "Audit is a snapshot; recheck before deployment to detect concurrent registration.",
                  "Client loose overrides and other deployment/client profiles are outside this audit."]}
    difficulty_ids = [entry["id"] for snapshot in difficulties for entry in snapshot["entries"]]
    result["next_difficulty_record_id"] = max(
        difficulty_ids + [database_audit.get("maximum_difficulty_record_id", 0)]) + 1
    result["audited_map_sha256"] = sorted({snapshot["sha256"] for snapshot in maps})
    result["audited_difficulty_sha256"] = sorted({snapshot["sha256"] for snapshot in difficulties})
    result["measured_at_utc"] = datetime.now(timezone.utc).isoformat()
    result["id"] = stable_id("map-registration", result)
    return result


def _append(data, schema, row, block):
    rows, old_block, stride = _wdbc(data, schema)
    original_records = data[20:20 + len(rows) * stride]
    combined = (struct.pack("<4s4I", b"WDBC", len(rows) + 1, SCHEMAS[schema][0], stride, len(block))
                + original_records + struct.pack(f"<{len(row)}I", *row) + block)
    _wdbc(combined, schema)
    if combined[20:20 + len(original_records)] != original_records or not block.startswith(old_block):
        raise AssertionError("original DBC records or string offsets changed")
    return combined, {"source_sha256": _sha(data), "staged_sha256": _sha(combined),
                      "original_records_sha256": _sha(original_records), "original_rows_byte_exact": True,
                      "original_string_block_retained": True, "original_record_count": len(rows),
                      "staged_record_count": len(rows) + 1, "new_record_id": row[0]}


def append_map_entry(data, *, map_id, map_directory, title, template_id=36, max_players=5):
    _integer(map_id, "map_id")
    _integer(template_id, "template_id")
    _integer(max_players, "max_players", 40)
    _directory(map_directory)
    if max_players == 0 or not isinstance(title, str) or not title.strip() or "\0" in title or len(title) > 100:
        raise ValueError("title and max_players must describe a bounded, named dungeon")
    rows, block, _ = _wdbc(data, "Map")
    if any(row[0] == map_id or _string(block, row[1]).casefold() == map_directory.casefold() for row in rows):
        raise ValueError("map ID or directory is already registered")
    template = next((row for row in rows if row[0] == template_id), None)
    if template is None or template[2] != 1:
        raise ValueError("template must be an existing WotLK party dungeon")
    row = list(template)
    row[0], row[1] = map_id, len(block)
    block += map_directory.encode("ascii") + b"\0"
    name_offset = len(block)
    block += title.encode("utf-8") + b"\0"
    row[2:5] = [1, 0, 0]
    row[5:21] = [name_offset] * 16
    row[22] = 0  # No false association with the donor dungeon's AreaTable row.
    row[23:57] = [0] * 34
    row[59], row[60], row[61] = 0xFFFFFFFF, 0, 0  # No fabricated outdoor corpse/entrance coordinates.
    row[62], row[63], row[64], row[65] = 0xFFFFFFFF, 2, 0, max_players
    return _append(data, "Map", row, block)


def append_mapdifficulty_entry(data, *, map_id, record_id, template_map_id=36, max_players=5):
    _integer(map_id, "map_id")
    _integer(record_id, "record_id", 0x7FFFFFFF)
    _integer(max_players, "max_players", 40)
    _integer(template_map_id, "template_map_id")
    if max_players == 0:
        raise ValueError("max_players must be positive")
    rows, block, _ = _wdbc(data, "MapDifficulty")
    if any(row[0] == record_id or row[1] == map_id for row in rows):
        raise ValueError("difficulty record ID or map ID is already registered")
    template = next((row for row in rows if row[1] == template_map_id and row[2] == 0), None)
    if template is None:
        raise ValueError("normal dungeon difficulty template is missing")
    row = list(template)
    row[0:3] = [record_id, map_id, 0]
    row[3:20] = [0] * 17
    row[21] = max_players
    return _append(data, "MapDifficulty", row, block)


def stage_registration(client_map, client_difficulty, server_map, server_difficulty, *, output_dir,
                       map_id, map_directory, title, difficulty_record_id, template_id=36, audit=None):
    """Write isolated client/server payloads plus exact rollback bytes; never deploy."""
    directory = _isolated(output_dir)
    if audit is None or audit.get("status") != "unused_in_audited_sources":
        raise ValueError("a completed, conflict-free registration audit is required before staging")
    if audit.get("map_id") != map_id or audit.get("map_directory") != map_directory:
        raise ValueError("registration audit does not match the requested map")
    if difficulty_record_id != audit.get("next_difficulty_record_id"):
        raise ValueError("difficulty record ID must be the audited collision-free next record ID")
    if any(_sha(data) not in audit.get("audited_map_sha256", []) for data in (client_map, server_map)):
        raise ValueError("Map.dbc staging input was not included in the registration audit")
    if any(_sha(data) not in audit.get("audited_difficulty_sha256", [])
           for data in (client_difficulty, server_difficulty)):
        raise ValueError("MapDifficulty.dbc staging input was not included in the registration audit")
    files, proofs = {}, []
    for profile, original_map, original_difficulty in (("client", client_map, client_difficulty),
                                                      ("server", server_map, server_difficulty)):
        staged_map, map_proof = append_map_entry(original_map, map_id=map_id, map_directory=map_directory,
                                                title=title, template_id=template_id)
        staged_difficulty, difficulty_proof = append_mapdifficulty_entry(
            original_difficulty, map_id=map_id, record_id=difficulty_record_id, template_map_id=template_id)
        base = "client-payload/DBFilesClient" if profile == "client" else "server-payload/dbc"
        prepared = (("Map", original_map, staged_map, map_proof),
                    ("MapDifficulty", original_difficulty, staged_difficulty, difficulty_proof))
        for name, original, staged, proof in prepared:
            files[f"{base}/{name}.dbc"] = staged
            files[f"rollback/{profile}/{name}.dbc"] = original
            proofs.append({"id": f"staged-dbc:{profile}:{name.lower()}:{_sha(staged)[:32]}",
                           "profile": profile, "name": name,
                           "path": str(directory / f"{base}/{name}.dbc"), **proof})
    # No original row is overwritten. This SQL is an unapplied, guarded registration candidate.
    sql = ("-- Isolated dungeon registration candidate; not applied.\n"
           "-- Recheck map_dbc, mapdifficulty_dbc and instance_template before deployment.\n"
           "-- A conflicting existing row must be preserved and resolved, not overwritten.\n"
           "INSERT INTO `instance_template` (`map`, `parent`, `script`, `allowMount`)\n"
           f"SELECT {map_id}, 0, '', 0 WHERE NOT EXISTS "
           f"(SELECT 1 FROM `instance_template` WHERE `map` = {map_id});\n")
    files["server-payload/registration-sql-proposal.txt"] = sql.encode("utf-8")
    paths = [_isolated(directory / name) for name in files]
    if any(path.exists() for path in paths) or (directory / "registration-receipt.json").exists():
        raise ValueError("registration stage is immutable; select a fresh output directory")
    directory.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        path = _isolated(directory / name)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as output:
            output.write(data)
            output.flush()
            os.fsync(output.fileno())
    receipt = {"schema_version": 1, "status": "staged_readback_verified", "map_id": map_id,
               "map_directory": map_directory, "difficulty_record_id": difficulty_record_id,
               "template_map_id": template_id, "audit_id": audit["id"], "records": proofs,
               "files": [{"path": str(directory / name), "sha256": _sha(data), "size_bytes": len(data)}
                         for name, data in files.items()], "active_client_modified": False,
               "active_server_modified": False, "sql_applied": False, "in_game_validated": False,
               "unknowns": ["AreaTable/WMOAreaTable, outdoor entrance/corpse behavior and minimap are not authored.",
                            "Empty instance script registers a test instance without encounters, spawns or boss state.",
                            "Fresh registration checks and native/client testing remain deployment gates."]}
    for item in receipt["files"]:
        if _sha(Path(item["path"]).read_bytes()) != item["sha256"]:
            raise ValueError("staged DBC readback differed from authored bytes")
    receipt["id"] = stable_id("dungeon-registration-stage", receipt)
    atomic_json(directory / "registration-receipt.json", receipt)
    return receipt


def bind_registration_receipt(receipt_path, output_path):
    """Rebind historical duplicate byte IDs to unique contextual proof IDs.

    The historical receipt and every staged payload remain immutable. Exact
    byte identity is separately available through each proof's staged_sha256.
    """
    source, target = _isolated(receipt_path), _isolated(output_path)
    if target.exists():
        raise ValueError("bound registration receipt must be a new immutable file")
    raw = source.read_bytes()
    receipt = json.loads(raw)
    for item in receipt["files"]:
        if _sha(_isolated(item["path"]).read_bytes()) != item["sha256"]:
            raise ValueError("staged registration file changed after the historical receipt")
    original_id = receipt["id"]
    for proof in receipt["records"]:
        profile, name = proof["profile"], proof["name"]
        if profile not in ("client", "server") or name not in SCHEMAS:
            raise ValueError("registration proof has an unsupported profile or schema")
        staged = _isolated(proof["path"]).read_bytes()
        rollback = source.parent / "rollback" / profile / (name + ".dbc")
        original = _isolated(rollback).read_bytes()
        old_rows, old_strings, stride = _wdbc(original, name)
        new_rows, new_strings, _ = _wdbc(staged, name)
        if (_sha(staged) != proof["staged_sha256"] or _sha(original) != proof["source_sha256"]
                or len(new_rows) != len(old_rows) + 1
                or staged[20:20 + len(old_rows) * stride] != original[20:20 + len(old_rows) * stride]
                or not new_strings.startswith(old_strings)):
            raise ValueError("historical DBC preservation proof no longer matches its bytes")
        proof["id"] = f"staged-dbc:{profile}:{name.lower()}:{_sha(staged)[:32]}"
    receipt["history"] = {"original_receipt_id": original_id, "path": str(source), "sha256": _sha(raw),
                          "reason": "unique client/server contextual IDs; staged bytes unchanged"}
    receipt["id"] = stable_id("dungeon-registration-stage", {key: value for key, value in receipt.items()
                                                              if key != "id"})
    atomic_json(target, receipt)
    return receipt


def validate_global_wdt(data, *, expected_wmo=None, source=None):
    """Strict structural gate, independent of generic validators' permissive flags."""
    chunks = list(_chunks(data))
    names = [name for name, _, _ in chunks]
    if len(set(names)) != len(names):
        raise ValueError("global WDT contains duplicate chunks")
    by_name = {name: payload for name, _, payload in chunks}
    if names[:3] != ["MVER", "MPHD", "MAIN"]:
        raise ValueError("WDT must retain extractor-compatible MVER/MPHD/MAIN ordering")
    if by_name["MVER"] != struct.pack("<I", 18) or len(by_name["MPHD"]) != 32:
        raise ValueError("WotLK WDT version 18 and 32-byte MPHD required")
    flags = struct.unpack_from("<I", by_name["MPHD"])[0]
    if flags != 1 or by_name["MAIN"] != b"\0" * 32768:
        raise ValueError("global-only WotLK WDT requires MPHD flag1 and zero 64x64 MAIN")
    wmo = by_name.get("MWMO", b"")
    if not wmo.endswith(b"\0") or wmo.count(b"\0") != 1:
        raise ValueError("exactly one null-terminated global WMO member is required")
    member = wmo[:-1].decode("ascii").replace("\\", "/")
    if not member.lower().endswith(".wmo") or any(part in ("", ".", "..") for part in member.split("/")):
        raise ValueError("global WMO reference must be a relative .wmo archive path")
    if ":" in member or names.index("MWMO") > names.index("MODF"):
        raise ValueError("global member path or native MWMO/MODF ordering is invalid")
    if expected_wmo and member.casefold() != expected_wmo.replace("\\", "/").casefold():
        raise ValueError("WDT references a different WMO")
    placement = by_name.get("MODF", b"")
    if len(placement) != 64:
        raise ValueError("global WDT must contain exactly one complete 64-byte MODF")
    values = struct.unpack("<2I12f4H", placement)
    if values[0] != 0 or any(not math.isfinite(value) for value in values[2:14]):
        raise ValueError("global MODF name index or geometry is invalid")
    if any(values[8 + axis] > values[11 + axis] for axis in range(3)):
        raise ValueError("MODF bounds min exceeds max")
    result = {"status": "structurally_validated", "sha256": _sha(data), "source": source or {},
              "version": 18, "flags": flags, "terrain_tiles": 0, "global_wmo": member,
              "placement": {"name_index": values[0], "unique_id": values[1],
                            "position_adt": list(values[2:5]), "rotation_adt": list(values[5:8]),
                            "bounds_adt": {"min": list(values[8:11]), "max": list(values[11:14])},
                            "flags": values[14], "doodad_set": values[15], "name_set": values[16],
                            "scale_raw": values[17]}, "client_loaded": False, "native_reachability": None,
              "unknowns": ["Structural validation does not prove client placement or native collision/path results."]}
    result["id"] = "wdt-validation:" + _sha(data)[:32]
    return result
