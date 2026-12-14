"""Verify glyph-modified charge recovery through the server's native SCC1 snapshots."""
from pathlib import Path
import argparse
import struct
import sys
import time
import traceback

REPO = Path(__file__).resolve().parents[2]
ROOT = Path(r'G:\Codex_Workspace\DeploymentArtifacts\Glyph_Charge_Tooltips_20261017')
sys.path.insert(0, str(REPO / 'apps/glyph-mage-repairs'))
from glyph_common import module, query, save

native = module('charge_glyph_native_helpers', 'apps/glyph-mage-repairs/native_check.py')
base = native.base


class ChargeClient(native.GlyphClient):
    def __init__(self, key):
        super().__init__(key)
        self.charge_states = []

    def receive(self):
        opcode, body = super().receive()
        # GM test accounts receive the GM chat opcode even for their addon whispers.
        marker = body.find(b'SCC1\tP\t') if opcode in (0x96, 0x3B3) else -1
        if marker >= 0:
            text = body[marker:].split(b'\0', 1)[0].decode('ascii')
            _, _, spell, maximum, count, gcd, pending = text.split('\t')
            recoveries = [] if pending == '0' else [tuple(map(int, pair.split(':'))) for pair in pending.split(',')]
            self.charge_states.append(dict(spell=int(spell), maximum=int(maximum), available=int(count),
                                           gcd=int(gcd), recoveries=recoveries, message=text))
        return opcode, body


def measure(client, target, spell, members, expected, maximum, report):
    start = len(client.charge_states)
    client.cast_unit(spell, target)
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        states = {row['spell']: row for row in client.charge_states[start:]}
        if all(member in states and len(states[member]['recoveries']) == len(expected) for member in members):
            break
        client.poll(.2)
    else:
        raise AssertionError(('No spent-charge snapshots', spell, client.cast_results[-5:], states))
    for member in members:
        row = states[member]
        assert row['maximum'] == maximum and row['available'] == maximum - len(expected), row
        assert sorted(duration for _, duration in row['recoveries']) == sorted(expected), row
    report['tests'].append(dict(cast=spell, expected_recovery_ms=expected, snapshots=list(states.values())))
    save(ROOT / ('Reports/Native_' + report['mode_name'] + '_Progress.json'), report)
    print('PASS:', spell, 'recovery durations', expected, 'shared members', members, flush=True)


def setup_glyphs(client, guid, pool, owned, active):
    client.command_on(guid, '.cooldown ' + str(pool))
    for glyph in owned:
        client.command_on(guid, '.unaura ' + str(glyph))
    for glyph in active:
        client.command_on(guid, '.aura ' + str(glyph))


def hunter(report):
    with base.fixture(4, 3, 'Glypharrows') as (client, guid, spawn):
        target = spawn(31146, x=-9495)
        for command in ('.learn 19434', '.learn 2643', '.learn 264', '.maxskill', '.cheat power on',
                        '.cheat casttime on', '.additem 2504', '.additem 2512 200', '.save'):
            client.command_on(guid, command)
        bow = query('SELECT c.slot FROM acore_characters.character_inventory c '
                    'JOIN acore_characters.item_instance i ON i.guid=c.item '
                    f'WHERE c.guid={guid} AND c.bag=0 AND i.itemEntry=2504 ORDER BY c.item DESC LIMIT 1')[0]
        if int(bow['slot']) >= 19:
            client.send(0x10A, bytes([255, int(bow['slot'])]))
            client.poll(.5)
        client.send(0x268, struct.pack('<I', 2512))
        client.poll(.4)
        cases = [((), 19434, 10000), ((), 2643, 10000), ((56824,), 19434, 8000),
                 ((56824,), 2643, 10000), ((56836,), 19434, 10000), ((56836,), 2643, 9000)]
        for active, spell, duration in cases:
            setup_glyphs(client, guid, 19434, (56824, 56836), active)
            measure(client, target, spell, (19434, 2643), [duration], 2, report)
        setup_glyphs(client, guid, 19434, (56824, 56836), (56824, 56836))
        measure(client, target, 19434, (19434, 2643), [8000], 2, report)
        client.poll(1.5)
        measure(client, target, 2643, (19434, 2643), [8000, 9000], 2, report)


def shaman(report):
    with base.fixture(6, 7, 'Glyphcharges') as (client, guid, spawn):
        for command in ('.learn 16166', '.learn 16188', '.cheat power on'):
            client.command_on(guid, command)
        cases = [((), 16166, 180000), ((), 16188, 120000),
                 ((55452,), 16166, 150000), ((55452,), 16188, 120000)]
        for active, spell, duration in cases:
            setup_glyphs(client, guid, 16166, (55452,), active)
            for aura in (16166, 16188, 64701):
                client.command_on(guid, '.unaura ' + str(aura))
            measure(client, guid, spell, (16166, 16188), [duration], 3, report)
        setup_glyphs(client, guid, 16166, (55452,), (55452,))
        for aura in (16166, 16188, 64701):
            client.command_on(guid, '.unaura ' + str(aura))
        measure(client, guid, 16166, (16166, 16188), [150000], 3, report)
        client.poll(1.5)
        measure(client, guid, 16188, (16166, 16188), [150000, 120000], 3, report)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('hunter', 'shaman'))
    mode = parser.parse_args().mode
    report = dict(passed=False, tests=[], cleanup=[], mode_name='Glyph_charge_' + mode,
                  mode='Actual build-12340 casts and authoritative addon snapshots; disposable character')
    base.ROOT, base.REPORT, base.ClassClient = ROOT, report, ChargeClient
    try:
        globals()[mode](report)
        report['passed'] = True
    except BaseException:
        report['error'] = traceback.format_exc()
        raise
    finally:
        report['cleanup_complete'] = bool(report['cleanup']) and all(row['complete'] for row in report['cleanup'])
        save(ROOT / ('Reports/Native_' + mode + '.json'), report)
    assert report['passed'] and report['cleanup_complete']
    print('PASS: native recovery and fixture cleanup:', mode, flush=True)


if __name__ == '__main__':
    main()
