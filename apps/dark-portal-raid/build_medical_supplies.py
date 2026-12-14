"""Append the Dark Portal medical supply item and its client on-use description to existing DBCs."""

import argparse
import hashlib
import json
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dbc", required=True, type=Path)
    parser.add_argument("--native-tools", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(args.native_tools))
    from native_io import DBC

    tables = {name: DBC(name, (args.dbc / (name + ".dbc")).read_bytes()) for name in ("Item", "Spell")}
    item = dict(tables["Item"].rows[21991])
    item.update(ID=901401, SubclassID=0)
    # The controller handles selection, fixed healing and consumption. The native dummy effect is inert.
    spell = {key: "" if kind == "string" else 0.0 if kind == "float" else 0
             for key, kind, _ in tables["Spell"].fields}
    spell.update(ID=901401, CastingTimeIndex=1, RangeIndex=1, RecoveryTime=180000, EquippedItemClass=-1,
                 SpellIconID=tables["Spell"].rows[27031]["SpellIconID"], SchoolMask=2)
    spell["Effect[0]"] = 3
    spell["ImplicitTargetA[0]"] = 1
    spell["Name_Lang[0]"] = "Expedition Medical Supplies"
    spell["Description_Lang[0]"] = (
        "Instantly restores up to 20,000 health to each of the five most wounded living expedition soldiers. "
        "Usable only by the raid leader during the Battle for the Dark Portal."
    )
    spell["Name_Lang_Mask"] = 16712190
    spell["Description_Lang_Mask"] = 16712190
    for index in range(3):
        spell[f"EffectChainAmplitude[{index}]"] = 1.0
        spell[f"Field{227 + index}"] = 1.0
    owned = {"Item": [item], "Spell": [spell]}
    encoded, proof = {}, {}
    for name, rows in owned.items():
        table = tables[name]
        for row in rows:
            existing = table.rows.get(row["ID"])
            if existing is not None and existing != row:
                raise ValueError(f"Conflicting owned row {name}/{row['ID']}")
            if existing is None:
                table.put(row)
        table.verify_preserved()
        encoded[name] = table.encode()
        if DBC(name, encoded[name]).rows[901401] != rows[0]:
            raise ValueError(f"Round-trip mismatch in {name}")
        proof[name] = {"before_sha256": hashlib.sha256(table.original).hexdigest(),
                       "sha256": hashlib.sha256(encoded[name]).hexdigest(),
                       "preserved_records": len(table.original_records), "owned_ids": [901401]}
    args.output.mkdir(parents=True, exist_ok=True)
    for name, data in encoded.items():
        (args.output / (name + ".dbc")).write_bytes(data)
    for name, data in (("medical-owned-rows.json", owned), ("medical-dbc-proof.json", proof)):
        (args.output / name).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(proof, indent=2))


if __name__ == "__main__":
    main()
