"""Restore both original closed entrances; never reintroduce the earlier wrong opening."""
import argparse
from contextlib import ExitStack
from pathlib import Path
import shutil

import deploy_vault as deploy


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    root = args.root.resolve()
    plan = deploy.load(root / 'Reports/Deployment_Plan.json')
    asset_entries = [e for e in plan['files'] if e['kind'] == 'asset']
    for entry in asset_entries:
        path = Path(entry['target'])
        current = deploy.digest(path) if path.exists() else None
        assert current in (entry['before'], entry['after'], entry['rollback_hash']), path
        if entry['rollback_source']:
            assert deploy.digest(entry['rollback_source']) == entry['rollback_hash']
    for row in plan['archives']:
        with deploy.Archive(Path(row['target'])) as archive:
            for entry in row['entries']:
                current = deploy.sha(archive.read(entry['member'])) if archive.has(entry['member']) else None
                assert current in (entry['before'], entry['after'], None), row['target']
    if not args.apply:
        print('PASS: rollback would restore both original closed entrances; no files changed.')
        return
    deploy.writer.idle()
    with ExitStack() as stack:
        for name in ('server-publish', 'server-publish.lock', 'client-archive-write', 'client-archive-write.lock'):
            stack.enter_context(deploy.writer.lease(name))
        deploy.writer.idle()
        for row in plan['archives']:
            path = Path(row['target'])
            assert path.stat().st_nlink == 1, (
                'Archive has linked backups; coordinate an atomic replacement: ' + str(path))
            deploy.writer.exclusive(path)
        for row in plan['archives']:
            path, entries = Path(row['target']), []
            with deploy.Archive(path) as archive:
                for entry in row['entries']:
                    if not archive.has(entry['member']):
                        continue
                    current = deploy.sha(archive.read(entry['member']))
                    assert current in (entry['before'], entry['after'])
                    entries.append(dict(member=entry['member'], before=current, after=None, path=None))
            if entries:
                deploy.archive(root, dict(key=row['key'] + '_rollback', target=str(path), entries=entries,
                    stamp=[path.stat().st_size, path.stat().st_mtime_ns]))
        for entry in asset_entries:
            path = Path(entry['target'])
            current = deploy.digest(path) if path.exists() else None
            assert current in (entry['before'], entry['after'], entry['rollback_hash'])
            if current == entry['rollback_hash']:
                continue
            if entry['rollback_source']:
                temporary = path.with_name(path.name + '.vault-rollback')
                assert not temporary.exists()
                shutil.copy2(entry['rollback_source'], temporary)
                assert deploy.digest(temporary) == entry['rollback_hash']
                temporary.replace(path)
            else:
                path.unlink()
            assert (deploy.digest(path) if path.exists() else None) == entry['rollback_hash']
        deploy.save(root / 'Reports/Rolled_Back.json', dict(rolled_back=True,
            both_original_entrances_closed=True, corrected_tools_retained=True))
    print('Both original gates restored. Restart worldserver and WoW to reload them.')


if __name__ == '__main__':
    main()
