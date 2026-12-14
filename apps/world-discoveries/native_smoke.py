"""Real game-packet checks on the deployed server, with disposable private-phase fixtures."""
import argparse
import os
from pathlib import Path
import struct
import time
import traceback

from common import load, query, save
import protocol as native

PHASE = 32768


def unpacked(body, at=0):
    mask, at = body[at], at + 1
    raw = bytearray(8)
    for bit in range(8):
        if mask & (1 << bit):
            raw[bit], at = body[at], at + 1
    return int.from_bytes(raw, 'little'), at


class Client(native.Client):
    def __init__(self, key):
        super().__init__(key)
        self.spells, self.ticks, self.auras, self.units, self.cast_results = [], [], [], {}, []

    def receive(self):
        opcode, body = super().receive()
        now = time.monotonic()
        if opcode == 0x3E:
            self.send(0xDC)
        if opcode == 0xC5:
            target, at = unpacked(body)
            sequence = struct.unpack_from('<I', body, at)[0]
            self.send(0xC7, native.packed(target) + struct.pack('<II', sequence, int(now * 1000) & 0xffffffff))
        if opcode == 0x132:
            _, at = unpacked(body)
            _, at = unpacked(body, at)
            spell = struct.unpack_from('<I', body, at + 1)[0]
            self.spells.append(spell)
            cursor = at + 13
            count, cursor = body[cursor], cursor + 1
            hits = list(struct.unpack_from('<' + 'Q' * count, body, cursor))
            cursor += count * 8
            count, cursor = body[cursor], cursor + 1
            misses = []
            for _ in range(count):
                target, reason = struct.unpack_from('<QB', body, cursor)
                cursor += 9 + (reason == 11)
                misses.append(dict(target=target, reason=reason))
            self.cast_results.append(dict(time=now, spell=spell, hits=hits, misses=misses))
        if opcode == 0x24E:
            target, at = unpacked(body)
            caster, at = unpacked(body, at)
            spell, count, aura, damage = struct.unpack_from('<4I', body, at)
            self.ticks.append(dict(time=now, target=target, caster=caster, spell=spell, damage=damage))
        if opcode == 0x496:
            target, at = unpacked(body)
            slot, spell = struct.unpack_from('<BI', body, at)
            self.auras.append(dict(time=now, target=target, slot=slot, spell=spell, packet=body.hex()))
        if opcode in (0xA9, 0x1F6):
            import zlib
            data = zlib.decompress(body[4:]) if opcode == 0x1F6 else body
            for at in range(4, len(data) - 3):
                if data[at] not in (2, 3):
                    continue
                try:
                    guid, end = unpacked(data, at + 1)
                    if guid >> 48 == 0xF130 and data[end] == 3:
                        self.units[(guid >> 24) & 0xffffff] = guid
                except (IndexError, struct.error):
                    pass
        return opcode, body

    def use(self, instance, spell, player):
        self.send(0xAB, struct.pack('<BBBIQIBI', 255, int(instance['slot']), 1, spell,
            0x4000000000000000 | int(instance['guid']), 0, 0, 2) + native.packed(player))
        self.poll(.8)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    parser.add_argument('--resume', action='store_true', help='Retain successful checks from a cleaned-up prior run')
    args = parser.parse_args()
    root = args.root.resolve()
    assert load(root / 'Reports/Installed.json')['installed']
    assert not query(f"SELECT id FROM acore_auth.account WHERE username='{native.ACCOUNT}';")
    key = os.urandom(40)
    aid = int(query('INSERT INTO acore_auth.account (username,salt,verifier,session_key,os,expansion) VALUES '
        f"('{native.ACCOUNT}',UNHEX('{os.urandom(32).hex()}'),UNHEX('{os.urandom(32).hex()}'),"
        f"UNHEX('{key.hex()}'),'Win',2);SELECT LAST_INSERT_ID() AS id;")[0]['id'])
    query(f'INSERT INTO acore_auth.account_access (id,gmlevel,RealmID) VALUES ({aid},4,-1);', xml=False)
    data = load(root / 'Reports/Data.json')
    report = dict(account_id=aid, spawns=[], creatures=[], objects=[], consumables=[], scourge=[],
        cleanup_complete=False, passed=False, mode='Deployed worldserver game packets; no rendered WoW client')
    completed = set()
    if args.resume:
        previous = load(root / 'Reports/Native_Validation.json')
        assert previous['cleanup_complete']
        used = {v['entry'] for v in previous['consumables']}
        stock_only = {v['entry'] for v in data['objects'] if v['reward'] is None}
        completed = {v['entry'] for v in previous['objects'] if v['entry'] in used | stock_only}
        report['objects'] = [v for v in previous['objects'] if v['entry'] in completed]
        report['consumables'] = [v for v in previous['consumables'] if v['entry'] in completed]
        report['prior_cleaned_account'] = previous['account_id']
    client, guid, logged, failure = None, None, False, None

    def record():
        save(root / 'Reports/Native_Progress.json', report)

    try:
        client = Client(key)
        client.auth()
        character_class = 8
        client.send(0x36, native.CHARACTER.encode() + b'\0' + bytes([1, character_class, 0, 0, 0, 0, 0, 0, 0]))
        created = client.wait(0x3A)
        report['character_class'] = character_class
        characters = query(f'SELECT guid FROM acore_characters.characters WHERE account={aid};')
        assert characters, ('Character creation rejected', created.hex())
        guid = int(characters[0]['guid'])
        report['character_guid'] = guid
        client.login(guid)
        logged = True
        client.send(0x13D, struct.pack('<Q', guid))
        for command in ('.gm off', '.xp disable', '.modify phase 32768', '.go xyz -8949.95 -132.493 83.5312 0'):
            client.command(command)

        def claim(obj):
            return query('SELECT entry,experience FROM acore_characters.character_world_discovery '
                         f'WHERE guid={guid} AND spawn_id={obj["spawn_id"]};')

        def inventory(entry):
            client.command('.save')
            result = query('SELECT c.slot,i.guid,i.count,i.flags FROM acore_characters.character_inventory c '
                'JOIN acore_characters.item_instance i ON i.guid=c.item '
                f'WHERE c.guid={guid} AND c.bag=0 AND i.itemEntry={entry};')
            assert len(result) == 1, (entry, result)
            return result[0]

        def spawn(entry):
            existing = {v['guid'] for v in query(f'SELECT guid FROM gameobject WHERE id={entry};')}
            client.objects.pop(entry, None)
            client.command(f'.gobject add {entry} 2')
            values = [v for v in query(f'SELECT guid FROM gameobject WHERE id={entry} AND phaseMask={PHASE};')
                      if v['guid'] not in existing]
            assert len(values) == 1 and entry in client.objects, (entry, values, client.objects)
            obj = dict(entry=entry, spawn_id=int(values[0]['guid']), runtime_guid=client.objects[entry])
            report['spawns'].append(obj)
            record()
            return obj

        def denied(obj):
            start = len(client.packets)
            client.send(0x12E, struct.pack('<BIBI', 1, 3365, 0, 0x800) + native.packed(obj['runtime_guid']))
            body = client.wait(0x160)
            client.poll(.1)
            assert len(body) == 10, ('Claimed object reopened', obj, body.hex())
            assert any(b'already looted this World Discovery' in body for _, body in client.packets[start:])

        for obj_data in data['objects']:
            entry, level, reward = obj_data['entry'], obj_data['level'], obj_data['reward']
            if entry in completed:
                continue
            client.command(f'.character level {native.CHARACTER} {level}')
            client.send(0x5E, struct.pack('<IQ', entry, 0))
            body = client.wait(0x5F)
            assert struct.unpack_from('<II', body) == (entry, 3)
            obj = spawn(entry)
            loot = client.opening(obj['runtime_guid'])
            assert not claim(obj)
            expected = [v for v in data['loot'] if v['Entry'] == entry]
            assert {v['Item'] for v in expected if v['Chance'] == 100} <= {v['item'] for v in loot}
            assert {v['item'] for v in loot} <= {v['Item'] for v in expected}
            for item in loot:
                specification = next(v for v in expected if v['Item'] == item['item'])
                assert specification['MinCount'] <= item['count'] <= specification['MaxCount']
                start = len(client.packets)
                client.send(0x108, bytes([item['slot']]))
                client.wait(0x162, 5)
                client.poll(.1)
                packets = client.packets[start:]
                assert any(op == 0x162 for op, _ in packets), ('Loot rejected', entry, packets)
                assert not any(op == 0x112 for op, _ in packets)
            client.send(0x15F, struct.pack('<Q', obj['runtime_guid']))
            client.poll(.1)
            assert claim(obj) == [dict(entry=str(entry), experience='0')]
            client.command(f'.gobject respawn {obj["spawn_id"]}')
            denied(obj)
            report['objects'].append(dict(entry=entry, level=level, loot=loot,
                                          once_per_saved_spawn=True, xp_disable_respected=True))
            if reward:
                client.send(0x56, struct.pack('<I', entry))
                body = client.wait(0x58)
                header = struct.unpack_from('<22I', body, body.index(0, 16) + 4)
                assert header[10] == level and not header[2] & 0x08000000
                item = inventory(entry)
                assert int(item['flags']) & 1, ('Loot is not soulbound', entry, item)
                client.command('.unaura all')
                client.command('.cooldown')
                client.command('.modify hp 1000')
                client.command('.damage 600')
                if reward['kind'] in ('food', 'drink'):
                    client.send(0x101, struct.pack('<I', 1))
                    client.poll(.1)
                start = len(client.spells)
                client.use(item, reward['spell'], guid)
                assert reward['spell'] in client.spells[start:], ('Consumable cast failed', entry,
                    [(hex(op), body.hex()) for op, body in client.packets[-12:]])
                client.command('.save')
                remaining = query('SELECT COALESCE(SUM(count),0) AS n FROM acore_characters.item_instance '
                                  f'WHERE owner_guid={guid} AND itemEntry={entry};')[0]['n']
                if int(remaining) != int(item['count']) - 1:
                    client.poll(1)
                    client.command('.save')
                    remaining = query('SELECT COALESCE(SUM(i.count),0) AS n '
                        'FROM acore_characters.character_inventory c '
                        'JOIN acore_characters.item_instance i ON i.guid=c.item '
                        f'WHERE c.guid={guid} AND i.itemEntry={entry};')[0]['n']
                    report['consumption_diagnostic'] = dict(entry=entry, remaining=remaining,
                        inventory=query(f'SELECT * FROM acore_characters.item_instance WHERE guid={item["guid"]};'),
                        packets=[dict(op=hex(op), body=body.hex()) for op, body in client.packets[-20:]])
                assert int(remaining) == int(item['count']) - 1, (entry, item, remaining)
                report['consumables'].append(dict(entry=entry, spell=reward['spell'], usable_at_level=level,
                                                   soulbound=True, consumed_one=True))
            client.command('.unaura all')
            client.send(0x101, struct.pack('<I', 0))
            for item in loot:
                client.command(f'.additem {item["item"]} -{item["count"]}')
            record()
            if entry % 10 == 9:
                print('PASS: discovery band', obj_data['band'], flush=True)

        # A claim survives logout/login; experience still comes from the existing discovery system.
        if not report['spawns']:
            obj = spawn(996000)
            loot = client.opening(obj['runtime_guid'])
            for item in loot:
                client.send(0x108, bytes([item['slot']]))
                client.wait(0x162, 5)
            client.send(0x15F, struct.pack('<Q', obj['runtime_guid']))
            client.poll(.1)
            client.command(f'.gobject respawn {obj["spawn_id"]}')
        historical = report['spawns'][0]
        client.logout()
        logged = False
        client.sock.close()
        client = Client(key)
        client.auth()
        client.login(guid)
        logged = True
        client.command('.gm off')
        client.command('.modify phase 32768')
        denied(historical)
        report['relog_claim_preserved'] = True

        client.command('.xp enable')
        obj = spawn(996000)
        loot = client.opening(obj['runtime_guid'])
        client.send(0x108, bytes([loot[0]['slot']]))
        client.poll(.3)
        assert int(claim(obj)[0]['experience']) > 0
        report['normal_xp_awarded'] = int(claim(obj)[0]['experience'])
        client.send(0x15F, struct.pack('<Q', obj['runtime_guid']))
        client.poll(.1)

        # Use a private dummy and normal casts. GM "triggered" sets IGNORE_EFFECTS in this core.
        client.command(f'.character level {native.CHARACTER} 80')
        client.send(0x13D, struct.pack('<Q', guid))
        client.command('.learn 201')
        client.command('.additem 25')
        weapon = inventory(25)
        client.send(0x10A, bytes([255, int(weapon['slot'])]))
        client.poll(.3)
        client.command('.setskill 43 400 400')
        client.command('.cheat power on')
        client.command('.cheat cooldown on')
        assert int(inventory(25)['slot']) == 15, 'Test sword was not equipped in the main hand'
        report['equipped_test_weapon'] = 25
        before = {v['guid'] for v in query('SELECT guid FROM creature WHERE id=31146;')}
        client.command('.npc add 31146')
        values = [v for v in query(f'SELECT guid FROM creature WHERE id=31146 AND phaseMask={PHASE};')
                  if v['guid'] not in before]
        assert len(values) == 1 and 31146 in client.units, (values, client.units)
        report['creatures'].append(int(values[0]['guid']))
        target = client.units[31146]
        client.send(0x13D, struct.pack('<Q', target))
        client.command('.gm on')
        for rank in (55090, 55265, 55270, 55271):
            for attempt in range(8):
                client.command('.unaura 55078')
                client.command('.cast 55078')
                applied = [v for v in client.auras if v['target'] == target and v['spell'] == 55078][-1]
                client.poll(.3)
                start = len(client.ticks)
                cast_start, packet_start = len(client.cast_results), len(client.packets)
                client.command(f'.cast {rank}')
                results = [v for v in client.cast_results[cast_start:] if v['spell'] == rank]
                assert len(results) == 1, ('Scourge Strike failed to cast', rank,
                    [(hex(op), body.hex()) for op, body in client.packets[packet_start:] if op == 0x130])
                if target in results[0]['hits']:
                    break
                assert results[0]['misses'][0]['reason'] in (1, 3, 4), results
                assert not any(v['spell'] == 55078 for v in client.ticks[start:]), results
                report.setdefault('avoided_strikes', []).append(results[0])
            else:
                raise AssertionError(('No landed Scourge Strike in eight attempts', rank))
            client.poll(3.1)
            ticks = [v for v in client.ticks[start:] if v['spell'] == 55078 and v['target'] == target]
            assert len(ticks) >= 2, (rank, applied, ticks,
                [(hex(op), body.hex()) for op, body in client.packets[packet_start:]
                 if op in (0x130, 0x131, 0x132, 0x250, 0x24E, 0x496)])
            immediate, normal = ticks[:2]
            assert immediate['caster'] == guid and normal['caster'] == guid
            assert .4 < immediate['time'] - applied['time'] < 1.7
            assert 2.7 < normal['time'] - applied['time'] < 3.4
            assert immediate['damage'] > 0 and normal['damage'] > 0
            aura_updates = [v for v in client.auras if v['target'] == target and v['spell'] == 55078
                            and v['time'] > applied['time']]
            assert not aura_updates, ('Strike changed disease duration', rank, aura_updates)
            report['scourge'].append(dict(rank=rank, immediate_tick_after_apply=immediate['time'] - applied['time'],
                scheduled_tick_after_apply=normal['time'] - applied['time'], duration_unchanged=True,
                caster_owned_disease=True, damage=immediate['damage'], landed_attempt=attempt + 1))
        client.command('.unaura 55078')
        start = len(client.ticks)
        for attempt in range(8):
            cast_start = len(client.cast_results)
            client.command('.cast 55090')
            if any(v['spell'] == 55090 and target in v['hits'] for v in client.cast_results[cast_start:]):
                break
        else:
            raise AssertionError('No landed strike for the no-disease check')
        assert not any(v['spell'] == 55078 for v in client.ticks[start:]), 'Created disease damage without disease'
        report['scourge_without_disease_no_tick'] = True
        print('PASS: four Scourge Strike ranks; immediate damage, original tick schedule and duration.', flush=True)
    except Exception as error:
        failure = repr(error)
        report.update(failure=failure, traceback=traceback.format_exc())
        print(report['traceback'], flush=True)
    finally:
        errors = []
        if client and logged:
            for obj in report['spawns']:
                try:
                    if query(f'SELECT guid FROM gameobject WHERE guid={obj["spawn_id"]};'):
                        client.command(f'.gobject delete {obj["spawn_id"]}')
                except Exception as error:
                    errors.append(repr(error))
            for creature in report['creatures']:
                try:
                    client.command(f'.npc delete {creature}')
                except Exception as error:
                    errors.append(repr(error))
            try:
                client.logout()
                logged = False
            except Exception as error:
                errors.append(repr(error))
        if client and guid and not logged:
            try:
                client.send(0x38, struct.pack('<Q', guid))
                client.wait(0x3C)
            except Exception as error:
                errors.append(repr(error))
        if client:
            client.sock.close()
        if guid:
            for table, column in [('individualxp', 'CharacterGUID'), ('character_world_discovery', 'guid')]:
                query(f'DELETE FROM acore_characters.{table} WHERE {column}={guid};', xml=False)
        for table in ('account_data', 'account_tutorial'):
            query(f'DELETE FROM acore_characters.{table} WHERE accountId={aid};', xml=False)
        for table, column in [('account_access', 'id'), ('realmcharacters', 'acctid'), ('account', 'id')]:
            query(f'DELETE FROM acore_auth.{table} WHERE {column}={aid};', xml=False)
        report['cleanup_errors'] = errors
        report['cleanup_complete'] = not errors and not query(f'SELECT id FROM acore_auth.account WHERE id={aid};') \
            and (not guid or not query(f'SELECT guid FROM acore_characters.characters WHERE guid={guid};')) \
            and all(not query(f'SELECT guid FROM gameobject WHERE guid={v["spawn_id"]};') for v in report['spawns']) \
            and all(not query(f'SELECT guid FROM creature WHERE guid={v};') for v in report['creatures'])
        report['passed'] = not failure and report['cleanup_complete'] and len(report['objects']) == 40 \
            and len(report['consumables']) == 32 and len(report['scourge']) == 4
        save(root / 'Reports/Native_Validation.json', report)
    assert report['passed'], report.get('failure', report['cleanup_errors'])
    print('PASS: 40 loot pools, 32 item uses, soulbinding, saved claims, XP, Scourge Strike; fixtures removed.',
          flush=True)


if __name__ == '__main__':
    main()
