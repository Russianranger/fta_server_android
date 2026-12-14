"""Save narrow rollback preimages and stage each maintained Spell.dbc independently."""
import shutil
import subprocess

from glyph_common import (Archive, CLIENTS, EDITOR, OWNED, REPO, ROOT, SERVERS, SOURCES,
                          digest, merge_editor, module, patch, query, save, sha)


def main():
    assert not (ROOT / 'Plan.json').exists(), 'Keep the existing staged release; inspect it before refreshing'
    ROOT.mkdir(parents=True, exist_ok=True)
    for relative in SOURCES:
        target = ROOT / 'Before/Source' / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            shutil.copy2(REPO / relative, target)
            assert digest(target) == digest(REPO / relative)
    overrides = query('SELECT * FROM spell_dbc WHERE ID IN (56368,56369,64199)')
    assert not overrides, 'Review pre-existing SQL overrides before changing native definitions'
    save(ROOT / 'Before/Overrides.json', overrides)
    if not (ROOT / 'Before/Head.json').exists():
        save(ROOT / 'Before/Head.json', dict(head=subprocess.check_output(
            ['git', 'rev-parse', 'HEAD'], cwd=REPO, text=True).strip()))
    plan = dict(archives=[], files=[], source_files=[str(p) for p in SOURCES], owned=OWNED)
    delivery = module('glyph_shared_archive_delivery', 'apps/world-discoveries/deploy.py')
    with delivery.lease('client-archive-write.lock'), delivery.lease('server-dbc-write.lock'):
        for label, root in CLIENTS.items():
            target, member = root / 'Data/Patch-I.mpq', 'DBFilesClient\\Spell.dbc'
            with Archive(target) as archive:
                raw = archive.read(member)
            after, proof = patch(raw)
            assert len(proof['changes']) == 2, ('Already changed client; inspect baseline', label)
            before = ROOT / 'Rollback/Archives' / label / 'Spell.dbc'
            staged = ROOT / 'Payload/Archives' / label / 'Spell.dbc'
            before.parent.mkdir(parents=True, exist_ok=True)
            staged.parent.mkdir(parents=True, exist_ok=True)
            before.write_bytes(raw)
            staged.write_bytes(after)
            plan['archives'].append(dict(key=label, target=str(target),
                stamp=[target.stat().st_size, target.stat().st_mtime_ns],
                entries=[dict(member=member, path=str(staged), backup=str(before),
                              before=sha(raw), after=sha(after), proof=proof)]))

        canonical = patch((SERVERS['dinklepack'] / 'Data/dbc/Spell.dbc').read_bytes())[0]

        def file(label, target, editor=False):
            raw = target.read_bytes()
            after, proof = merge_editor(raw, canonical) if editor else patch(raw)
            before = ROOT / 'Rollback/Files' / label / 'Spell.dbc'
            staged = ROOT / 'Payload/Files' / label / 'Spell.dbc'
            before.parent.mkdir(parents=True, exist_ok=True)
            staged.parent.mkdir(parents=True, exist_ok=True)
            before.write_bytes(raw)
            staged.write_bytes(after)
            plan['files'].append(dict(target=str(target), backup=str(before), staged=str(staged),
                                      before=sha(raw), after=sha(after), proof=proof))

        for label, root in SERVERS.items():
            file(label, root / 'Data/dbc/Spell.dbc')
        for index, directory in enumerate((EDITOR / 'WoW Spell Editor/DBC_335_wotlk',
                                          EDITOR / 'Export', EDITOR / 'WoW Spell Editor/Export')):
            target = directory / 'Spell.dbc'
            if target.exists():
                file('editor_' + str(index), target, editor=True)
    save(ROOT / 'Plan.json', plan)
    print('Prepared', len(plan['archives']), 'client members and', len(plan['files']),
          'loose DBCs. No deployment or SQL change.')


if __name__ == '__main__':
    main()
