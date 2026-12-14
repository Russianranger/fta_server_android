"""Deploy the validated DBC/MPQ payload and trainer migration while the game is stopped."""
import json
import os
from pathlib import Path
import shutil
import subprocess
from common import CLIENT, SERVER, WORK, query, sha
from build import SQL_NAME
from archive import Archive


def main():
    out = WORK / 'output'
    manifest = json.loads((out / 'manifest.json').read_text())
    stage = json.loads((WORK / 'stage.json').read_text())
    backup = Path(stage['backup'])
    result = subprocess.run(['powershell', '-NoProfile', '-Command',
        "@(Get-Process worldserver,Wow,WarcraftXLHost -ErrorAction SilentlyContinue).Count"],
        text=True, capture_output=True, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
    assert result.stdout.strip() == '0', 'Close WoW, WarcraftXLHost and worldserver before deploying'
    for filename, digest in manifest['baseline_hashes'].items():
        assert sha((SERVER / 'Data/dbc' / filename).read_bytes()) == digest
    patch = CLIENT / 'Data/patch-ZC.mpq'
    staged = WORK / 'patch-ZC.staged.mpq'
    assert sha(patch.read_bytes()) == stage['patch_before_sha256']
    assert sha(staged.read_bytes()) == stage['staged_sha256']
    assert not query('SELECT * FROM trainer_spell WHERE SpellId BETWEEN 210001 AND 210349')
    assert not query('SELECT ID FROM spell_dbc WHERE ID BETWEEN 210001 AND 210349')
    before = query('SELECT * FROM trainer_spell ORDER BY TrainerId,SpellId')
    (backup / 'trainer_spell-before.json').write_text(json.dumps(before, indent=2) + '\n')
    for filename in ['Server.log', 'Errors.log']:
        source = SERVER / 'Logs' / filename
        if source.exists():
            shutil.copy2(source, backup / filename)
    mirror = SERVER / 'Data/data/sql/updates/pending_db_world' / SQL_NAME
    assert not mirror.exists(), 'Migration already exists in deployment mirror'
    try:
        for filename in manifest['output_hashes']:
            destination = SERVER / 'Data/dbc' / filename
            temporary = destination.with_suffix('.dbc.glyph-stage')
            shutil.copy2(out / 'DBC' / filename, temporary)
            os.replace(temporary, destination)
        temporary = CLIENT / 'Data/patch-ZC.mpq.glyph-stage'
        shutil.copy2(staged, temporary)
        os.replace(temporary, patch)
        query('START TRANSACTION;\n' + (out / SQL_NAME).read_text() + '\nCOMMIT;', xml=False)
        after = query('SELECT * FROM trainer_spell ORDER BY TrainerId,SpellId')
        added = [r for r in after if 210001 <= int(r['SpellId']) <= 210349]
        assert len(added) == 1047
        assert [r for r in after if not 210001 <= int(r['SpellId']) <= 210349] == before
        assert sorted(tuple(int(v) for v in r.values()) for r in added) == sorted(
            tuple(r) for r in manifest['trainer_rows'])
        for filename, digest in manifest['output_hashes'].items():
            assert sha((SERVER / 'Data/dbc' / filename).read_bytes()) == digest
        with Archive(patch) as archive:
            for filename, digest in manifest['output_hashes'].items():
                assert sha(archive.read('DBFilesClient\\' + filename)) == digest
        assert sha(patch.read_bytes()) == stage['staged_sha256']
    except Exception:
        query((out / 'rollback.sql').read_text(), xml=False)
        for filename in manifest['baseline_hashes']:
            shutil.copy2(backup / filename, SERVER / 'Data/dbc' / filename)
        shutil.copy2(backup / patch.name, patch)
        raise
    shutil.copy2(out / SQL_NAME, mirror)
    report = dict(deployed=True, trainer_rows=1047, glyphs=349, backup=str(backup),
                  client_patch=str(patch), server_dbc=str(SERVER / 'Data/dbc'),
                  sql_mirror=str(mirror), dbc_sha256=manifest['output_hashes'],
                  client_patch_sha256=stage['staged_sha256'], gameplay_verified=False)
    (WORK / 'deployment.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    raise SystemExit('Superseded: use correct.py deploy with the validated correction payload.')
