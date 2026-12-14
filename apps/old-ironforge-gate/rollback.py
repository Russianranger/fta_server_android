"""Reverse only this release; refuse to remove a gate/key already placed or distributed."""
from contextlib import ExitStack
import argparse
import ctypes as c
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))
import release as r


def remove_dbc(name, raw, additions):
    dbc = r.DBC(name, raw)
    for row in additions[name]:
        assert dbc.rows.get(row['ID']) == row, ('Owned DBC row drift', name, row['ID'])
        del dbc.records[row['ID']]
        del dbc.rows[row['ID']]
    result = dbc.encode()
    checked = r.DBC(name, result)
    assert all(checked.records.get(i) == value for i, value in dbc.original_records.items()
               if i not in {row['ID'] for row in additions[name]})
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    root = args.root
    plan = r.load(root / 'Reports/Installed.json')
    additions = r.load(r.APP / 'DBC_Additions.json')
    r.writer.idle()
    with ExitStack() as stack:
        for name in ('server-publish', 'server-publish.lock', 'client-archive-write', 'client-archive-write.lock'):
            stack.enter_context(r.writer.lease(name))
        assert not r.query('SELECT guid FROM gameobject WHERE id=900950;'), 'Remove placed gates before rollback'
        assert not r.query('SELECT guid FROM acore_characters.item_instance WHERE itemEntry=900950;'), \
            'Remove distributed keys before rollback'
        # Verify every fixed geometry/source preimage before any mutation.
        for entry in plan['files']:
            if 'dbc' not in entry or entry['before'] is None:
                assert r.digest(entry['target']) == entry['after'], entry['target']
        for archive in plan['archives']:
            target = Path(archive['target'])
            r.writer.exclusive(target)
            edits = []
            with r.Archive(target) as reader:
                for entry in archive['entries']:
                    raw = reader.read(entry['member'])
                    if entry['member'].lower().endswith('.dbc'):
                        name = Path(entry['member']).stem
                        output = remove_dbc(name, raw, additions)
                    else:
                        assert r.sha(raw) == entry['after']
                        output = Path(entry['backup']).read_bytes() if entry['before'] else None
                    edits.append((entry['member'], output))
            with r.writer.Writer(target) as writer:
                for index, (member, output) in enumerate(edits):
                    if output is None:
                        lib = r.writer.LIB
                        lib.SFileRemoveFile.argtypes = [c.c_void_p, c.c_char_p, c.c_uint32]
                        lib.SFileRemoveFile.restype = c.c_bool
                        assert lib.SFileRemoveFile(writer.handle, member.encode(), 0), c.get_last_error()
                    else:
                        staged = root / 'Rollback/Staged' / (archive['key'] + '_' + str(index))
                        staged.parent.mkdir(parents=True, exist_ok=True)
                        staged.write_bytes(output)
                        writer.add(member, staged)
            with r.Archive(target) as reader:
                for member, output in edits:
                    assert reader.read(member) == output if output is not None else not reader.has(member)
        for entry in plan['files']:
            target = Path(entry['target'])
            if 'dbc' in entry and entry['before'] is not None:
                target.write_bytes(remove_dbc(entry['dbc']['name'], target.read_bytes(), additions))
            elif entry['before'] is None:
                target.unlink()
            else:
                raw = Path(entry['backup']).read_bytes()
                assert r.sha(raw) == entry['before']
                target.write_bytes(raw)
                assert r.digest(target) == entry['before']
        r.query('START TRANSACTION; DELETE FROM gameobject_template_addon WHERE entry=900950;'
                'DELETE FROM gameobject_template WHERE entry=900950; DELETE FROM item_template WHERE entry=900950;'
                + ''.join(f"DELETE FROM updates WHERE name='{name}';" for name in r.MIGRATIONS)
                + 'COMMIT;', xml=False)
        r.save(root / 'Reports/Rolled_Back.json', dict(rolled_back=True, permanent_spawns_removed=0))
    print('Owned assets, DBC rows and templates reversed; unrelated definitions preserved.')


if __name__ == '__main__':
    main()
