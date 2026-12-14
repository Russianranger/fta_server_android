"""Index and display saved cave evidence; no source extraction or rerendering occurs."""

import argparse
import json
import sys

from world_authoring.cave_bundle import package_lab


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lab', default=r'G:\WoW Stuff\Tools-master\World Authoring\cave-lab')
    parser.add_argument('--geometry', required=True, help='Explicit final measured geometry JSON')
    parser.add_argument('--manifest', help='Defaults to the lab run-manifest.json')
    args = parser.parse_args(argv)
    try:
        receipt = package_lab(args.lab, args.geometry, manifest_path=args.manifest)
        print(json.dumps({key: receipt[key] for key in
                         ('geometry_id', 'analysis_store_id', 'gallery', 'manifest', 'publication_allowed')}))
        return 0
    except (ValueError, KeyError, OSError, json.JSONDecodeError) as exc:
        print(json.dumps({'status': 'error', 'reason': str(exc)}))
        return 2


if __name__ == '__main__':
    sys.exit(main())
