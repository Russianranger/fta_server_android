"""Verify live VMAP line of sight and native Detour paths across the prison entrance."""
import argparse
import json
from pathlib import Path
import re
import sys
import traceback

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'apps/lightforged-warframe'))
import class_native_validation as base


def command(client, text):
    start = len(client.packets)
    client.command(text)
    return '\n'.join(body.decode('utf-8', errors='replace') for opcode, body in client.packets[start:]
        if opcode == 0x96)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    proof = json.loads((root / 'Reports/Passage_Proof.json').read_text())
    # Query opposite sides of the validated corridor at the paved doorstep's reference height.
    ray = next(row for row in proof['checks'] if row['height'] == 1 and row['lateral_offset'] == 0)
    start, end = list(ray['start']), list(ray['end'])
    start[2] = end[2] = 85.85
    report = dict(passed=False, mode_name='Stormwind_Prison', tests=[], cleanup=[],
        mode='Native build-12340 protocol; disposable private-phase character and temporary creature',
        rendered_client_verified=False, live_player_passage_verified=False)
    base.ROOT, base.REPORT = root, report
    try:
        for index, (source, target) in enumerate(((start, end), (end, start))):
            with base.fixture(1, 1, 'Canaltest') as (client, guid, spawn):
                dummy = spawn(31146, *target)
                client.command('.go xyz ' + ' '.join(map(str, source)) + ' 0')
                client.select(dummy)
                los = command(client, '.debug los')
                assert 'VMAP LoS: clear' in los and 'GObj LoS: clear' in los, los
                smooth = command(client, '.mmap path')
                straight = command(client, '.mmap path ray')
                for text in (smooth, straight):
                    result = re.search(r'Result: true - Length: (\d+) - Type: (\d+)', text)
                    assert result and int(result[1]) >= 2 and int(result[2]) == 1, text
                report['tests'].append(dict(direction=index, source=source, target=target,
                    native_los=los, native_smooth_path=smooth, native_raycast_path=straight, passed=True))
        report['passed'] = True
    except BaseException:
        report['error'] = traceback.format_exc()
        raise
    finally:
        report['cleanup_complete'] = bool(report['cleanup']) and all(row['complete'] for row in report['cleanup'])
        base.save(root / 'Reports/Native_Passage.json', report)
    assert report['passed'] and report['cleanup_complete']
    print('PASS: live line of sight and normal Detour paths in both directions; fixtures cleaned up.', flush=True)


if __name__ == '__main__':
    main()
