"""Use real combo points, poison stacks and native combat packets to verify Envenom."""
import argparse
import traceback

from delivery import ROOT, module, save

native = module('envenom_native_combat', 'apps/glyph-mage-repairs/native_check.py')
base = native.base


def envenom(report, fixed):
    with base.fixture(1, 4, 'Glyphvenom') as (client, guid, spawn):
        target = spawn(31146, x=-9514)
        for command in ('.learn 32645', '.learn 2818', '.learn 1752', '.maxskill',
                        '.cheat power on', '.cheat cooldown on'):
            client.command_on(guid, command)
        # The first four cases isolate the glyph and Master Poisoner. Later cases exercise dose limits/ranks.
        cases = [(False, False, 5, 5, 32645), (True, False, 5, 5, 32645),
                 (False, True, 5, 5, 32645), (True, True, 5, 5, 32645)]
        if fixed:
            cases += [(False, False, 1, 5, 32645), (True, False, 1, 5, 32645),
                      (False, False, 5, 3, 57993), (True, False, 5, 3, 57993)]
        for glyph, talent, points, stacks, spell in cases:
            client.command_on(guid, '.learn ' + str(spell))
            for aura in (64199, 58410):
                client.command_on(guid, '.unaura ' + str(aura))
            if glyph:
                client.command_on(guid, '.aura 64199')
            if talent:
                client.command_on(guid, '.aura 58410')
            # Passive glyph/talent auras are absent from visible aura packets; inspect the server's aura list.
            packet_start = len(client.packets)
            client.command_on(guid, '.list auras')
            aura_lines = [body for opcode, body in client.packets[packet_start:] if opcode == 0x96]
            assert any(b'|Hspell:64199|h' in line for line in aura_lines) == glyph
            assert any(b'|Hspell:58410|h' in line for line in aura_lines) == talent
            assert client.combo_points == 0, ('Previous finisher did not spend combo points', client.combo_points)
            for _ in range(30):
                client.cast_unit(1752, target)
                if client.combo_target == target and client.combo_points >= points:
                    break
            assert client.combo_target == target and client.combo_points == points, 'Wrong native combo points'
            client.command_on(target, '.unaura 2818')
            for _ in range(25):
                client.cast_unit(2818, target)
                poison = client.aura(target, 2818, guid)
                if poison and poison['stacks'] == stacks:
                    break
            poison = client.aura(target, 2818, guid)
            assert poison and poison['stacks'] == stacks, ('Poison application failed', poison)
            start = len(client.damage)
            client.cast_unit(spell, target)
            hit = next((row for row in client.damage[start:]
                        if row['spell'] == spell and row['target'] == target), None)
            assert hit and hit['damage'] > 0, ('Envenom did not hit', spell, client.cast_results[-8:])
            assert client.combo_points == 0, 'Envenom must still spend its combo points'
            remaining = client.aura(target, 2818, guid)
            expected = stacks if talent or (fixed and glyph) else max(0, stacks - points)
            actual = remaining['stacks'] if remaining else 0
            assert actual == expected, ('Poison consumption mismatch', glyph, talent, points, stacks, actual, expected)
            report['tests'].append(dict(glyph=glyph, master_poisoner=talent, combo_points=points,
                                        poison_before=stacks, poison_after=actual, envenom=spell, hit=hit))
            save(ROOT / ('Reports/Native_Envenom_' + ('after' if fixed else 'before') + '_Progress.json'), report)
            print('PASS:', 'glyph', glyph, 'Master Poisoner', talent, 'combo', points,
                  'stacks', stacks, '->', actual, 'Envenom', spell, flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('before', 'after', 'mage'))
    mode = parser.parse_args().mode
    filename = 'Native_Mage_after.json' if mode == 'mage' else 'Native_Envenom_' + mode + '.json'
    report = dict(passed=False, tests=[], cleanup=[], mode_name='Envenom_repair_' + mode,
                  mode='Actual build-12340 native combat; disposable private-phase fixture; no rendered client')
    native.ROOT, base.ROOT, base.REPORT, base.ClassClient = ROOT, ROOT, report, native.GlyphClient
    try:
        native.mage(report, 'after') if mode == 'mage' else envenom(report, mode == 'after')
        report['passed'] = True
    except BaseException:
        report['error'] = traceback.format_exc()
        raise
    finally:
        report['cleanup_complete'] = bool(report['cleanup']) and all(row['complete'] for row in report['cleanup'])
        save(ROOT / 'Reports' / filename, report)
    assert report['passed'] and report['cleanup_complete']
    print('PASS: native combat and complete fixture cleanup:', mode, flush=True)


if __name__ == '__main__':
    main()
