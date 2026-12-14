"""Use a never-spawned NPCBot template and restore its spawn, owner and test configuration."""
from contextlib import contextmanager
import argparse
import re
import struct
import time
import traceback

from catalog import ROOT
from native_check import base, check, durable, REPORT, setup
from glyph_common import SERVERS, digest, module, query, save


@contextmanager
def bot_fixture(cls, spec):
    # The temporary spawn is isolated from players; its GM-only config switch is restored before combat.
    assert not query('SELECT c.guid FROM acore_characters.characters c JOIN acore_auth.account a '
                     'ON a.id=c.account WHERE c.online<>0 AND c.map=0 AND ABS(c.position_x+9515)<300 '
                     "AND ABS(c.position_y+246)<300 AND a.username NOT LIKE '%CLASSFIX%20261012'")
    candidates = query('SELECT c.entry,c.name FROM creature_template c '
        'JOIN creature_template_npcbot_extras e USING(entry) WHERE e.class=' + str(cls) +
        " AND c.name REGEXP '^[A-Za-z]+$' AND c.entry NOT IN "
        '(SELECT entry FROM acore_characters.characters_npcbot) AND c.entry NOT IN '
        '(SELECT id FROM creature) AND c.entry NOT IN (SELECT entry FROM creature_multispawn) '
        'ORDER BY c.entry LIMIT 1')
    assert candidates, ('No unused bot template', cls)
    entry, name = int(candidates[0]['entry']), candidates[0]['name']
    config = SERVERS['dinklepack'] / 'configs/worldserver.conf'
    publisher = module('outland_bot_test_leases', 'apps/world-discoveries/deploy.py')
    with publisher.lease('server-publish'), publisher.lease('server-publish.lock'):
        before = config.read_bytes()
        assert before.count(b'NpcBot.SpawnCommand.Enable = 0') == 1
        enabled = before.replace(b'NpcBot.SpawnCommand.Enable = 0', b'NpcBot.SpawnCommand.Enable = 1')
        backup = ROOT / 'Before' / ('Bot_' + str(cls) + '_worldserver.conf')
        backup.write_bytes(before)
        with base.fixture(1, 6, 'Outlandbot') as (client, guid, spawn):
            bot = None
            try:
                client.command_on(guid, '.gm on')
                config.write_bytes(enabled)
                client.command_on(guid, '.reload config')
                assert client.field(guid, 54) == 80
                client.command_on(guid, '.modify phase 1')
                client.command('.npcbot spawn ' + str(entry))
                deadline = time.monotonic() + 10
                while entry not in client.units and time.monotonic() < deadline:
                    client.poll(.2)
                assert entry in client.units, entry
                bot = client.units[entry]
                client.command_on(bot, '.npcbot add')
                assert query(f'SELECT entry FROM acore_characters.characters_npcbot '
                             f'WHERE entry={entry} AND owner={guid}')
                assert config.read_bytes() == enabled, 'Concurrent config write during bot spawn'
                config.write_bytes(before)
                client.command_on(guid, '.reload config')
                client.command_on(guid, '.gm off')
                client.command_on(guid, '.modify phase 67108864')
                client.command_on(bot, '.npcbot set spec ' + str(spec))
                client.poll(2)
                client.command_on(bot, '.npcbot command stopfully')
                if cls in (5, 11):
                    client.command_on(bot, '.debug setvalue 25 ' + str(client.field(bot, 33)))
                yield client, guid, spawn, bot, name, entry
            finally:
                try:
                    if bot:
                        client.command_on(bot, '.npcbot delete')
                        client.poll(.8)
                        client.send(0x7B)
                        client.poll(.3)
                    elif query(f'SELECT entry FROM acore_characters.characters_npcbot WHERE entry={entry}'):
                        raise AssertionError('Temporary bot identity is unavailable; retain its saved '
                                             'fixture identity for offline recovery')
                finally:
                    assert config.read_bytes() in (before, enabled), 'Concurrent config write during bot fixture'
                    if config.read_bytes() != before:
                        config.write_bytes(before)
                        client.command_on(guid, '.gm on')
                        client.command_on(guid, '.reload config')
                    client.field(guid, 54)
                assert digest(config) == digest(backup)
                assert not query(f'SELECT entry FROM acore_characters.characters_npcbot WHERE entry={entry}')
                assert not query(f'SELECT guid FROM creature WHERE id={entry}')
                REPORT.setdefault('bot_cleanup', []).append(dict(entry=entry, complete=True,
                    spawn_removed=True, owner_removed=True, config_restored=True))


def order(client, owner, name, spell, target=None, wait=2):
    client.poll(1.5)
    if target:
        client.select(target)
    client.command('.npcbot order cast ' + name + ' ' + spell + (' mytarget' if target else ' self'))
    client.poll(wait)


def passive(client, bot, spell, present=True):
    start = len(client.packets)
    client.command_on(bot, '.list auras')
    found = any(op in (0x96, 0x3B3) and str(spell).encode() in body for op, body in client.packets[start:])
    assert found == present, (spell, present)


def engage(client, owner, bot, targets):
    # Prepare a live pack while the test bot is stopped, then let its normal rotation handle it.
    setup(client, owner, (49895,), ())
    for target in targets:
        start = len(client.cast_results)
        client.cast_unit(49895, target)
        assert any(c['spell'] == 49895 and target in c['hits'] for c in client.cast_results[start:])
    client.command_on(bot, '.npcbot command standstill')
    client.send(0x141, struct.pack('<Q', targets[0]))


def menu(client, bot, choice=None, current=None):
    if choice is None:
        client.send(0x17B, struct.pack('<Q', bot))
    else:
        option = next(identity for identity, text in current['options'] if choice(text))
        client.send(0x17C, struct.pack('<QII', bot, current['id'], option))
    body = client.wait(0x17D)
    _, identity, _, count = struct.unpack_from('<QIII', body)
    at, options = 20, []
    for _ in range(count):
        option = struct.unpack_from('<I', body, at)[0]
        at += 10
        end = body.index(0, at)
        text, at = body[at:end].decode('utf-8'), end + 1
        at = body.index(0, at) + 1
        options.append((option, text))
    return dict(id=identity, options=options)


def tank_role(client, bot, entry, enabled):
    role = int(query('SELECT roles FROM acore_characters.characters_npcbot WHERE entry=' + str(entry))[0]['roles'])
    if bool(role & 1) != enabled:
        main = menu(client, bot)
        roles = menu(client, bot, lambda text: 'role' in text.lower(), main)
        menu(client, bot, lambda text: bool(re.search(r'\btank\b', text, re.I)) and
             'off' not in text.lower(), roles)
        client.poll(2)
    after = int(query('SELECT roles FROM acore_characters.characters_npcbot WHERE entry=' + str(entry))[0]['roles'])
    assert bool(after & 1) == enabled, (role, after, enabled)


def death_knight():
    with bot_fixture(6, 16) as (client, owner, spawn, bot, name, entry):
        client.command_on(bot, '.npcbot command stopfully')
        tank_role(client, bot, entry, False)
        start = len(client.cast_results)
        order(client, owner, name, "Gorefiend's_Grasp")
        assert not any(c['spell'] == 979610 for c in client.cast_results[start:])
        check('DPS Death Knight NPCBot cannot cast Gorefiend\'s Grasp', entry=entry)
        tank_role(client, bot, entry, True)
        passive(client, bot, 985123)
        target = spawn(38, x=-9493)
        durable(client, target)
        client.command_on(target, '.aura 42716')
        idle = spawn(1543, x=-9493, y=-251)
        durable(client, idle)
        idle_before = client.position_of(idle)
        setup(client, owner, (49895,), ())
        client.cast_unit(49895, target)
        before = client.position_of(target)
        # A rooted unit cannot execute Death Grip's jump. Release the fixture root and queue Grasp
        # together, before the engaged enemy can run out of the extended-radius test position.
        client.select(target)
        for command in ('.unaura 42716', '.npcbot order cast ' + name + " Gorefiend's_Grasp self"):
            client.send(0x95, struct.pack('<II', 1, 7) + command.encode() + b'\0')
        client.poll(3)
        after = client.position_of(target)
        assert after[0] < -9507, (before, after, client.cast_results[-12:])
        check('Tank Death Knight NPCBot casts Grasp with its extended collection radius',
              entry=entry, before=before, after=after)
        idle_after = client.position_of(idle)
        assert abs(idle_after[0] - idle_before[0]) < .1, (idle_before, idle_after)
        check('Tank Death Knight NPCBot leaves nearby unengaged enemies in place',
              entry=entry, before=idle_before, after=idle_after)
        # Role gossip is unavailable in combat. Remove the collected enemy before changing roles.
        client.command_on(target, '.npc delete')
        client.command_on(idle, '.npc delete')
        client.command_on(owner, '.combatstop')
        client.poll(2)
        tank_role(client, bot, entry, False)
        passive(client, bot, 985123, False)
        check('Death Knight NPCBot removes its Grasp glyph when leaving the tank role', entry=entry)
        tank_role(client, bot, entry, True)
        passive(client, bot, 985123)
        start = len(client.packets)
        order(client, owner, name, "Gorefiend's_Grasp")
        assert any(op == 0x96 and b'not ready yet' in body for op, body in client.packets[start:])
        check('Death Knight NPCBot retains Grasp cooldown across role changes', entry=entry)
        target = spawn(31146, x=-9495, y=-240)
        before = client.position_of(bot)
        order(client, owner, name, 'Gravehook', target, wait=3)
        after = client.position_of(bot)
        assert after[0] - before[0] > 10, (before, after, client.cast_results[-12:])
        check('Death Knight NPCBot uses Gravehook to close the gap', entry=entry, before=before, after=after)


def priest():
    with bot_fixture(5, 15) as (client, owner, spawn, bot, name, entry):
        passive(client, bot, 985121)
        targets = []
        for n in range(4):
            target = spawn(38, x=-9503, y=-250 + n * 3)
            targets.append(target)
            durable(client, target)
            client.command_on(target, '.aura 42716')
        start = len(client.cast_results)
        engage(client, owner, bot, targets)
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline:
            client.poll(.5)
            spreads = [a for (identity, _), a in client.active_auras.items()
                       if identity in targets and a['caster'] == bot and a['spell'] in (48124, 48125)]
            maxima = {a.get('maximum', 0) for a in spreads}
            if any(value and value * 2 in maxima for value in maxima):
                break
        casts = client.cast_results[start:]
        pain = [r for r in casts if r['spell'] in (
            589, 594, 970, 992, 2767, 10892, 10893, 10894, 25367, 25368, 48124, 48125)]
        sear = [r for r in casts if r['spell'] in (601311, 601312, 601313, 601314, 48045, 53023)]
        assert pain and sear and spreads, (casts[-30:], spreads)
        assert any(value and value * 2 in maxima for value in maxima), spreads
        check('Shadow NPCBot seeds its own Pain, channels Mind Sear and spreads shortened Pain',
              entry=entry, pain=pain, mind_sear=sear, spread=spreads)


def druid():
    with bot_fixture(11, 28) as (client, owner, spawn, bot, name, entry):
        passive(client, bot, 985118)
        target = spawn(31146, x=-9502)
        client.command_on(bot, '.npcbot command stopfully')
        for eclipse, spell, helper, ranks in (
            (48517, 'Starfire', 985528, (2912, 8949, 8950, 8951, 9875, 9876, 25298, 26986, 48464, 48465)),
            (48518, 'Wrath', 985529, (5176, 5177, 5178, 5179, 5180, 6780, 8905, 9912, 26984, 26985, 48459, 48461))):
            for aura in (48517, 48518, 985528, 985529, 16886, 64823):
                client.command_on(bot, '.unaura ' + str(aura))
            start = len(client.starts)
            order(client, owner, name, spell, target, wait=4)
            plain = next(s for s in client.starts[start:] if s['caster'] == bot and s['spell'] in ranks)
            client.command_on(bot, '.aura ' + str(eclipse))
            client.poll(15.3)
            benefit = client.aura(bot, helper)
            assert benefit, (eclipse, helper)
            start = len(client.starts)
            order(client, owner, name, spell, target, wait=4)
            faster = next(s for s in client.starts[start:] if s['caster'] == bot and s['spell'] == plain['spell'])
            assert abs(faster['duration'] - int(plain['duration'] * .8)) <= 2, (plain, faster)
            assert not client.aura(bot, helper), 'NPCBot did not consume its charged benefit'
            check('Balance NPCBot receives and spends its 20% faster ' + spell + ' after Eclipse',
                  entry=entry, ordinary=plain, faster=faster, benefit=benefit)
        client.command_on(target, '.npc delete')
        client.command_on(owner, '.combatstop')
        client.poll(2)
        client.command_on(bot, '.npcbot set spec 29')
        tank_role(client, bot, entry, False)
        passive(client, bot, 985100, False)
        tank_role(client, bot, entry, True)
        passive(client, bot, 985100)
        tank_role(client, bot, entry, False)
        passive(client, bot, 985100, False)
        check('Feral NPCBot Patient Claws follows tank-role changes without reinitializing other spells', entry=entry)


def warrior():
    with bot_fixture(1, 3) as (client, owner, spawn, bot, name, entry):
        tank_role(client, bot, entry, True)
        passive(client, bot, 985101)
        targets = []
        for n in range(4):
            target = spawn(38, x=-9512, y=-249 + n * 2)
            targets.append(target)
            durable(client, target)
            client.command_on(target, '.debug setvalue 54 80')
            for field in (70, 71):
                client.command_on(target, f'.debug setvalue {field} 500.0')
        engage(client, owner, bot, targets)
        client.poll(22)
        ticks = [t for t in client.ticks if t['caster'] == bot and t['spell'] in (772, 6546, 6547, 6548,
                 11572, 11573, 11574, 25208, 46845, 47465)]
        assert len({t['target'] for t in ticks}) >= 2, (client.cast_results[-30:], ticks)
        values = sorted({t['damage'] for t in ticks})
        assert any(abs(low * 2 - high) <= 2 for low in values for high in values if high > low), values
        check('Warrior NPCBot uses Rend and Thunder Clap to spread half-strength bleeds', entry=entry, ticks=ticks)


def main(mode):
    failure = None
    try:
        globals()[mode]()
        assert REPORT['cleanup'] and all(c['complete'] for c in REPORT['cleanup'])
        assert REPORT.get('bot_cleanup') and all(c['complete'] for c in REPORT['bot_cleanup'])
        REPORT.update(passed=True, cleanup_complete=True)
    except Exception:
        failure = traceback.format_exc()
        REPORT['error'] = failure
    finally:
        save(ROOT / ('Reports/Native_Bot_' + mode + '.json'), REPORT)
    if failure:
        raise AssertionError(failure)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('priest', 'druid', 'warrior', 'death_knight'))
    main(parser.parse_args().mode)
