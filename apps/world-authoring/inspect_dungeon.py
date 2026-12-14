"""Concise cached dungeon summaries with explicit evidence drill-down."""

import argparse
import json
from pathlib import Path
import sys

from world_authoring.cave_store import CaveStore
from world_authoring.dungeon_package import read_summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", default=r"G:\WoW Stuff\Tools-master\World Authoring\dungeon-lab\store")
    commands = parser.add_subparsers(dest="command", required=True)
    overview = commands.add_parser("overview")
    overview.add_argument("--full", action="store_true")
    saved = commands.add_parser("saved")
    saved.add_argument("--kind")
    saved.add_argument("--limit", type=int, default=10)
    report = commands.add_parser("report")
    report.add_argument("--id", required=True)
    report.add_argument("--full", action="store_true")
    evidence = commands.add_parser("evidence")
    evidence.add_argument("--report", required=True)
    evidence.add_argument("--id")
    evidence.add_argument("--limit", type=int, default=40)
    evidence.add_argument("--offset", type=int, default=0)
    args = parser.parse_args(argv)
    try:
        if args.command == "overview":
            value = read_summary(Path(args.store).parent)
            if not args.full:
                value = {key: value[key] for key in ("id", "name", "status", "summary", "validation")}
        else:
            store = CaveStore(args.store)
            if args.command == "saved":
                value = store.list(args.kind, args.limit)
            elif args.command == "report":
                value = store.get(args.id, args.full)
            else:
                value = store.evidence(args.report, args.id, args.limit, args.offset)
        print(json.dumps(value, ensure_ascii=False, allow_nan=False))
        return 0
    except (ValueError, KeyError, OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "error", "reason": str(exc)}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
