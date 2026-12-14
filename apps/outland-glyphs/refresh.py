"""Re-author staged candidates after review, retaining all original preimages and plan revisions."""
from contextlib import ExitStack
from pathlib import Path
import shutil

from author import DISPLAY, MIGRATION, NAMES, migration_sql, patch
from catalog import GLYPHS, HELPERS, REPO, ROOT
from glyph_common import Archive, CLIENTS, EDITOR, SERVERS, load, module, save, sha


def main():
    assert not (ROOT / 'Reports/Installed.json').exists(), 'Use a forward repair after installation'
    revisions = ROOT / 'StagingRevisions'
    revision = revisions / str(len(list(revisions.iterdir())) + 1 if revisions.exists() else 1)
    revision.mkdir(parents=True)
    for relative in ('Manifest.json', 'Plan.json', 'Payload/Items.json', *(
            'Payload/dbc/' + name + '.dbc' for name in NAMES)):
        source = ROOT / relative
        target = revision / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    shutil.copy2(MIGRATION, revision / MIGRATION.name)
    items = load(ROOT / 'Payload/Items.json')
    glyphs = {g['item']: g for g in GLYPHS}
    for item in items:
        if int(item['entry']) in glyphs:
            g = glyphs[int(item['entry'])]
            item['displayid'] = DISPLAY[g['character_class']][0 if g['major'] else 1]
    save(ROOT / 'Payload/Items.json', items)
    for name in NAMES:
        raw = (ROOT / 'Before/dbc' / (name + '.dbc')).read_bytes()
        (ROOT / 'Payload/dbc' / (name + '.dbc')).write_bytes(patch(name, raw, items))
    manifest = load(ROOT / 'Manifest.json')
    sql = migration_sql(items, manifest['vendors'], manifest['conditions'], manifest['bindings'])
    MIGRATION.write_text(sql, encoding='utf-8', newline='\n')
    manifest.update(glyphs=GLYPHS, helpers=HELPERS, migration_sha256=sha(sql.encode()))
    save(ROOT / 'Manifest.json', manifest)
    publisher = module('outland_refresh_leases', 'apps/world-discoveries/deploy.py')
    plan = dict(archives=[], files=[], revision=str(revision))

    def stage(label, name, raw, target, archive=False):
        candidate = revision / 'Candidates' / label / (name + '.dbc')
        backup = revision / 'Preimages' / label / (name + '.dbc')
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
            with Archive(target) as archive:
                entries = [stage(label, name, archive.read('DBFilesClient\\' + name + '.dbc'), target, True)
                           for name in NAMES]
            plan['archives'].append(dict(key=label, target=str(target), entries=entries,
                stamp=[target.stat().st_size, target.stat().st_mtime_ns]))
        for label, server in SERVERS.items():
            for name in NAMES:
                target = server / 'Data/dbc' / (name + '.dbc')
                plan['files'].append(stage(label + '_server', name, target.read_bytes(), target))
        for index, relative in enumerate(('WoW Spell Editor/DBC_335_wotlk/Spell.dbc', 'Export/Spell.dbc')):
            target = EDITOR / relative
            plan['files'].append(stage('editor_' + str(index), 'Spell', target.read_bytes(), target))
    save(ROOT / 'Plan.json', plan)
    print('Staged revised data and per-destination merges; all prior plans retained', revision, flush=True)


if __name__ == '__main__':
    main()
