"""Verify the installed repairs and synchronize their scoped maintenance source files."""
from pathlib import Path
import shutil
import subprocess

from glyph_common import (Archive, REPO, ROOT, SERVERS, SOURCES, digest, load, module, patch,
                          query, save, sha, spell_rows)


def main():
    installed = load(ROOT / 'Reports/Installed.json')
    assert installed['installed'] and installed['runtime_ready']
    mage = load(ROOT / 'Reports/Native_Mage_after.json')
    envenom = load(ROOT / 'Reports/Native_Envenom.json')
    for native in (mage, envenom):
        assert native['passed'] and native['cleanup_complete']
    assert not envenom['glyph_preserves_poison'] and envenom['master_poisoner_preserves_poison']
    assert not query("SELECT id FROM acore_auth.account WHERE username IN "
                     "('CLASSFIX420261012','CLASSFIX820261012')")
    assert not query('SELECT ID FROM spell_dbc WHERE ID IN (56368,56369,64199)')
    app_directory = 'apps/glyph-mage-repairs/'
    for entry in installed['files']:
        if app_directory not in entry['target'].replace('\\', '/'):
            assert digest(entry['target']) == entry['after'], entry['target']
    for entry in installed['protected']:
        assert digest(entry['path']) == entry['sha256'], entry['path']
    for entry in load(installed['build']['inputs'])['files']:
        assert digest(entry['path']) == entry['sha256'], entry['path']

    def data(raw, before):
        assert patch(raw)[1]['changes'] == []
        rows, original = spell_rows(raw), spell_rows(before)
        assert rows[64199][1] == original[64199][1], 'Envenom changed'

    plan = load(ROOT / 'Plan.json')
    for row in installed['archives']:
        with Archive(row['target']) as archive:
            for entry in row['entries']:
                raw = archive.read(entry['member'])
                assert sha(raw) == entry['after']
                data(raw, Path(entry['backup']).read_bytes())
    for row in plan['files']:
        assert digest(row['target']) == row['after']
        if 'unowned_bytes_exact' in row['proof']:
            data(Path(row['target']).read_bytes(), Path(row['backup']).read_bytes())
    for root in SERVERS.values():
        for relative in SOURCES:
            assert digest(root / 'Source/AzerothCore' / relative) == digest(REPO / relative)
    for source in (REPO / app_directory).glob('*.py'):
        compile(source.read_bytes(), str(source), 'exec')
    subprocess.run(['git', 'diff', '--check'], cwd=REPO, check=True)

    publisher = module('mage_glyph_finish_leases', 'apps/world-discoveries/deploy.py')
    previous = {entry['target']: entry['after'] for entry in installed['files']}
    sync_report = ROOT / 'Reports/Source_Sync.json'
    if sync_report.exists():
        previous.update({entry['target']: entry['after'] for entry in load(sync_report)})
    synced = []
    with publisher.lease('server-publish'), publisher.lease('server-publish.lock'):
        for root in SERVERS.values():
            for source in sorted((REPO / app_directory).iterdir()):
                if not source.is_file():
                    continue
                target = root / 'Source/AzerothCore' / source.relative_to(REPO)
                expected = digest(source)
                if target.exists():
                    assert digest(target) in (previous.get(str(target)), expected), ('Mirror drift', target)
                else:
                    assert str(target) not in previous, target
                shutil.copy2(source, target)
                assert digest(target) == expected
                synced.append(dict(target=str(target), after=expected))
    save(sync_report, synced)
    fire = [t for t in mage['tests'] if t.get('test') == 'Fire Blast']
    means = {(t['glyph'], t['control']): t['mean'] for t in fire}
    ratios = {str(control): means[True, control] / means[False, control] for control in (0, 5211, 1776)}
    report = dict(passed=True, installed=str(ROOT / 'Reports/Installed.json'),
                  native_mage=str(ROOT / 'Reports/Native_Mage_after.json'),
                  native_envenom=str(ROOT / 'Reports/Native_Envenom.json'),
                  glyph_envenom_works=False, master_poisoner_works=True, fire_blast_ratios=ratios,
                  protected_exact=len(installed['protected']),
                  unrelated_archive_blocks=sum(r['preserved_blocks'] for r in installed['archives']),
                  source_mirror_files=len(synced), source_sync=str(sync_report),
                  no_new_glyphs=True, no_sql_changes=True, rendered_client_tested=False)
    save(ROOT / 'Reports/Final.json', report)
    print('PASS: installed data/build, native combat, fixture cleanup and source mirrors verified', flush=True)
    print('Fire Blast glyph ratios:', ratios, flush=True)


if __name__ == '__main__':
    main()
