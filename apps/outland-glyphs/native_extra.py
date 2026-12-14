"""Additional real combat and party-healing checks for the Outland glyphs."""
import argparse
import statistics
import struct
import time
import traceback

from catalog import HELPERS, ROOT
from native_check import base, check, durable, party, REPORT, setup
from glyph_common import save


def shaman():
    with base.fixture(11, 7, 'Olshaman') as (client, guid, spawn):
        setup(client, guid, (974, 883258), ('EARTHEN_SHELTER', 'CONTROLLED_FAULTS'))
        target = spawn(38, x=-9512)
        durable(client, target)
        client.command_on(guid, '.cheat god off')
        client.command_on(guid, '.modify hp 100000')
        client.cast_unit(974, guid)
        client.command_on(target, '.damage 1')
        client.poll(26)
        shield = client.aura(guid, HELPERS['EARTHEN_ABSORB'])
        # Record the application packet even if its five-second duration has just elapsed.
        events = []
        for opcode, body in client.packets:
            if opcode == 0x496:
                recipient, at = base.unpacked(body)
                _, spell = struct.unpack_from('<BI', body, at)
                if recipient == guid and spell == HELPERS['EARTHEN_ABSORB']:
                    events.append(body.hex())
        assert events and not client.aura(guid, 974), (shield, client.heals[-12:])
        check('Earthen Shelter applies on the final real Earth Shield healing charge',
              shield=shield, applications=events,
              heals=[h for h in client.heals if h['spell'] == 379])
        client.command_on(guid, '.cheat god on')
        client.poll(1.3)
        client.cast(883258, destination=(-9512, -246, 60))
        client.poll(2)
        slow = client.aura(target, HELPERS['FAULTS_SLOW'], guid)
        assert slow, client.cast_results[-10:]
        assert not client.aura(target, 979503), 'Random Earthquake knockdown occurred with Controlled Faults'
        client.poll(10.5)
        assert not client.aura(target, HELPERS['FAULTS_SLOW'], guid)
        check('Controlled Faults applies its owned slow and removes it after Earthquake ends', slow=slow)


def warlock():
    with base.fixture(1, 9, 'Outlandhaunt') as (client, guid, spawn):
        setup(client, guid, (48181, 30146, 47193, 601418),
              ('RETURNING_HAUNT', 'EMPOWERED_BOND', 'LEGIONS_ADVANCE', 'CONCENTRATED_SEED'))
        with party(client, guid) as (friend, ally):
            friend.command_on(ally, '.go xyz -9512 -246 60 0')
            friend.command_on(ally, '.debug setvalue 24 1000')
            target = spawn(31146, x=-9502)
            client.cast_unit(48181, target)
            client.poll(16)
            returned = [h for h in client.heals if h['spell'] == 48210]
            shared = [h for h in client.heals if h['spell'] == HELPERS['RETURNED_HEAL'] and h['target'] == ally]
            assert returned and shared and shared[-1]['amount'] == int(returned[-1]['excess'] * .25), \
                (returned, shared, client.cast_results[-12:])
            check('Returning Haunt heals a nearby injured party member from actual return overhealing',
                  returned=returned, shared=shared)
        client.command_on(guid, '.additem 6265 2')
        client.cast_unit(30146, guid)
        client.poll(11)
        pets = [bar for bar in client.bars if bar['guid'] >> 48 == 0xF140]
        assert pets, client.cast_results[-12:]
        pet = pets[-1]
        client.cast_unit(47193, pet['guid'])
        bond = client.aura(guid, HELPERS['BOND_DEFENSE'])
        assert bond and bond['maximum'] == 6000, (bond, client.cast_results[-10:])
        check('Empowered Bond adds six seconds of owner protection to Demonic Empowerment', bond=bond)
        target = spawn(31146, x=-9496)
        intercept = next((s for s in pet['spells'] if s in (30151, 47995, 47996)), None)
        cleave = next((s for s in pet['spells'] if s in (30213, 30219, 30223, 47994)), None)
        assert intercept and cleave, pet
        client.send(0x2F3, struct.pack('<QIB', pet['guid'], cleave, 0))
        client.send(0x175, struct.pack('<QIQ', pet['guid'], 0x06000000, 0))
        client.poll(.3)
        for attempt in range(3):
            if attempt:
                client.send(0x175, struct.pack('<QIQ', pet['guid'], 0x07000001, 0))
                client.poll(31)
            client.send(0x1F0, struct.pack('<QBIBI', pet['guid'], 1, intercept, 0, 2) + base.native.packed(target))
            client.poll(2)
            ready = client.aura(pet['guid'], HELPERS['LEGION_READY'])
            cooldown = client.aura(pet['guid'], HELPERS['LEGION_COOLDOWN'])
            if ready and cooldown:
                break
        assert ready and cooldown, (ready, cooldown, client.cast_results[-12:])
        client.send(0x1F0, struct.pack('<QBIBI', pet['guid'], 1, cleave, 0, 2) + base.native.packed(target))
        client.poll(1)
        assert not client.aura(pet['guid'], HELPERS['LEGION_READY'])
        check("Legion's Advance arms after actual Intercept impact and is spent by Cleave",
              pet=pet, ready=ready, cooldown=cooldown)
        near = spawn(31146, x=-9500, y=-241)
        # Training dummies have 2.5 yards of combat reach, which area targeting includes.
        far = spawn(31146, x=-9500, y=-225.5)
        client.command_on(guid, '.aura 51040')  # Existing QATest spell-power aura reduces base-roll noise.
        cases = {}
        for glyphed in (False, True):
            client.command_on(guid, '.aura 985113' if glyphed else '.unaura 985113')
            start = len(client.damage)
            for _ in range(4):
                client.poll(1.3)
                client.cast(601418, destination=(-9500, -241, 60))
                client.poll(.7)
            hits = [h for h in client.damage[start:] if h['spell'] == 601418]
            assert any(h['target'] == near for h in hits), (hits, client.cast_results[-8:])
            assert any(h['target'] == far for h in hits) != glyphed, (glyphed, hits)
            cases[glyphed] = [h['damage'] + h['resist'] + h['absorb'] for h in hits
                             if h['target'] == near and not h['critical']]
        ratio = statistics.mean(cases[True]) / statistics.mean(cases[False])
        assert abs(ratio - 1.15) < .035, (cases, ratio)
        check('Concentrated Seed increases explosion damage by 15% and shrinks its radius from 15 to 12 yards',
              damage_samples=cases, ratio=ratio, rejected_distance=15.5, target_combat_reach=2.5)


def patient():
    with base.fixture(4, 11, 'Olpatient') as (client, guid, spawn):
        setup(client, guid, (9634, 48480), ())
        client.command_on(guid, '.aura 33851')
        client.cast_unit(9634, guid)
        client.command_on(guid, '.cheat god off')
        client.command_on(guid, '.modify hp 1000000')
        target = spawn(38, x=-9513)
        durable(client, target)
        client.command_on(target, '.debug setvalue 54 80')
        for field in (70, 71):
            client.command_on(target, f'.debug setvalue {field} 1000.0')
        for glyphed, rate, expected in ((False, .25, 1), (True, .15, 2)):
            client.command_on(guid, '.aura 985100' if glyphed else '.unaura 985100')
            client.command_on(target, '.aura 10308')
            client.command_on(guid, '.aura 979630')
            start = len(client.melee)
            client.cast_unit(48480, target)
            client.send(0x141, struct.pack('<Q', target))
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline and not client.aura(target, 979631, guid):
                client.poll(.1)
            assert client.aura(target, 979631, guid), client.cast_results[-12:]
            client.send(0x142)
            client.command_on(target, '.unaura 10308')
            deadline = time.monotonic() + 14
            hits = []
            while time.monotonic() < deadline:
                client.poll(.05)
                hits = [h for h in client.melee[start:] if h['attacker'] == target and
                        h['target'] == guid and h['absorbed'] > 0]
                if len(hits) >= expected and not client.aura(target, 979631, guid):
                    break
            assert len(hits) == expected and not client.aura(target, 979631, guid), (hits, client.melee[-12:])
            for hit in hits:
                assert abs(hit['absorbed'] - int((hit['damage'] + hit['absorbed']) * rate)) <= 1, hit
            check('Patient Claws real Maul protection, glyphed=' + str(glyphed),
                  expected_attacks=expected, reduction=rate, hits=hits)


def intervene():
    with base.fixture(1, 1, 'Olintervene') as (client, guid, spawn):
        setup(client, guid, (71, 3411), ('INTERVENING_GUARD',))
        client.cast_unit(71, guid)
        with party(client, guid) as (friend, ally):
            target = spawn(38, x=-9452, y=62, z=56)
            durable(client, target)
            client.command_on(guid, '.go xyz -9465 62 56 0')
            friend.command_on(ally, '.go xyz -9453 62 56 0')
            for connection, identity in ((client, guid), (friend, ally)):
                connection.command_on(identity, '.modify hp 100000')
                connection.command_on(identity, '.cheat god off')
            client.command_on(target, '.aura 46968')
            friend.command_on(target, '.damage 1')
            client.cast_unit(3411, ally)
            protection = client.aura(ally, 3411, guid)
            assert protection, client.cast_results[-10:]
            client.command_on(target, '.unaura 46968')
            deadline = time.monotonic() + 6
            shield = None
            while time.monotonic() < deadline:
                client.poll(.1)
                shield = client.aura(ally, HELPERS['INTERVENING_ABSORB'], guid)
                if shield:
                    break
            assert shield and shield['maximum'] == 6000, (shield, client.melee[-12:])
            assert any(h['attacker'] == target and h['target'] == guid for h in client.melee)
            check('Intervening Guard shields the protected ally after a real redirected melee attack',
                  intervene=protection, shield=shield,
                  intercepted=[h for h in client.melee if h['attacker'] == target and h['target'] == guid])


def main(mode):
    failure = None
    try:
        globals()[mode]()
        assert REPORT['cleanup'] and all(c['complete'] for c in REPORT['cleanup'])
        REPORT.update(passed=True, cleanup_complete=True)
    except Exception:
        failure = traceback.format_exc()
        REPORT['error'] = failure
    finally:
        save(ROOT / ('Reports/Native_Extra_' + mode + '.json'), REPORT)
    if failure:
        raise AssertionError(failure)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('shaman', 'warlock', 'patient', 'intervene'))
    main(parser.parse_args().mode)
