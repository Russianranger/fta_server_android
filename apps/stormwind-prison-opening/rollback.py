"""Inspect or restore only this release's hash-guarded asset preimages."""
import argparse
from contextlib import ExitStack
import ctypes as c
from pathlib import Path
import shutil

import release as r


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    root = args.root.resolve()
    plan = r.load(root / 'Reports/Deployment_Plan.json')
    for entry in plan['files']:
        target = Path(entry['target'])
        current = r.digest(target) if target.exists() else None
        assert current in (entry['before'], entry['after']), ('Later file changes would be lost', target)
        if entry['backup']:
            assert r.digest(entry['backup']) == entry['before']
    for row in plan['archives']:
        with r.Archive(Path(row['target'])) as archive:
            for entry in row['entries']:
                current = r.sha(archive.read(entry['member'])) if archive.has(entry['member']) else None
                assert current in (entry['before'], entry['after']), ('Later WMO changes', row['target'])
                if entry['backup']:
                    assert r.digest(entry['backup']) == entry['before']
    r.verify_protected(plan)
    if not args.apply:
        print('PASS: owned preimages and destination guards are valid; no files changed.')
        return
    r.writer.idle()
    with ExitStack() as stack:
        for name in ('server-publish', 'server-publish.lock', 'client-archive-write', 'client-archive-write.lock'):
            stack.enter_context(r.writer.lease(name))
        r.writer.idle()
        for row in plan['archives']:
            path = Path(row['target'])
            r.writer.exclusive(path)
            with r.writer.Writer(path) as archive:
                for entry in row['entries']:
                    current = r.sha(archive.read(entry['member'])) if archive.has(entry['member']) else None
                    assert current in (entry['before'], entry['after'])
                    if current == entry['before']:
                        continue
                    if entry['backup']:
                        archive.add(entry['member'], Path(entry['backup']))
                    else:
                        lib = r.writer.LIB
                        lib.SFileRemoveFile.argtypes = [c.c_void_p, c.c_char_p, c.c_uint32]
                        lib.SFileRemoveFile.restype = c.c_bool
                        assert lib.SFileRemoveFile(archive.handle, entry['member'].encode(), 0), c.get_last_error()
            with r.Archive(path) as archive:
                for entry in row['entries']:
                    assert (r.sha(archive.read(entry['member'])) if archive.has(entry['member']) else None
                        ) == entry['before']
        for entry in plan['files']:
            target = Path(entry['target'])
            current = r.digest(target) if target.exists() else None
            assert current in (entry['before'], entry['after'])
            if current == entry['before']:
                continue
            if entry['backup']:
                temporary = target.with_name(target.name + '.prison-rollback')
                assert not temporary.exists()
                shutil.copy2(entry['backup'], temporary)
                assert r.digest(temporary) == entry['before']
                temporary.replace(target)
            else:
                target.unlink()
            assert (r.digest(target) if target.exists() else None) == entry['before']
        r.verify_protected(plan)
        r.save(root / 'Reports/Rolled_Back.json', dict(rolled_back=True, database_changes=False))
    print('Restored the owned city assets. Restart worldserver and WoW to reload them.')


if __name__ == '__main__':
    main()
