"""Stage independent per-destination DBC merges without changing any deployment file."""
from contextlib import ExitStack
from pathlib import Path

from author import NAMES, patch
from catalog import REPO, ROOT
from glyph_common import Archive, CLIENTS, EDITOR, SERVERS, load, module, save, sha


def prepare():
    assert not (ROOT / 'Plan.json').exists(), 'Retain the prepared plan and its preimages'
    assert load(ROOT / 'Reports/Staged_Verification.json')['passed']
    publisher = module('outland_prepare_leases', 'apps/world-discoveries/deploy.py')
    items = load(ROOT / 'Payload/Items.json')
    plan = dict(archives=[], files=[])

    def stage(label, name, raw, target, archive=False):
        candidate = ROOT / 'Payload/Destinations' / label / (name + '.dbc')
        backup = ROOT / 'Rollback/Destinations' / label / (name + '.dbc')
        for path, data in ((backup, raw), (candidate, patch(name, raw, items))):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        row = dict(path=str(candidate), backup=str(backup), before=sha(raw), after=sha(candidate.read_bytes()))
        if archive:
            row['member'] = 'DBFilesClient\\' + name + '.dbc'
        else:
            row['target'], row['staged'] = str(target), row.pop('path')
        return row

    with ExitStack() as locks:
        for name in ('client-archive-write', 'client-archive-write.lock', 'server-dbc-write', 'server-dbc-write.lock'):
            locks.enter_context(publisher.lease(name))
        for label, client in CLIENTS.items():
            target = client / 'Data/Patch-I.mpq'
            entries = []
            with Archive(target) as archive:
                for name in NAMES:
                    entries.append(stage(label, name, archive.read('DBFilesClient\\' + name + '.dbc'),
                                         target, archive=True))
            plan['archives'].append(dict(key=label, target=str(target), entries=entries,
                stamp=[target.stat().st_size, target.stat().st_mtime_ns]))
            print('Prepared four native members:', label, flush=True)
        for label, server in SERVERS.items():
            for name in NAMES:
                target = server / 'Data/dbc' / (name + '.dbc')
                plan['files'].append(stage(label + '_server', name, target.read_bytes(), target))
            print('Prepared four server DBCs:', label, flush=True)
        for index, relative in enumerate(('WoW Spell Editor/DBC_335_wotlk/Spell.dbc', 'Export/Spell.dbc')):
            target = EDITOR / relative
            plan['files'].append(stage('editor_' + str(index), 'Spell', target.read_bytes(), target))
    save(ROOT / 'Plan.json', plan)
    print('Prepared per-destination DBC candidates and rollback preimages; nothing published', flush=True)


if __name__ == '__main__':
    prepare()
