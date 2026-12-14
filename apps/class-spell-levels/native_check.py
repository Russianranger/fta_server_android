"""Verify the real multitrainer's level and previous-rank purchase gates."""
import argparse
import importlib.util
from pathlib import Path
import struct
import sys
import time
import traceback

from audit import OUT, REPO, save

sys.path.insert(0, str(REPO / 'apps/lightforged-warframe'))
import class_native_validation as base

REPORT = dict(passed=False, tests=[], cleanup=[], mode='Native build-12340 multitrainer purchases')
base.ROOT = OUT
base.REPORT = REPORT


class LevelClient(base.ClassClient):
    def receive(self):
        opcode, body = super().receive()
        if opcode == 0x12C:
            old, new = struct.unpack_from('<II', body)
            self.learned.discard(old)
            self.learned.add(new)
        return opcode, body


base.ClassClient = LevelClient


def check(label, evidence=None):
    REPORT['tests'].append(dict(test=label, evidence=evidence))
    save(OUT / ('Reports/Native_' + REPORT['mode_name'] + '_Progress.json'), REPORT)
    print('PASS:', label, flush=True)


def command(client, guid, text):
    client.select(guid)
    client.command(text)


def catalog(client, trainer, class_name):
    client.send(0x17B, struct.pack('<Q', trainer))
    body = client.wait(0x17D)
    guid, menu, _, count = struct.unpack_from('<QIII', body)
    assert guid == trainer and count
    at, choice = 20, None
    for _ in range(count):
        option, _, _, _ = struct.unpack_from('<IBBI', body, at)
        at += 10
        end = body.index(0, at)
        label = body[at:end].decode()
        at = body.index(0, end + 1) + 1
        if 'Train my ' + class_name + ' abilities' in label:
            choice = option
    assert choice is not None, (class_name, body.hex())
    client.send(0x17C, struct.pack('<QII', trainer, menu, choice))
    body = client.wait(0x1B1)
    count = struct.unpack_from('<I', body, 12)[0]
    return {struct.unpack_from('<I', body, 16 + i * 38)[0]:
            dict(state=body[20 + i * 38], level=body[33 + i * 38]) for i in range(count)}


def druid(before=False):
    with base.fixture(4, 11, 'Leveldruid') as (client, guid, spawn):
        trainer = spawn(601061)
        command(client, guid, '.modify money 10000000')
        command(client, guid, '.character level Leveldruid 16')
        listed = catalog(client, trainer, 'Druid')
        if before:
            assert all(listed[i]['level'] == 40 for i in (779, 780, 769))
            client.buy(trainer, 779, success=False)
            check('Reproduced Bear Swipe ranks 1-3 gated at 40', {i: listed[i] for i in (779, 780, 769)})
            return
        command(client, guid, '.character level Leveldruid 24')
        listed = catalog(client, trainer, 'Druid')
        assert listed[780]['state'] == 1
        client.buy(trainer, 780, success=False)
        check('Rank 2 still requires Rank 1 even at level 24')
        command(client, guid, '.learn 5487')
        for spell, level in ((779, 16), (780, 24), (769, 34)):
            command(client, guid, '.character level Leveldruid ' + str(level - 1))
            listed = catalog(client, trainer, 'Druid')
            assert listed[spell] == dict(state=1, level=level), listed[spell]
            client.buy(trainer, spell, success=False)
            check(str(spell) + ' rejected below level ' + str(level), listed[spell])
            command(client, guid, '.character level Leveldruid ' + str(level))
            listed = catalog(client, trainer, 'Druid')
            assert listed[spell] == dict(state=0, level=level), listed[spell]
            client.buy(trainer, spell)
            assert spell in client.learned
            check(str(spell) + ' purchased and learned at level ' + str(level), listed[spell])


def other(race, cls, name, class_name, targets):
    with base.fixture(race, cls, name) as (client, guid, spawn):
        trainer = spawn(601061)
        command(client, guid, '.modify money 10000000')
        for spell, level in targets:
            command(client, guid, '.character level ' + name + ' ' + str(level - 1))
            listed = catalog(client, trainer, class_name)
            assert listed[spell] == dict(state=1, level=level), listed.get(spell)
            client.buy(trainer, spell, success=False)
            check(class_name + ' ' + str(spell) + ' rejected below ' + str(level), listed[spell])
            command(client, guid, '.character level ' + name + ' ' + str(level))
            listed = catalog(client, trainer, class_name)
            assert listed[spell] == dict(state=0, level=level), listed.get(spell)
            client.buy(trainer, spell)
            assert spell in client.learned
            check(class_name + ' ' + str(spell) + ' purchased and learned at ' + str(level), listed[spell])


def shutdown():
    with base.fixture(1, 1, 'Levelstop') as (client, guid, spawn):
        client.command('.server shutdown 30')
    check('Graceful worldserver shutdown scheduled; disposable character removed')


def main(mode):
    REPORT['mode_name'] = mode
    if mode == 'before':
        druid(before=True)
    elif mode == 'shutdown':
        shutdown()
    else:
        druid()
        other(1, 8, 'Levelmage', 'Mage', ((30482, 45), (66, 60)))
        other(2, 7, 'Levelhorde', 'Shaman', ((2825, 60),))
        other(11, 7, 'Levelally', 'Shaman', ((32182, 60),))
    REPORT['passed'] = True


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('before', 'after', 'shutdown'))
    args = parser.parse_args()
    try:
        main(args.mode)
    except Exception:
        REPORT['failure'] = traceback.format_exc()
        raise
    finally:
        save(OUT / ('Reports/Native_' + args.mode + '.json'), REPORT)
