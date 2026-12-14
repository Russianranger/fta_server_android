"""Test the confirmed gate live and prove that the earlier wrong gate is closed again."""
import argparse
from pathlib import Path
import re
import sys
import traceback

import prepare_vault as asset
sys.path.insert(0, str(asset.REPO / 'apps/lightforged-warframe'))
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
    proof = asset.load(root / 'Reports/Passage_Proof.json')
    start, end = proof['start'], proof['end']
    report = dict(passed=False, mode_name='Stormwind_Vault', tests=[], cleanup=[],
        correct_gate_confirmed_by_user=True, rendered_game_client_verified=False,
        earlier_wrong_entrance_restored_and_blocked=False)
    base.ROOT, base.REPORT = root, report
    try:
        for direction, (source, target) in enumerate(((start, end), (end, start))):
            with base.fixture(1, 1, 'Vaulttest') as (client, guid, spawn):
                dummy = spawn(31146, *target)
                client.command('.go xyz ' + ' '.join(map(str, source)) + ' 0')
                client.select(dummy)
                los = command(client, '.debug los')
                assert 'VMAP LoS: clear' in los and 'GObj LoS: clear' in los, los
                smooth, raycast = command(client, '.mmap path'), command(client, '.mmap path ray')
                for text in (smooth, raycast):
                    match = re.search(r'Result: true - Length: (\d+) - Type: (\d+)', text)
                    assert match and int(match[1]) >= 2 and int(match[2]) == 1, text
                report['tests'].append(dict(direction=direction, source=source, target=target,
                    los=los, smooth=smooth, raycast=raycast, passed=True))
        wrong = proof['earlier_wrong_entrance_test']
        with base.fixture(1, 1, 'Oldgatetest') as (client, guid, spawn):
            dummy = spawn(31146, *wrong['end'])
            client.command('.go xyz ' + ' '.join(map(str, wrong['start'])) + ' 0')
            client.select(dummy)
            los = command(client, '.debug los')
            assert 'VMAP LoS: obstructed' in los, los
            report['tests'].append(dict(test='Earlier wrong gate restored', los=los, passed=True))
            report['earlier_wrong_entrance_restored_and_blocked'] = True
        report['passed'] = True
    except BaseException:
        report['error'] = traceback.format_exc()
        raise
    finally:
        report['cleanup_complete'] = bool(report['cleanup']) and all(row['complete'] for row in report['cleanup'])
        base.save(root / 'Reports/Native_Passage.json', report)
    assert report['passed'] and report['cleanup_complete']
    print('PASS: pictured gate open both ways; earlier wrong gate blocked again; fixtures cleaned up.')


if __name__ == '__main__':
    main()
