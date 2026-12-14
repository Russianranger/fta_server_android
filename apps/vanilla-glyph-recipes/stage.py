"""Snapshot rollback files and stage a merge into a copy of the existing patch-ZC."""
from datetime import datetime
import json
import shutil
from common import CLIENT, SERVER, WORK, sha
from archive import Archive


def main():
    out = WORK / 'output'
    manifest = json.loads((out / 'manifest.json').read_text())
    assert (out / 'verification.json').exists()
    backup = SERVER / 'backups/deployments' / (datetime.now().strftime('%Y%m%d-%H%M%S') + '-vanilla-glyph-recipes')
    backup.mkdir(parents=True)
    for filename, digest in manifest['baseline_hashes'].items():
        source = SERVER / 'Data/dbc' / filename
        assert sha(source.read_bytes()) == digest, 'Live DBC changed since audit'
        shutil.copy2(source, backup / filename)
    patch = CLIENT / 'Data/patch-ZC.mpq'
    shutil.copy2(patch, backup / patch.name)
    staged = WORK / 'patch-ZC.staged.mpq'
    shutil.copy2(patch, staged)
    with Archive(patch) as archive:
        before = archive.inventory()
    with Archive(staged, writable=True) as archive:
        for filename in manifest['output_hashes']:
            archive.add('DBFilesClient\\' + filename, out / 'DBC' / filename)
    with Archive(staged) as archive:
        after = archive.inventory()
        for filename, digest in manifest['output_hashes'].items():
            assert sha(archive.read('DBFilesClient\\' + filename)) == digest
    allowed = {'dbfilesclient\\spell.dbc:0', 'dbfilesclient\\skilllineability.dbc:0',
               '(listfile):0', '(attributes):0'}
    assert set(before) <= set(after)
    for key, value in before.items():
        if key not in allowed:
            assert after[key] == value, key
    assert set(after) - set(before) <= allowed
    shutil.copy2(out / 'rollback.sql', backup / 'rollback.sql')
    result = dict(backup=str(backup), patch_before_sha256=sha(patch.read_bytes()),
                  staged_sha256=sha(staged.read_bytes()), preserved_members=len(before),
                  total_members=len(after), allowed_changed_members=sorted(allowed))
    (WORK / 'stage.json').write_text(json.dumps(result, indent=2) + '\n')
    (backup / 'archive-members-before.json').write_text(json.dumps(before, indent=2) + '\n')
    (WORK / 'archive-members-after.json').write_text(json.dumps(after, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
