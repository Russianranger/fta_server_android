"""Concise local cave research retrieval; explicit flags retrieve full evidence."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

from world_authoring.cave_store import CaveStore


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--store', default=r'G:\WoW Stuff\Tools-master\World Authoring\cave-lab\store')
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('overview', help='Current cave and latest inspected treatments, with stable drill-down IDs')
    saved = commands.add_parser('saved')
    saved.add_argument('--kind')
    saved.add_argument('--limit', type=int, default=10)
    report = commands.add_parser('report')
    report.add_argument('--id', required=True)
    report.add_argument('--full', action='store_true')
    evidence = commands.add_parser('evidence')
    evidence.add_argument('--report', required=True)
    evidence.add_argument('--id')
    evidence.add_argument('--limit', type=int, default=40)
    evidence.add_argument('--offset', type=int, default=0)
    args = parser.parse_args(argv)
    try:
        store = CaveStore(args.store)
        if args.command == 'overview':
            receipt = json.loads((store.directory.parent / 'package-receipt.json').read_text(encoding='utf-8'))
            data = (store.directory.parent / 'overview.json').read_bytes()
            if hashlib.sha256(data).hexdigest() != receipt['overview_sha256']:
                raise ValueError('cave overview checksum changed')
            value = json.loads(data)
        elif args.command == 'saved':
            value = store.list(args.kind, args.limit)
        elif args.command == 'report':
            value = store.get(args.id, args.full)
        else:
            value = store.evidence(args.report, args.id, args.limit, args.offset)
        print(json.dumps(value, ensure_ascii=False, allow_nan=False))
        return 0
    except (ValueError, KeyError, OSError, json.JSONDecodeError) as exc:
        print(json.dumps({'status': 'error', 'reason': str(exc)}))
        return 2


if __name__ == '__main__':
    sys.exit(main())
