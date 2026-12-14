"""Audit an isolated dungeon ID and stage complete client/server registration."""

import argparse
import hashlib
import json
from pathlib import Path

from world_authoring.dungeon_validation import (
    audit_client_archives, audit_database_mysql, audit_map_registration, inspect_map_dbc,
    inspect_mapdifficulty_dbc, stage_registration,
)
from world_authoring.library import atomic_json
from world_authoring.source_metrics import ClientAssetReader


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client-data-dir", default="G:/WoW Stuff/ChromieCraft_3.3.5a/Data")
    parser.add_argument("--server-dbc-dir", default="F:/Desktop/Dinklepack/Data/dbc")
    parser.add_argument("--config", default="F:/Desktop/Dinklepack/configs/worldserver.conf")
    parser.add_argument("--mysql", default="F:/Desktop/Dinklepack/mysql/bin/mysql.exe")
    parser.add_argument("--map-id", type=int, default=900)
    parser.add_argument("--directory", default="CinderveinFoundry")
    parser.add_argument("--title", default="Cindervein Foundry")
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    data_dir, server_dir, output = (Path(value).resolve() for value in
                                    (args.client_data_dir, args.server_dbc_dir, args.output_dir))
    # Every archive is audited independently. The order is explicit for this
    # operation, not a claim about a running client's loader implementation.
    archives = sorted(data_dir.glob("*.mpq"), key=lambda path: path.name.casefold(), reverse=True)
    for locale in sorted(path for path in data_dir.iterdir() if path.is_dir()):
        archives.extend(sorted(locale.glob("*.mpq"), key=lambda path: path.name.casefold(), reverse=True))
    reader = ClientAssetReader(data_dir, archive_paths=archives)
    client_audit = audit_client_archives(reader)
    server_map_bytes = (server_dir / "Map.dbc").read_bytes()
    server_difficulty_bytes = (server_dir / "MapDifficulty.dbc").read_bytes()
    server_map = inspect_map_dbc(server_map_bytes, {"path": str(server_dir / "Map.dbc")})
    server_difficulty = inspect_mapdifficulty_dbc(
        server_difficulty_bytes, {"path": str(server_dir / "MapDifficulty.dbc")})
    database = audit_database_mysql(args.config, args.mysql, output_dir=output / "audit",
                                    map_directory=args.directory,
                                    minimum_id=args.map_id, maximum_id=args.map_id)
    audit = audit_map_registration(client_audit, server_map, server_difficulty, database,
                                  map_id=args.map_id, map_directory=args.directory)
    # Use the highest explicitly listed matching client source. Its exact hash
    # must match a measured source in the audit and is retained in the receipt.
    client_map_bytes, _ = reader.read("DBFilesClient/Map.dbc")
    client_difficulty_bytes, _ = reader.read("DBFilesClient/MapDifficulty.dbc")
    snapshots = {"client-registration-archives": client_audit, "server-map": server_map,
                 "server-mapdifficulty": server_difficulty, "database-registration": database,
                 "selected-map-registration": audit}
    for name, report in snapshots.items():
        atomic_json(output / "audit" / (name + ".json"), report)
    receipt = stage_registration(client_map_bytes, client_difficulty_bytes, server_map_bytes,
                                 server_difficulty_bytes, output_dir=output, map_id=args.map_id,
                                 map_directory=args.directory, title=args.title,
                                 difficulty_record_id=audit["next_difficulty_record_id"], audit=audit)
    path = output / "registration-receipt.json"
    print(json.dumps({"id": receipt["id"], "status": receipt["status"], "map_id": args.map_id,
                      "difficulty_record_id": receipt["difficulty_record_id"], "path": str(path),
                      "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                      "active_client_modified": False, "sql_applied": False}, sort_keys=True))


if __name__ == "__main__":
    main()
