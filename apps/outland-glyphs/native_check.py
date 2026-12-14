"""Exercise the installed glyphs with disposable native build-12340 sessions."""
from contextlib import ExitStack, contextmanager
import argparse
import re
import struct
import sys
import time
import traceback

from catalog import GLYPHS, HELPERS, REPO, ROOT, VENDORS

sys.path.insert(0, str(REPO / 'apps/glyph-mage-repairs'))
from glyph_common import module, query, save

native = module('outland_native_base', 'apps/glyph-mage-repairs/native_check.py')
base = native.base
native.ROOT = base.ROOT = ROOT
REPORT = dict(passed=False, tests=[], cleanup=[], mode_name='Outland',
              mode='Native build-12340 game packets; no rendered client')
base.REPORT = REPORT
BY_KEY = {g['key']: g for g in GLYPHS}


class Client(native.GlyphClient):
    def __init__(self, key):
        super().__init__(key)
        self.heals, self.energy, self.mods, self.starts = [], [], [], []
        self.melee = []

    def receive(self):
        opcode, body = super().receive()
        if opcode in (0x150, 0x151):
            target, at = base.unpacked(body)
            caster, at = base.unpacked(body, at)
            if opcode == 0x150:
                spell, amount, excess, absorbed = struct.unpack_from('<4I', body, at)
                self.heals.append(dict(target=target, caster=caster, spell=spell, amount=amount,
                                       excess=excess, absorbed=absorbed))
            else:
                spell, power, amount = struct.unpack_from('<3I', body, at)
                self.energy.append(dict(target=target, caster=caster, spell=spell, power=power, amount=amount))
        if opcode in (0x266, 0x267):
            bit, operation, amount = struct.unpack_from('<BBi', body)
            self.mods.append(dict(percent=opcode == 0x267, bit=bit, operation=operation, amount=amount))
        if opcode == 0x131:
            caster, at = base.unpacked(body)
            _, at = base.unpacked(body, at)
            count, spell, flags, duration = struct.unpack_from('<BIII', body, at)
            self.starts.append(dict(caster=caster, spell=spell, duration=duration, flags=flags))
        if opcode == 0x14A:
            flags = struct.unpack_from('<I', body)[0]
            attacker, at = base.unpacked(body, 4)
            target, at = base.unpacked(body, at)
            amount, _, count = struct.unpack_from('<IIB', body, at)
            at += 9 + 12 * count
            absorbed = sum(struct.unpack_from('<' + 'I' * count, body, at)) if flags & 0x60 else 0
            self.melee[-1].update(attacker=attacker, target=target, damage=amount,
                                 absorbed=absorbed, flags=flags, time=time.monotonic())
        return opcode, body

    def command(self, text):
        match = re.fullmatch(r'\.npc add temp (\d+)', text)
        entry = int(match[1]) if match else None
        before = self.units.get(entry)
        start = len(self.packets)
        super().command(text)
        if text == '.reload config':
            deadline = time.monotonic() + 120
            while not any(op == 0x96 and b'World config settings reloaded.' in body
                          for op, body in self.packets[start:]):
                assert time.monotonic() < deadline, 'Config reload did not complete'
                self.poll(.5)
        if entry is not None:
            deadline = time.monotonic() + 5
            while self.units.get(entry) == before and time.monotonic() < deadline:
                self.poll(.2)

    def logout(self):
        self.command('.gm on')
        self.command('.combatstop')
        super().logout()

    def wait(self, opcode, timeout=15):
        # The port opens before the first expensive post-startup world update finishes.
        return super().wait(opcode, max(timeout, 90) if opcode == 0x1EE else timeout)

    def cast_unit(self, spell, target):
        self.poll(1.25)
        start = len(self.starts)
        super().cast_unit(spell, target)
        duration = max((s['duration'] for s in self.starts[start:] if s['spell'] == spell), default=0)
        self.poll(max(0, duration / 1000 - .4) + .6)

    def inventory(self, vendor):
        self.send(0x19E, struct.pack('<Q', vendor))
        body = self.wait(0x19F)
        assert struct.unpack_from('<Q', body)[0] == vendor
        count = body[8]
        return {struct.unpack_from('<8I', body, 9 + i * 32)[1]:
                struct.unpack_from('<8I', body, 9 + i * 32) for i in range(count)}

    def item(self, guid, entry):
        self.command_on(guid, '.save')
        rows = query('SELECT i.guid,c.slot,c.bag FROM acore_characters.character_inventory c '
                     'JOIN acore_characters.item_instance i ON i.guid=c.item '
                     f'WHERE c.guid={guid} AND i.itemEntry={entry} ORDER BY c.slot')
        assert rows, ('Missing fixture item', entry)
        return rows[-1]

    def use(self, guid, entry, spell, glyph_index=0):
        item = self.item(guid, entry)
        assert int(item['bag']) == 0, item
        self.poll(1.25)
        target_mask = 0x20000 if any(g['application'] == spell for g in GLYPHS) else 0
        start = len(self.starts)
        self.send(0xAB, struct.pack('<BBBIQIBI', 255, int(item['slot']), 1, spell,
                                  0x4000000000000000 | int(item['guid']), glyph_index, 0, target_mask))
        self.poll(.4)
        duration = max((s['duration'] for s in self.starts[start:] if s['spell'] == spell), default=0)
        self.poll(max(3.2, duration / 1000 + .6) - .4)

    def equip(self, guid, entry, slot):
        self.command_on(guid, '.additem ' + str(entry))
        item = self.item(guid, entry)
        self.send(0x10F, struct.pack('<QB', 0x4000000000000000 | int(item['guid']), slot))
        self.poll(.7)

    def position_of(self, target):
        start = len(self.packets)
        self.command_on(target, '.gps')
        for op, body in self.packets[start:]:
            if op in (0x96, 0x3B3):
                match = re.search(rb'X:\s*(-?[0-9.]+)\s+Y:\s*(-?[0-9.]+)\s+Z:\s*(-?[0-9.]+)', body)
                if match:
                    return tuple(float(part) for part in match.groups())
        raise AssertionError('No native position response')


base.ClassClient = Client
_fixture = base.fixture


@contextmanager
def fixture(race, character_class, name):
    with _fixture(race, character_class, name) as (client, guid, spawn):
        client.command_on(guid, '.ip set 13')
        client.command_on(guid, '.character level ' + name + ' 80')
        assert client.field(guid, 54) == 80, 'Fixture level was clamped by progression'
        # Concurrent class checks must not share hostile packs in the base harness's three phases.
        client.command_on(guid, '.modify phase ' + str(1 << (12 + character_class)))
        try:
            yield client, guid, spawn
        except Exception:
            REPORT['diagnostic_auras'] = list(client.active_auras.values())
            REPORT['diagnostic_heals'] = client.heals
            REPORT['diagnostic_bars'] = client.bars
            REPORT['diagnostic_starts'] = client.starts
            REPORT['diagnostic_melee'] = client.melee[-30:]
            REPORT['diagnostic_inventory_errors'] = [body.hex() for op, body in client.packets if op == 0x112]
            raise


base.fixture = fixture


def check(name, **evidence):
    REPORT['tests'].append(dict(test=name, **evidence))
    save(ROOT / 'Reports/Native_Outland_Progress.json', REPORT)
    print('PASS:', name, flush=True)


def setup(client, guid, spells=(), glyphs=()):
    for command in ('.cheat cooldown on', '.cheat power on', '.maxskill'):
        client.command_on(guid, command)
    for spell in spells:
        client.command_on(guid, '.learn ' + str(spell))
    for key in glyphs:
        client.command_on(guid, '.aura ' + str(BY_KEY[key]['aura']))


def durable(client, target):
    for field in (32, 24):
        client.command_on(target, f'.debug setvalue {field} 2000000')


@contextmanager
def party(client, guid):
    with base.fixture(1, 8, 'Outlandally') as (friend, ally, spawn):
        client.command_on(guid, '.modify phase 8192')
        friend.command_on(ally, '.modify phase 8192')
        client.send(0x6E, b'Outlandally\0' + struct.pack('<I', 0))
        friend.wait(0x6F)
        friend.send(0x72, struct.pack('<I', 0))
        friend.poll(.6)
        client.poll(.6)
        try:
            yield friend, ally
        finally:
            friend.send(0x7B)
            friend.poll(.4)
            client.poll(.4)


def cast_time(client, spell, target, wait):
    start = len(client.starts)
    client.cast_unit(spell, target)
    client.poll(wait)
    return next(s for s in client.starts[start:] if s['spell'] == spell)


def vendors():
    # Separate faction characters preserve the normal vendor interaction checks.
    for race in (1, 2):
        with base.fixture(race, 1, 'Outlandshop') as (client, guid, spawn):
            client.command_on(guid, '.ip set 13')
            for members in VENDORS.values():
                for vendor, faction in members:
                    if faction == 946 and race != 1 or faction == 947 and race != 2:
                        continue
                    if race == 2 and faction not in (946, 947):
                        continue
                    seller = spawn(vendor)
                    new = {g['recipe']: g['major'] for g in GLYPHS if (vendor, faction) in map(tuple, g['vendors'])}
                    observations = {}
                    for rank in ('friendly', 'honored', 'revered'):
                        client.command_on(guid, f'.modify reputation {faction} {rank}')
                        stock = client.inventory(seller)
                        found = set(stock) & set(new)
                        expected = set() if rank == 'friendly' else {
                            identity for identity, major in new.items() if rank == 'revered' or not major}
                        assert found == expected, (vendor, rank, found, expected)
                        observations[rank] = sorted(found)
                    check('Native vendor reputation gates ' + str(vendor), recipes=observations)


def crafting():
    with base.fixture(1, 4, 'Olscribe') as (client, guid, spawn):
        client.command_on(guid, '.learn 45357')
        client.command_on(guid, '.additem 39505')
        assert not ({g['craft'] for g in GLYPHS} & client.learned), 'Recipes automatically learned'
        client.command_on(guid, '.additem 43124 75')
        client.command_on(guid, '.additem 43125 19')
        client.command_on(guid, '.additem 39501 28')
        for major in (False, True):
            skill = 325 if major else 300
            client.command_on(guid, f'.setskill 773 {skill} 375')
            for glyph in (g for g in GLYPHS if g['major'] == major):
                client.command_on(guid, '.additem ' + str(glyph['recipe']))
                client.use(guid, glyph['recipe'], 483)
                assert glyph['craft'] in client.learned, ('Recipe did not teach craft', glyph['name'])
                client.cast_unit(glyph['craft'], guid)
                client.poll(3.4)
                item = client.item(guid, glyph['item'])
                check('Native recipe learning and crafting: ' + glyph['name'], skill=skill,
                      craft=glyph['craft'], item=item)
                client.command_on(guid, '.additem ' + str(glyph['item']) + ' -1')


def sockets():
    races = {1: 1, 2: 1, 3: 3, 4: 1, 5: 1, 6: 1, 7: 11, 8: 1, 9: 1, 11: 4}
    for cls, race in races.items():
        glyphs = [g for g in GLYPHS if g['character_class'] == cls]
        with base.fixture(race, cls, 'Outlandglyph') as (client, guid, spawn):
            for glyph in glyphs:
                client.command_on(guid, '.additem ' + str(glyph['item']))
                client.use(guid, glyph['item'], glyph['application'], 0 if glyph['major'] else 1)
                client.command_on(guid, '.save')
                records = query('SELECT * FROM acore_characters.character_glyphs WHERE guid=' + str(guid))
                assert any(str(glyph['property']) in row.values() for row in records), (glyph, records)
                check('Native class glyph socket: ' + glyph['name'], character_class=cls,
                      property=glyph['property'], saved=records)


def mage():
    with base.fixture(1, 8, 'Outlandfrost') as (client, guid, spawn):
        target = spawn(38, x=-9502)
        secondary = spawn(38, x=-9501, y=-248)
        for enemy in (target, secondary):
            durable(client, enemy)
            client.command_on(enemy, '.aura 42716')
        setup(client, guid, (30455, 11129), ('GLACIAL_SPLITTING',))
        start = len(client.damage)
        client.cast_unit(30455, target)
        client.poll(1)
        hits = client.damage[start:]
        primary = next(r for r in hits if r['spell'] == 30455 and r['target'] == target)
        split = next(r for r in hits if r['spell'] == HELPERS['SPLITTING_FROST'] and r['target'] == secondary)
        assert abs(split['damage'] - int(primary['damage'] * .7)) <= 1, hits
        check('Glacial Splitting damage and target', primary=primary, secondary=split)
        client.cast_unit(11129, guid)
        plain = dict(client.aura(guid, 11129))
        client.command_on(guid, '.unaura 11129')
        client.command_on(guid, '.aura 985111')
        start = len(client.mods)
        client.command_on(guid, '.aura 11129')
        glyphed = dict(client.aura(guid, 11129))
        assert glyphed['maximum'] == plain['maximum'] + 5000, (plain, glyphed)
        assert any(m['operation'] == 7 and m['amount'] == 80 for m in client.mods[start:])
        assert any(m['operation'] == 15 and m['amount'] == 8 for m in client.mods[start:])
        check('Tempered Combustion duration and both critical bonuses', before=plain, after=glyphed,
              modifiers=client.mods[start:])


def rogue():
    with base.fixture(1, 4, 'Outlandrogue') as (client, guid, spawn):
        setup(client, guid, (13750,), ('CONTROLLED_RUSH',))
        baseline = client.field(guid, 36)
        client.cast_unit(13750, guid)
        assert client.field(guid, 36) > baseline + 25
        client.command_on(guid, '.debug setvalue 28 180')
        client.command_on(guid, '.unaura 13750')
        tail = client.aura(guid, HELPERS['RUSH_TAIL'])
        assert tail and tail['maximum'] == 5000, tail
        assert client.field(guid, 36) == baseline + 25
        assert client.field(guid, 28) <= baseline + 25
        client.poll(5.2)
        assert client.field(guid, 36) == baseline
        check('Controlled Rush keeps only 25 maximum Energy for five seconds', baseline=baseline, tail=tail)


def rogue_attacks():
    with base.fixture(1, 4, 'Outlandshiv') as (client, guid, spawn):
        setup(client, guid, (1180, 3127, 5938, 32645, 1752, 2818, 51713, 8676),
              ('VENOMOUS_SHIV', 'SHADOW_REHEARSAL'))
        client.equip(guid, 2092, 15)
        client.equip(guid, 2092, 16)
        client.command_on(guid, '.maxskill')
        target = spawn(31146, x=-9513)
        client.cast_unit(5938, target)
        assert client.aura(guid, HELPERS['VENOMOUS_READY']), client.cast_results[-8:]
        for _ in range(15):
            client.cast_unit(1752, target)
            if client.combo_points == 5:
                break
        assert client.combo_points == 5
        client.cast_unit(2818, target)
        client.cast_unit(5938, target)
        client.cast_unit(32645, target)
        envenom = client.aura(guid, 32645)
        assert envenom and envenom['maximum'] == 8000 and not client.aura(guid, HELPERS['VENOMOUS_READY']), \
            (envenom, client.cast_results[-8:])
        check('Venomous Shiv extends five-point Envenom by two seconds', envenom=envenom)
        client.command_on(guid, '.go xyz -9514 -246 60 0')
        client.command_on(guid, '.debug setvalue 28 5')
        client.cast_unit(51713, guid)
        start = len(client.energy)
        client.cast_unit(8676, target)
        client.cast_unit(8676, target)
        refunds = [e for e in client.energy[start:] if e['spell'] == BY_KEY['SHADOW_REHEARSAL']['aura']]
        assert len(refunds) == 1 and refunds[0]['amount'] == 10, (refunds, client.cast_results[-10:])
        check('Shadow Rehearsal refunds ten Energy only on the first Ambush in the Dance', refunds=refunds)


def paladin():
    with base.fixture(1, 2, 'Olpaladin') as (client, guid, spawn):
        setup(client, guid, (20154, 20271, 20473, 53385), ('GUIDING_JUDGEMENT', 'OVERFLOWING_STORM'))
        client.command_on(guid, '.learn 20154')
        target = spawn(31146, x=-9513)
        client.cast_unit(20154, guid)
        client.cast_unit(20271, target)
        empowered = client.aura(guid, HELPERS['GUIDING_HEAL'])
        assert empowered and empowered['maximum'] == 6000, client.cast_results[-8:]
        client.cast_unit(20473, guid)
        assert not client.aura(guid, HELPERS['GUIDING_HEAL'])
        assert any(h['spell'] == 25914 for h in client.heals)
        check('Guiding Judgement arms and consumes the next healing Holy Shock', empowered=empowered)
        start = len(client.heals)
        client.cast_unit(53385, guid)
        shield = client.aura(guid, HELPERS['OVERFLOWING_ABSORB'])
        heals = [h for h in client.heals[start:] if h['spell'] == 54172]
        assert heals and sum(h['excess'] for h in heals) > 0 and shield and shield['maximum'] == 15000, \
            (heals, shield, client.cast_results[-10:])
        check('Overflowing Storm creates its timed shield from actual Divine Storm overhealing',
              heals=heals, shield=shield)


def druid():
    with base.fixture(4, 11, 'Outlandlunar') as (client, guid, spawn):
        # Individual Progression deliberately disables lower expansion ranks at progression 13.
        moonfire, starfire, wrath, lifebloom = 48463, 48465, 48461, 48451
        setup(client, guid, (768, moonfire, 33876, starfire, wrath, 979634, lifebloom),
              ('LUNAR_CLAWS', 'TURNING_MOON', 'GROVES_EXCHANGE', 'FAR_ROAR'))
        target = spawn(38, x=-9513)
        durable(client, target)
        client.command_on(target, '.aura 42716')
        client.cast_unit(moonfire, target)
        original = dict(client.aura(target, moonfire, guid))
        client.cast_unit(768, guid)
        durations = []
        for _ in range(4):
            client.cast_unit(33876, target)
            durations.append(client.aura(target, moonfire, guid)['maximum'])
        assert durations == [original['maximum'] + n for n in (2000, 4000, 6000, 6000)], durations
        check('Lunar Claws extends the same Moonfire application by at most six seconds',
              original=original, extended_maxima=durations)
        client.command_on(guid, '.unaura 768')
        for eclipse, spell, helper in ((48517, starfire, 'TURNING_STARFIRE'), (48518, wrath, 'TURNING_WRATH')):
            ordinary = cast_time(client, spell, target, 4)
            client.command_on(guid, '.aura ' + str(eclipse))
            client.poll(15.3)
            benefit = client.aura(guid, HELPERS[helper])
            assert benefit, (eclipse, helper)
            faster = cast_time(client, spell, target, 4)
            assert abs(faster['duration'] - int(ordinary['duration'] * .8)) <= 2, (ordinary, faster)
            assert not client.aura(guid, HELPERS[helper])
            check('Turning Moon opposite-school cast ' + str(spell), ordinary=ordinary, faster=faster)
        with party(client, guid) as (friend, ally):
            friend.command_on(ally, '.go xyz -9500 -246 60 0')
            client.cast_unit(768, guid)
            client.cast_unit(979634, guid)
            friend.poll(.5)
            roar = friend.aura(ally, 979634)
            assert roar, 'Far Roar did not reach the party member at 15 yards'
            check('Far Roar reaches a party member at fifteen yards', ally=ally, roar=roar)
            client.command_on(guid, '.unaura 768')
            friend.command_on(ally, '.go xyz -9512 -246 60 0')
            friend.command_on(ally, '.debug setvalue 24 1000')
            start = len(client.heals)
            client.cast_unit(lifebloom, guid)
            client.poll(8.5)
            heals = client.heals[start:]
            bloom = [h for h in heals if h['spell'] == 33778]
            redirect = [h for h in heals if h['spell'] == HELPERS['RETURNED_HEAL'] and h['target'] == ally]
            assert bloom and redirect and redirect[-1]['amount'] == int(bloom[-1]['excess'] * .25), heals
            assert not client.aura(ally, lifebloom)
            check("Grove's Exchange redirects only bloom overhealing without another Lifebloom",
                  bloom=bloom, redirect=redirect)


def priest():
    with base.fixture(1, 5, 'Olpriest') as (client, guid, spawn):
        target = spawn(38, x=-9503)
        existing = spawn(38, x=-9501, y=-248)
        fresh = spawn(38, x=-9501, y=-244)
        for enemy in (target, existing, fresh):
            durable(client, enemy)
            client.command_on(enemy, '.aura 42716')
        setup(client, guid, (589, 48045), ('STILL_MIND',))
        client.cast_unit(589, target)
        client.cast_unit(589, existing)
        original = dict(client.aura(existing, 589, guid))
        client.cast_unit(48045, target)
        client.poll(2.4)
        spread = client.aura(fresh, 589, guid)
        retained = client.aura(existing, 589, guid)
        assert spread and spread['maximum'] * 2 == original['maximum'], (spread, original)
        assert retained['maximum'] == original['maximum']
        # The protocol sends no countdown updates: identical data proves this aura was not refreshed.
        assert retained == original, (original, retained)
        check('Still Mind applies half-duration owned Pain and preserves existing Pain',
              spread=spread, existing_before=original, existing_after=retained)


def death_knight():
    with base.fixture(1, 6, 'Olwraith') as (client, guid, spawn):
        setup(client, guid, (979600, 979610), ('WRAITHWARD', 'GOREBOUND_CIRCLE'))
        client.cast_unit(979600, guid)
        assert client.aura(guid, 979600), client.cast_results[-4:]
        client.command_on(guid, '.unaura 979600')
        shield = client.aura(guid, HELPERS['WRAITHWARD_ABSORB'])
        assert shield and shield['maximum'] == 4000, shield
        check('Wraithward grants its four-second shield on leaving Wraith Walk', shield=shield)
        assert any(m['operation'] == 6 and m['amount'] == 5 for m in client.mods)
        assert any(m['operation'] == 11 and m['amount'] == 15000 for m in client.mods)
        check('Gorebound Circle loads native radius and cooldown modifiers',
              modifiers=[m for m in client.mods if m['operation'] in (6, 11)])


def grasp_controls():
    for control in (118, 3355, 51514, 20066, 60210):
        with base.fixture(1, 6, 'Outlandgrasp') as (client, guid, spawn):
            setup(client, guid, (979610,), ('GOREBOUND_CIRCLE',))
            ordinary = spawn(38, x=-9492)
            durable(client, ordinary)
            protected = spawn(38, x=-9498)
            durable(client, protected)
            before = client.position_of(protected)
            client.command_on(protected, '.aura ' + str(control))
            assert client.aura(protected, control)
            client.cast_unit(979610, guid)
            client.poll(1)
            after = client.position_of(protected)
            collected = client.position_of(ordinary)
            assert after[0] > -9508 and client.aura(protected, control), (control, before, after)
            assert collected[0] < -9510, (control, collected)
            check('Gorefiend preserves control ' + str(control) + ' while collecting a 23-yard enemy',
                  control=control, before=before, after=after, collected=collected)


def hunter():
    with base.fixture(3, 3, 'Olhunter') as (client, guid, spawn):
        setup(client, guid, (266, 601650, 53209, 49050, 49048, 19263),
              ('SPLIT_FANGS', 'SHARED_QUIVER', 'HUNTERS_REFUGE', 'SOLITARY_PURSUIT'))
        for pet in [bar['guid'] for bar in client.bars if bar['guid'] >> 48 == 0xF140]:
            client.send(0x176, struct.pack('<Q', pet))
            client.poll(.6)
        client.equip(guid, 25279, 17)
        client.command_on(guid, '.additem 31735 200')
        client.send(0x268, struct.pack('<I', 31735))
        client.command_on(guid, '.maxskill')
        target = spawn(38, x=-9501)
        secondary = spawn(38, x=-9501, y=-249)
        for enemy in (target, secondary):
            durable(client, enemy)
            client.command_on(enemy, '.aura 42716')
        client.command_on(guid, '.unlearn 53209')
        for spell, helper in ((601650, HELPERS['FANGS_NATURE']), (53209, HELPERS['FANGS_CHIMERA'])):
            if spell == 53209:
                client.command_on(guid, '.learn 53209')
            start = len(client.damage)
            client.cast_unit(spell, target)
            client.poll(3)
            hits = client.damage[start:]
            primary = next(r for r in hits if r['spell'] == spell and r['target'] == target)
            extra = next(r for r in hits if r['spell'] == helper and r['target'] == secondary)
            assert abs(extra['damage'] - int(primary['damage'] * .3)) <= 1, hits
            check('Split Fangs secondary ' + str(spell), primary=primary, secondary=extra)
        client.command_on(guid, '.aura 601666')
        client.cast_unit(49050, target)
        pursuit = client.aura(guid, HELPERS['PURSUIT_SPEED'])
        assert pursuit and pursuit['maximum'] == 3000
        assert client.aura(guid, HELPERS['QUIVER_AIMED'])
        client.cast_unit(49048, target)
        assert client.aura(guid, HELPERS['QUIVER_MULTI']) and not client.aura(guid, HELPERS['QUIVER_AIMED'])
        check('Shared Quiver alternates shot state and Solitary Pursuit grants its timed sprint', sprint=pursuit)
        client.command_on(guid, '.debug setvalue 24 1000')
        start = len(client.heals)
        client.cast_unit(19263, guid)
        client.poll(3.2)
        ticks = [h for h in client.heals[start:] if h['spell'] == HELPERS['REFUGE_HEAL']]
        maximum = client.field(guid, 32)
        assert len(ticks) >= 3 and all(h['amount'] == int(maximum * .03) for h in ticks), ticks
        assert any(m['operation'] == 11 and m['amount'] == 30000 for m in client.mods)
        check("Hunter's Refuge periodic healing and cooldown penalty", maximum=maximum, ticks=ticks)


def warrior():
    with base.fixture(1, 1, 'Outlandrend') as (client, guid, spawn):
        setup(client, guid, (772, 6343, 2457), ('ROLLING_THUNDER',))
        client.cast_unit(2457, guid)
        target = spawn(38, x=-9513)
        secondary = spawn(38, x=-9512, y=-249)
        for enemy in (target, secondary):
            durable(client, enemy)
            client.command_on(enemy, '.aura 42716')
        client.cast_unit(772, target)
        original = dict(client.aura(target, 772, guid))
        # A self cast with no selected victim must still find the owned bleed inside the hit area.
        client.cast_unit(6343, guid)
        spread = client.aura(secondary, 772, guid)
        assert spread and spread['maximum'] <= original['maximum'], (original, spread, client.cast_results[-8:])
        client.poll(3.2)
        source_ticks = [r for r in client.ticks if r['spell'] == 772 and r['target'] == target]
        spread_ticks = [r for r in client.ticks if r['spell'] == 772 and r['target'] == secondary]
        assert source_ticks and spread_ticks
        assert abs(spread_ticks[-1]['damage'] - source_ticks[-1]['damage'] // 2) <= 1
        assert any(m['operation'] == 14 and m['amount'] == -50 for m in client.mods)
        check('Rolling Thunder spreads real owned Rend at half strength without a selected enemy',
              source_tick=source_ticks[-1], spread_tick=spread_ticks[-1], original=original, spread=spread)


def warlock():
    with base.fixture(1, 9, 'Olsearing') as (client, guid, spawn):
        setup(client, guid, (5676, 6353), ('SEARING_FOCUS',))
        target = spawn(31146, x=-9502)
        # Unit::GetSpellCritChance reads the real player school-crit field.
        crit_field = 148 + 0x374 + 2
        client.command_on(guid, f'.debug setvalue {crit_field} 1120403456')  # float 100.0
        for expected in (1, 2, 3, 3):
            client.cast_unit(5676, target)
            client.poll(1.3)
            aura = client.aura(guid, HELPERS['SEARING_STACK'])
            assert aura and aura['stacks'] == expected, (aura, client.damage[-5:])
        client.command_on(guid, '.additem 6265 2')
        start = len(client.starts)
        client.cast_unit(6353, target)
        client.poll(6)
        cast = next(s for s in client.starts[start:] if s['spell'] == 6353)
        assert cast['duration'] == 5400 and not client.aura(guid, HELPERS['SEARING_STACK']), cast
        check('Searing Focus caps at three stacks and consumes them on a 0.6-second faster Soul Fire',
              cast=cast, modifiers=[m for m in client.mods if m['operation'] == 10])


def main(mode):
    failure = None
    try:
        globals()[mode]()
        assert REPORT['cleanup'] and all(r['complete'] for r in REPORT['cleanup'])
        for cleaned in REPORT['cleanup']:
            assert not query('SELECT id FROM acore_auth.account WHERE id=' + str(cleaned['account']))
        REPORT.update(passed=True, cleanup_complete=True)
    except Exception:
        failure = traceback.format_exc()
        REPORT['error'] = failure
    finally:
        save(ROOT / ('Reports/Native_' + mode + '.json'), REPORT)
    if failure:
        raise AssertionError(failure)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('vendors', 'crafting', 'sockets', 'mage', 'rogue', 'rogue_attacks',
                                        'paladin', 'druid', 'priest', 'death_knight', 'grasp_controls',
                                        'hunter', 'warrior', 'warlock'))
    main(parser.parse_args().mode)
