#!/usr/bin/env python3
"""Read current client MPQ overlay DBCs and compare to the server snapshot, without deployment."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import sys


def digest(data):
    return hashlib.sha256(data).hexdigest()


def rank(token):
    token = token.lower()
    if token.isalpha() and token.isascii():
        value = 0
        for char in token:
            value = value * 26 + ord(char) - ord('a') + 1
        return True, 1_000_000_000_000 + value
    if token.isdigit() and int(token) > 3:
        return True, int(token) * 1_000_000
    match = re.fullmatch(r"(\d+)([a-z]+)", token)
    if match and int(match[1]) > 3:
        suffix = 0
        for char in match[2]:
            suffix = suffix * 26 + ord(char) - ord('a') + 1
        return True, int(match[1]) * 1_000_000 + suffix
    return False, 0


def client_archive_order(client, locale="enUS"):
    data = client / "Data"
    candidates = []
    for directory, prefix, localized in [(data, "patch-", False),
                                          (data / locale, f"patch-{locale.lower()}-", True)]:
        for path in directory.glob("*.mpq"):
            name = path.name.lower()
            if not name.startswith(prefix):
                continue
            token = name[len(prefix):-4]
            if token in ("", "2", "3"):
                continue
            recognized, priority = rank(token)
            candidates.append((recognized, priority, localized, str(path).lower(), path))
    ordered = [entry[-1] for entry in sorted(candidates, reverse=True)]
    standard = [f"{locale}/patch-{locale}-3.MPQ", "patch-3.MPQ", f"{locale}/patch-{locale}-2.MPQ",
                "patch-2.MPQ", f"{locale}/patch-{locale}.MPQ", "patch.MPQ", f"{locale}/locale-{locale}.MPQ",
                f"{locale}/base-{locale}.MPQ", f"{locale}/expansion-locale-{locale}.MPQ",
                f"{locale}/lichking-locale-{locale}.MPQ", f"{locale}/speech-{locale}.MPQ",
                f"{locale}/expansion-speech-{locale}.MPQ", f"{locale}/lichking-speech-{locale}.MPQ",
                "lichking.MPQ", "expansion.MPQ", "common-2.MPQ", "common.MPQ"]
    ordered.extend(data / name for name in standard if (data / name).exists())
    return ordered


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", required=True, type=Path)
    parser.add_argument("--server-dbc", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--archive-library", type=Path,
                        default=Path(r"G:\WoW Stuff\Tools-master\SpellVisualIntelligence\app"))
    args = parser.parse_args()
    sys.path.insert(0, str(args.archive_library))
    from core import Archives
    names = ["Spell", "Item", "ItemDisplayInfo", "SpellVisual", "SpellVisualKit",
             "SpellVisualEffectName", "SpellVisualKitModelAttach", "SpellIcon", "SpellDuration"]
    paths = client_archive_order(args.client)
    archive = Archives(paths)
    rows = []
    args.output.mkdir(parents=True, exist_ok=True)
    try:
        for name in names:
            raw, origin = archive.read(f"DBFilesClient\\{name}.dbc")
            if raw is None:
                raise FileNotFoundError(name)
            (args.output / f"{name}.dbc").write_bytes(raw)
            server = (args.server_dbc / f"{name}.dbc").read_bytes()
            row = {"table": name, "source": origin, "server_sha256": digest(server),
                   "client_sha256": digest(raw), "byte_identical": raw == server}
            if raw != server:
                def records(data):
                    count, fields, size = struct.unpack_from("<3I", data, 4)
                    return {struct.unpack_from("<I", data, 20 + i * size)[0]:
                            data[20 + i * size:20 + (i + 1) * size] for i in range(count)}
                a, b = records(raw), records(server)
                row["client_only_ids"] = sorted(set(a) - set(b))
                row["server_only_ids"] = sorted(set(b) - set(a))
                row["different_shared_record_ids"] = [key for key in a.keys() & b.keys() if a[key] != b[key]]
            rows.append(row)
    finally:
        archive.close()
    result = {"client": str(args.client), "ordered_archives": list(map(str, paths)),
              "ordering_reference": "WarcraftXL/src/host/mpq/MpqStore.cpp HigherPatchPriority and FullClient order",
              "all_tables_identical": all(row["byte_identical"] for row in rows), "tables": rows}
    (args.output / "client-dbc-overlay-audit.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"all_tables_identical": result["all_tables_identical"],
                      "tables": [{"table": r["table"], "archive": r["source"]["archive"],
                                  "identical": r["byte_identical"]} for r in rows]}, indent=2))


if __name__ == "__main__":
    main()
