"""Prepare the Shaman targeting, icon and cooldown correction from each current deployment."""
from pathlib import Path
import importlib.util
import json
import sys

spec = importlib.util.spec_from_file_location('shaman_data', Path(__file__).with_name('prepare.py'))
data = importlib.util.module_from_spec(spec)
spec.loader.exec_module(data)
ROOT = data.PACKAGE / 'Corrections'
EVIDENCE = Path(r'G:\Codex_Workspace\DeploymentArtifacts\ShamanCorrections_20261009')
SQL = data.REPO / 'data/sql/updates/pending_db_world/rev_20261009130000_shaman_corrections_zz_custom.sql'
OWNED = set(data.EARTHQUAKES) | {data.KNOCKDOWN} | set(data.NOVAS)
SOURCE = ('src/server/scripts/Spells/spell_shaman.cpp', 'src/server/game/AI/NpcBots/bot_shaman_ai.cpp',
          'src/server/game/Spells/Spell.cpp', 'src/server/game/Entities/Player/Player.cpp')
ADDON = Path(r'F:\Desktop\Dinklepack\Source\WarcraftXL\scripts\wxl-control-panel\addon\WarcraftXLControl\SpellTooltips.lua')


def changes(dbc):
    for identity in data.EARTHQUAKES:
        data.change(dbc, identity, {'SpellIconID': 25365,
            'Description_Lang[0]': 'You cause the earth at the target location to tremble and break, '
                'dealing $s1 Physical damage every 1 sec to enemies within 8 yards, '
                'with a 10% chance to knock them down. Lasts 10 sec.'})
    data.change(dbc, data.KNOCKDOWN, {'ImplicitTargetA[0]': 6, 'ImplicitTargetB[0]': 0,
        'Targets': 2, 'RangeIndex': 6, 'EffectMechanic[0]': 12,
        'Attributes': dbc.rows[data.KNOCKDOWN]['Attributes'] & ~0x00100000})
    for identity in data.NOVAS:
        # Restore the original shared Fire Nova category, with its new 15-second duration.
        data.change(dbc, identity, {'Category': 35, 'RecoveryTime': 0, 'CategoryRecoveryTime': 15000})


def prepare():
    rows, cache = [], {}
    with data.lease('client-archive-write.lock'), data.lease('server-dbc-write.lock'):
        for side, roots in [('client', data.CLIENTS), ('server', data.SERVERS)]:
            for root in roots:
                source = root / ('Data/Patch-I.mpq' if side == 'client' else 'Data/dbc/Spell.dbc')
                if side == 'client':
                    with data.Archive(source) as archive:
                        original = archive.read(r'DBFilesClient\Spell.dbc')
                        icons = data.DBC('SpellIcon', archive.read(r'DBFilesClient\SpellIcon.dbc'))
                        assert icons.rows[25365]['TextureFilename'].lower().endswith('spell_shaman_earthquake')
                        assert archive.has(r'Interface\Icons\spell_shaman_earthquake.blp')
                else:
                    original = source.read_bytes()
                before = data.sha(original)
                if before not in cache:
                    dbc = data.DBC('Spell', original)
                    changes(dbc)
                    assert all(dbc.records[i] == record for i, record in dbc.original_records.items()
                               if i not in OWNED)
                    encoded = dbc.encode()
                    parsed = data.DBC('Spell', encoded)
                    after = data.sha(encoded)
                    target = ROOT / 'DBC' / ('Spell_' + after[:12] + '.dbc')
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(encoded)
                    cache[before] = (target, after, {
                        'unrelated_records_byte_exact': True,
                        'preimage_owned_records': {str(i): dbc.original_records[i].hex() for i in OWNED},
                        'owned_rows': {str(i): parsed.rows[i] for i in OWNED}})
                target, after, proof = cache[before]
                rows.append(dict(side=side, root=str(root), table='Spell', path=str(target),
                    preimage=str(source), preimage_sha256=before, sha256=after, proof=proof))
    server = next(r for r in rows if r['side'] == 'server')
    dbc = data.DBC('Spell', Path(server['path']).read_bytes())
    columns = [r['Field'] for r in data.query('SHOW COLUMNS FROM spell_dbc')]
    records = [{col: dbc.rows[i][field[0]] for col, field in zip(columns, dbc.fields)} for i in sorted(OWNED)]
    ids = ', '.join(str(i) for i in sorted(OWNED))
    sql = ('-- Shaman spell corrections. No talent reset or character changes.\n'
           '-- Spell fields are serialized in native physical order.\n'
           'DELETE FROM `spell_dbc` WHERE `Id` IN (' + ids + ');\n' + data.insert('spell_dbc', columns, records))
    SQL.write_text(sql, encoding='utf-8', newline='\n')
    data.save(ROOT / 'Prepared.json', dict(rows=rows, sql=dict(path=str(SQL), sha256=data.sha(SQL.read_bytes())),
        full_mpq_backups=0, gameplay_verified=False))
    print(json.dumps(dict(dbc_targets=len(rows), distinct_payloads=len(cache), sql=str(SQL))))


if __name__ == '__main__':
    prepare()
