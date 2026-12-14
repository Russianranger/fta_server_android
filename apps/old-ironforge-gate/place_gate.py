"""Place the replacement once, using the embedded door's measured native pivot and heading."""
import argparse
import math
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'apps/lightforged-warframe'))
import class_native_validation as base


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    from common import load, save
    original = next(row for row in load(args.root / 'Passage_Proof.json') if row['spawn_id'] == 56686)
    x, y, z = original['world_position']
    heading = original['native_gameobject_orientation_radians']
    existing = base.query('SELECT * FROM gameobject WHERE id=900950;')
    assert not existing, 'Replacement already exists; inspect it rather than placing a duplicate'
    report = dict(passed=False, tests=[], cleanup=[], mode_name='Old_Ironforge_Placement',
        original_position=[x, y, z], original_heading=heading, original_scale=original['scale'])
    base.ROOT, base.REPORT = args.root, report
    with base.fixture(1, 1, 'Ironfgate') as (client, player, _):
        client.select(player)
        client.command('.modify phase 1')
        client.command(f'.go xyz {x:.9f} {y:.9f} {z:.9f} 0 {heading:.10f}')
        client.command('.gobject add 900950')
        rows = base.query('SELECT * FROM gameobject WHERE id=900950;')
        assert len(rows) == 1, rows
        row = rows[0]
        assert int(row['map']) == 0 and int(row['phaseMask']) == int(row['spawnMask']) == 1
        precise = base.query('SELECT CAST(position_x AS DOUBLE) AS x,CAST(position_y AS DOUBLE) AS y,'
            'CAST(position_z AS DOUBLE) AS z,CAST(orientation AS DOUBLE) AS o,'
            'CAST(rotation0 AS DOUBLE) AS qx,CAST(rotation1 AS DOUBLE) AS qy,'
            'CAST(rotation2 AS DOUBLE) AS qz,CAST(rotation3 AS DOUBLE) AS qw '
            f"FROM gameobject WHERE guid={int(row['guid'])} AND id=900950;")[0]
        assert all(abs(float(precise[k]) - expected) < 1e-5 for k, expected in zip(('x', 'y', 'z'), (x, y, z)))
        assert abs(float(precise['o']) - heading) < 1e-6
        assert abs(float(precise['qx'])) < 1e-7 and abs(float(precise['qy'])) < 1e-7
        assert abs(float(precise['qz']) - math.sin(heading / 2)) < 1e-6
        assert abs(float(precise['qw']) - math.cos(heading / 2)) < 1e-6
        scale = base.query('SELECT CAST(size AS DOUBLE) AS size FROM gameobject_template WHERE entry=900950;')[0]
        assert abs(float(scale['size']) - original['scale']) < 1e-7
        report.update(passed=True, spawn_guid=int(row['guid']), database_row=row, precise_values=precise,
                      phase=1, map=0, scale=float(scale['size']), native_creation_command_succeeded=True)
    assert report['cleanup'] and all(row['complete'] for row in report['cleanup'])
    remaining = base.query(f"SELECT guid FROM gameobject WHERE guid={report['spawn_guid']} AND id=900950;")
    assert len(remaining) == 1
    report['disposable_character_cleaned_up'] = True
    save(args.root / 'Reports/Placement.json', report)
    print('Placed permanent Old Ironforge gate:', report['spawn_guid'],
          'at exact native pivot and heading.', flush=True)


if __name__ == '__main__':
    main()
