#!/usr/bin/env python3
"""Recover maps for script-spawned loot creatures absent from creature spawns."""

import argparse
import json
import pathlib
import re
import struct


AREAS = {"karazhan": 532, "magtheridonslair": 544, "gruulslair": 565, "serpentshrine": 548,
         "eye": 550, "battleformounthyjal": 534, "blacktemple": 564, "sunwellplateau": 580,
         "zulaman": 568, "shatteredhalls": 540, "bloodfurnace": 542, "hellfireramparts": 543,
         "steamvault": 545, "underbog": 546, "slavepens": 547, "arcatraz": 552, "botanica": 553,
         "mechanar": 554, "shadowlabyrinth": 555, "sethekkhalls": 556, "manatombs": 557,
         "auchenaicrypts": 558, "escapefromdurnholdekeep": 560, "theblackmorass": 269,
         "magistersterrace": 585}


def generate(snapshot, repository, dbc):
    creatures = json.loads((snapshot / "creature_template.json").read_text(encoding="utf-8"))
    scripts = {r["ScriptName"] for r in creatures if r["ScriptName"]}
    known = {}
    by_id = {}
    summoned_by_spell = {}
    blob = (dbc / "Spell.dbc").read_bytes()
    _, count, fields, size, _ = struct.unpack_from("<4s4I", blob)
    for index in range(count):
        row = struct.unpack_from("<" + "i" * fields, blob, 20 + index * size)
        summoned = [row[110 + j] for j in range(3) if row[71 + j] == 28 and row[110 + j] > 0]
        if summoned:
            summoned_by_spell[row[0]] = summoned
    for file in (repository / "src/server/scripts").rglob("*"):
        if file.suffix not in (".cpp", ".h"):
            continue
        area = next((p.lower() for p in file.parts if p.lower() in AREAS), None)
        map_id = AREAS[area] if area else 530 if "Outland" in file.parts else None
        if map_id is None:
            continue
        text = file.read_text(encoding="utf-8", errors="replace")
        for name in scripts.intersection(re.findall(r"\b[A-Za-z_][A-Za-z_0-9]*\b", text)):
            known.setdefault(name, []).append((map_id, str(file.relative_to(repository))))
        ids = re.findall(r"\b(?:NPC|BOSS|CREATURE)_[A-Za-z_0-9]+\s*=\s*(\d+)", text)
        ids += re.findall(r"\bSummonCreature\s*\(\s*(\d+)", text)
        spell_ids = re.findall(r"\bSPELL_[A-Za-z_0-9]+\s*=\s*(\d+)", text)
        for spell_id in spell_ids:
            ids.extend(str(i) for i in summoned_by_spell.get(int(spell_id), []))
        for ident in ids:
            by_id.setdefault(int(ident), []).append((map_id, str(file.relative_to(repository))))
    spawned = {r[0] for r in json.loads((snapshot / "creature_maps.json").read_text(encoding="utf-8"))}
    inferred = []
    for row in creatures:
        if row["entry"] in spawned:
            continue
        evidence = known.get(row["ScriptName"], []) or by_id.get(row["entry"], [])
        maps = {m for m, _ in evidence}
        if len(maps) == 1:
            inferred.append({"entry": row["entry"], "name": row["name"], "map": next(iter(maps)),
                             "evidence": evidence[0][1]})
    (snapshot / "script_spawn_maps.json").write_text(json.dumps(inferred, indent=2) + "\n", encoding="utf-8")
    print(f"Recovered {len(inferred)} script-spawned creature map records")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("snapshot", type=pathlib.Path)
    cli.add_argument("repository", type=pathlib.Path)
    cli.add_argument("dbc", type=pathlib.Path)
    args = cli.parse_args()
    generate(args.snapshot, args.repository, args.dbc)
