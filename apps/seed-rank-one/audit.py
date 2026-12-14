"""Read current Seed data and references without changing game data."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'apps/vanilla-glyph-recipes'))
from common import CLIENT, SERVER, DBC, query
from archive import Archive

RETIRED = {601345, 601346, 601416, 601417}
CAST = [601347, 601348, 601349, 601350, 601351, 27243, 47835, 47836]
DAMAGE = [601418, 601419, 601420, 601421, 601422, 27285, 47833, 47834]

if __name__ == '__main__':
    for label in ('server', 'client'):
        with Archive(CLIENT / 'Data/Patch-I.mpq') as archive:
            for name in ('Spell', 'SkillLineAbility'):
                data = ((SERVER / ('Data/dbc/' + name + '.dbc')).read_bytes() if label == 'server'
                        else archive.read('DBFilesClient\\' + name + '.dbc'))
                dbc = DBC(data)
                print(label, name, 'references', [(i, [(n, x) for n, x in enumerate(r) if x in RETIRED])
                    for i, r in dbc.rows.items() if any(x in RETIRED for x in r)])
                if name == 'Spell':
                    print('ranks', [(i, dbc.string(dbc.rows[i][153]), dbc.rows[i][38:40])
                                    for i in CAST + DAMAGE])
    cols = query("SELECT TABLE_NAME,COLUMN_NAME FROM information_schema.COLUMNS "
                 "WHERE TABLE_SCHEMA=DATABASE() AND DATA_TYPE IN ('int','mediumint','bigint') "
                 "AND (TABLE_NAME LIKE 'spell%' OR TABLE_NAME LIKE '%trainer%' "
                 "OR TABLE_NAME LIKE 'playercreateinfo%' OR TABLE_NAME IN "
                 "('conditions','smart_scripts','disables','npc_trainer','item_template','quest_template'))")
    groups = {}
    for c in cols:
        groups.setdefault(c['TABLE_NAME'], []).append(c['COLUMN_NAME'])
    values = ','.join(map(str, sorted(RETIRED | {-i for i in RETIRED})))
    for table, columns in groups.items():
        rows = query('SELECT * FROM `' + table + '` WHERE ' + ' OR '.join(
            '`' + c + '` IN (' + values + ')' for c in columns))
        if rows:
            print(table, json.dumps(rows))
