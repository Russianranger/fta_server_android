"""Synchronize reusable code into Tools-master while preserving all local cave research."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile


TOOLS_ROOT = Path(r'G:\WoW Stuff\Tools-master')


def install(destination, source=None):
    source = Path(source).resolve() if source is not None else Path(__file__).resolve().parent
    destination = Path(destination).resolve()
    tools = TOOLS_ROOT.resolve()
    if tools not in destination.parents or source == destination:
        raise ValueError('install destination must be a separate directory beneath Tools-master')
    files = sorted(path for path in source.rglob('*') if path.is_file()
                   and (path.suffix in ('.py', '.md', '.cmd')
                        or (path.suffix == '.json' and path.relative_to(source).parts[0] == 'schemas'))
                   and '__pycache__' not in path.parts
                   and not any(part in ('research', 'cave-lab', 'dungeon-lab', 'local-store', 'verification')
                               for part in path.relative_to(source).parts))
    if not (source / 'world_authoring' / 'cave_geometry.py').is_file():
        raise ValueError('source does not contain the authoring package')
    rows = []
    for path in files:
        relative = path.relative_to(source)
        target = (destination / relative).resolve()
        if destination not in target.parents:
            raise ValueError('installed code path escaped destination')
        target.parent.mkdir(parents=True, exist_ok=True)
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=target.parent, prefix='.install-', delete=False) as file:
                temporary = Path(file.name)
                file.write(data)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary, target)
            temporary = None
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
        if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            raise ValueError('installed code readback mismatch')
        rows.append({'path': relative.as_posix(), 'sha256': digest})
    receipt = {'installed_at': datetime.now(timezone.utc).isoformat(), 'source_root': str(source),
               'destination': str(destination), 'files': rows, 'file_count': len(rows),
               'local_research_preserved': True, 'server_changed': False}
    (destination / 'install-manifest.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--destination', default=str(TOOLS_ROOT / 'World Authoring'))
    args = parser.parse_args(argv)
    try:
        receipt = install(args.destination)
        print(json.dumps({key: receipt[key] for key in
                         ('destination', 'file_count', 'local_research_preserved', 'server_changed')}))
        return 0
    except (ValueError, OSError) as exc:
        print(json.dumps({'status': 'error', 'reason': str(exc)}))
        return 2


if __name__ == '__main__':
    sys.exit(main())
