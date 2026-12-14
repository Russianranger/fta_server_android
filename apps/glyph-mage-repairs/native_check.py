"""Measure the deployed glyphs with disposable native build-12340 combat sessions."""
import argparse
import statistics
import struct
import time
import traceback

from glyph_common import ROOT, module, save

base = module('mage_glyph_class_native', 'apps/lightforged-warframe/class_native_validation.py')


class GlyphClient(base.ClassClient):
    def __init__(self, key):
        super().__init__(key)
        self.active_auras = {}
        self.combo_points = 0
        self.combo_target = 0

    def receive(self):
        opcode, body = super().receive()
        if opcode == 0x39D:
            self.combo_target, at = base.unpacked(body)
            self.combo_points = body[at]
        if opcode == 0x496:
            target, at = base.unpacked(body)
            slot, spell = struct.unpack_from('<BI', body, at)
            if not spell:
                self.active_auras.pop((target, slot), None)
            else:
                flags, count, pos = body[at + 5], body[at + 7], at + 8
                caster = target
                if not flags & 8:
                    caster, pos = base.unpacked(body, pos)
                value = dict(spell=spell, caster=caster, stacks=count)
                if flags & 32:
                    value['maximum'], value['duration'] = struct.unpack_from('<II', body, pos)
                self.active_auras[target, slot] = value
        if opcode == 0x250:
            _, at = base.unpacked(body)
            _, at = base.unpacked(body, at)
            self.damage[-1]['critical'] = bool(struct.unpack_from('<I', body, at + 27)[0] & 2)
        return opcode, body

    def aura(self, target, spell, caster=None):
        return next((a for (guid, _), a in self.active_auras.items()
                     if guid == target and a['spell'] == spell and (caster is None or a['caster'] == caster)), None)

    def command_on(self, target, command):
        self.select(target)
        self.command(command)


def envenom(report):
    with base.fixture(1, 4, 'Glyphvenom') as (client, guid, spawn):
        target = spawn(31146, x=-9514)
        for command in ('.learn 32645', '.learn 2818', '.learn 1752', '.maxskill',
                        '.cheat power on', '.cheat cooldown on'):
            client.command_on(guid, command)
        cases = []
        for glyph, talent in ((False, False), (True, False), (False, True), (True, True)):
            client.command_on(guid, '.unaura 64199')
            client.command_on(guid, '.unaura 58410')
            if glyph:
                client.command_on(guid, '.aura 64199')
            if talent:
                client.command_on(guid, '.aura 58410')
            # This core sends combo points in SMSG_UPDATE_COMBO_POINTS, not PLAYER_FIELD_BYTES.
            for _ in range(25):
                client.cast_unit(1752, target)
                if client.combo_target == target and client.combo_points == 5:
                    break
            assert client.combo_target == target and client.combo_points == 5, 'No five native combo points'
            client.command_on(target, '.unaura 2818')
            for _ in range(25):
                client.cast_unit(2818, target)
                poison = client.aura(target, 2818, guid)
                if poison and poison['stacks'] == 5:
                    break
            poison = client.aura(target, 2818, guid)
            assert poison and poison['stacks'] == 5, ('Poison fixture', poison)
            start = len(client.damage)
            client.cast_unit(32645, target)
            hits = [r for r in client.damage[start:] if r['spell'] == 32645 and r['target'] == target]
            assert hits and hits[-1]['damage'] > 0, ('Envenom did not land', client.cast_results[-8:])
            remaining = client.aura(target, 2818, guid)
            value = dict(glyph=glyph, master_poisoner=talent, poison_before=poison,
                         poison_after=remaining, combo_points_before=5, hit=hits[-1])
            cases.append(value)
            report['tests'].append(value)
            save(ROOT / 'Reports/Native_Envenom_Progress.json', report)
            print('Envenom:', glyph, talent, 'poison remaining', remaining, flush=True)
        assert not cases[0]['poison_after'], cases
        assert not cases[1]['poison_after'], ('Glyph unexpectedly changed poison consumption', cases)
        assert all(cases[i]['poison_after'] and cases[i]['poison_after']['stacks'] == 5 for i in (2, 3)), cases
        report.update(glyph_preserves_poison=False, master_poisoner_preserves_poison=True)


def mage(report, stage):
    with base.fixture(1, 8, 'Glyphflame') as (client, guid, spawn):
        target = spawn(38, x=-9503)
        # Keep the disposable NPC at casting range; Fire Blast has a custom minimum range.
        client.command_on(target, '.debug setvalue 59 4')
        for field in (32, 24):
            client.command_on(target, '.debug setvalue ' + str(field) + ' 200000000')
        for command in ('.learn 42833', '.learn 42873', '.learn 42842', '.learn 300140',
                        '.cheat power on', '.cheat cooldown on', '.cheat casttime on'):
            client.command_on(guid, command)
        for glyph in (False, True):
            client.command_on(guid, '.aura 56368' if glyph else '.unaura 56368')
            client.command_on(target, '.unaura 42833')
            start = len(client.ticks)
            client.cast_unit(42833, target)
            client.poll(8.3)
            ticks = [r for r in client.ticks[start:] if r['spell'] == 42833 and r['target'] == target]
            report['tests'].append(dict(test='Fireball', glyph=glyph, ticks=ticks))
            save(ROOT / ('Reports/Native_Mage_' + stage + '_Progress.json'), report)
            assert bool(ticks) == (not glyph or stage == 'after'), ('Fireball periodic damage', glyph, ticks)
            print('Fireball:', glyph, 'ticks', [t['damage'] for t in ticks], flush=True)
        if stage == 'after':
            plain, glyphed = report['tests'][-2:]
            baseline = statistics.median(t['damage'] for t in plain['ticks'])
            assert all(abs(t['damage'] - int(baseline * 1.10)) <= 1 for t in glyphed['ticks'])

        # An existing fire spell-power aura provides actual server-side power, unlike a display-field edit.
        # Its twenty stacks make random base rolls negligible. It exists only on this disposable character.
        client.command_on(guid, '.aura 72783')
        client.command_on(guid, '.aura stack 72783 20')
        assert client.aura(guid, 72783)['stacks'] == 20
        samples = {}
        for glyph in (False, True):
            client.command_on(guid, '.aura 56369' if glyph else '.unaura 56369')
            for control in (0, 5211, 1776):
                hits = []
                for _ in range(3):
                    for spell in (5211, 1776):
                        client.command_on(target, '.unaura ' + str(spell))
                    if control:
                        client.command_on(target, '.aura ' + str(control))
                        assert client.aura(target, control), ('Control aura missing', control)
                    # This existing encounter aura spends one stack per fire hit; reset every measurement.
                    client.command_on(guid, '.aura stack 72783 20')
                    assert client.aura(guid, 72783)['stacks'] == 20
                    start = len(client.damage)
                    client.cast_unit(42873, target)
                    hit = next((r for r in client.damage[start:]
                                if r['spell'] == 42873 and r['target'] == target), None)
                    assert hit and hit['damage'] > 0 and hit['critical'], ('Fire Blast', hit)
                    hits.append(hit)
                mean = statistics.mean(r['damage'] for r in hits)
                samples[glyph, control] = mean
                report['tests'].append(dict(test='Fire Blast', glyph=glyph, control=control, hits=hits, mean=mean))
                save(ROOT / ('Reports/Native_Mage_' + stage + '_Progress.json'), report)
                print('Fire Blast:', glyph, control, round(mean, 2), flush=True)
        for control in (0, 5211, 1776):
            ratio = samples[True, control] / samples[False, control]
            expected = 1.5 if stage == 'before' or control else 1.0
            assert abs(ratio - expected) < .02, ('Fire Blast glyph ratio', control, ratio, expected)
        # The unrelated Frostbolt glyph must continue removing only its slowing aura.
        client.command_on(guid, '.aura 56370')
        start = len(client.damage)
        client.cast_unit(42842, target)
        hit = next((r for r in client.damage[start:] if r['spell'] == 42842 and r['target'] == target), None)
        assert hit and hit['damage'] > 0, 'Frostbolt did not land'
        assert not client.aura(target, 42842), 'Frostbolt glyph no longer removes its slow'
        report['tests'].append(dict(test='Frostbolt glyph still removes its slow', passed=True, hit=hit))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('envenom', 'mage'))
    parser.add_argument('--stage', choices=('before', 'after'), default='before')
    args = parser.parse_args()
    report = dict(passed=False, tests=[], cleanup=[], mode_name='Glyph_' + args.mode + '_' + args.stage,
                  mode='Actual build-12340 combat packets; disposable private-phase character; no rendered client')
    base.ROOT, base.REPORT, base.ClassClient = ROOT, report, GlyphClient
    filename = 'Native_Envenom.json' if args.mode == 'envenom' else 'Native_Mage_' + args.stage + '.json'
    try:
        envenom(report) if args.mode == 'envenom' else mage(report, args.stage)
        report['passed'] = True
    except BaseException:
        report['error'] = traceback.format_exc()
        raise
    finally:
        report['cleanup_complete'] = bool(report['cleanup']) and all(r['complete'] for r in report['cleanup'])
        save(ROOT / 'Reports' / filename, report)
    assert report['passed'] and report['cleanup_complete']
    print('Native checks and disposable fixture cleanup passed:', args.mode, args.stage, flush=True)


if __name__ == '__main__':
    main()
