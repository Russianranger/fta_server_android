"""Generate the Fel Command Banner's owned creature DBC rows without replacing live files."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dbc", required=True, type=Path)
    parser.add_argument("--native-tools", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(args.native_tools))
    from native_io import DBC

    names = ("CreatureModelData", "CreatureDisplayInfo", "GameObjectDisplayInfo")
    tables = {name: DBC(name, (args.dbc / (name + ".dbc")).read_bytes()) for name in names}
    banner = tables["GameObjectDisplayInfo"].rows[6816]
    model = dict(tables["CreatureModelData"].rows[2965])
    model.update(ID=901400, ModelName=banner["ModelName"], SoundID=0, BloodID=0,
                 FootprintTextureID=0, FootprintTextureLength=0.0, FootprintTextureWidth=0.0)
    # Keep the Fel Orc doodad's native bounds when the client loads it as a creature.
    for axis in "XYZ":
        for edge in ("Min", "Max"):
            key = "GeoBox" + edge + axis
            model[key] = banner[key]
    model["CollisionWidth"] = max(model["GeoBoxMaxX"] - model["GeoBoxMinX"],
                                  model["GeoBoxMaxY"] - model["GeoBoxMinY"])
    model["CollisionHeight"] = model["GeoBoxMaxZ"] - model["GeoBoxMinZ"]
    display = dict(tables["CreatureDisplayInfo"].rows[27399])
    display.update(ID=901400, ModelID=901400)
    owned = {"CreatureModelData": [model], "CreatureDisplayInfo": [display]}
    for name, rows in owned.items():
        for row in rows:
            for key, kind, _ in tables[name].fields:
                if kind == "float":
                    row[key] = struct.unpack("<f", struct.pack("<f", row[key]))[0]
    proof = {}
    encoded = {}
    for name, rows in owned.items():
        table = tables[name]
        for row in rows:
            if row["ID"] in table.rows:
                if table.rows[row["ID"]] != row:
                    raise ValueError(f"Conflicting owned row {name}/{row['ID']}")
            else:
                table.put(row)
        table.verify_preserved()
        payload = table.encode()
        check = DBC(name, payload)
        if check.rows[901400] != rows[0]:
            raise ValueError(f"Round-trip mismatch in {name}")
        if not check.strings.startswith(tables[name].original[20 +
                len(table.original_records) * table.size:]):
            raise ValueError(f"Original strings changed in {name}")
        encoded[name] = payload
        proof[name] = {"before_sha256": hashlib.sha256(table.original).hexdigest(),
                       "sha256": hashlib.sha256(payload).hexdigest(),
                       "preserved_records": len(table.original_records), "owned_ids": [901400]}

    args.output.mkdir(parents=True, exist_ok=True)
    for name, payload in encoded.items():
        (args.output / (name + ".dbc")).write_bytes(payload)
    for name, data in (("banner-owned-rows.json", owned), ("banner-dbc-proof.json", proof)):
        (args.output / name).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(proof, indent=2))


if __name__ == "__main__":
    main()
