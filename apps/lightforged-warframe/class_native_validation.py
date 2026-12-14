"""Check the accompanying class changes using native packets and disposable characters."""
import argparse
from contextlib import contextmanager
import os
import struct
import time
import traceback

from native_validation import Client, ROOT, native, query, save, unpacked
from native_io import DBC, SERVER

REPORT = dict(passed=False, tests=[], cleanup=[], mode="Native build-12340 packets; no rendered client")


def check(label, evidence):
    REPORT["tests"].append(dict(test=label, evidence=evidence))
    save(ROOT / ("Reports/Native_" + REPORT["mode_name"] + "_Progress.json"), REPORT)
    print("PASS:", label, flush=True)


class ClassClient(Client):
    def __init__(self, key):
        super().__init__(key)
        self.learned = set()

    def receive(self):
        opcode, body = super().receive()
        if opcode == 0x12B:
            self.learned.add(struct.unpack_from("<I", body)[0])
        if opcode == 0x203:
            self.learned.discard(struct.unpack_from("<I", body)[0])
        if opcode == 0x250:
            _, at = unpacked(body)
            _, at = unpacked(body, at)
            absorb, resist = struct.unpack_from("<II", body, at + 13)
            self.damage[-1].update(absorb=absorb, resist=resist)
        return opcode, body

    def cast_unit(self, spell, target):
        self.select(target)
        self.send(0x12E, struct.pack("<BIBI", 1, spell, 0, 2) + native.packed(target))
        self.poll(.4)

    def float_field(self, guid, index):
        return struct.unpack("<f", struct.pack("<I", self.field(guid, index)))[0]

    def trainer(self, guid):
        self.send(0x1B0, struct.pack("<Q", guid))
        body = self.wait(0x1B1)
        count = struct.unpack_from("<I", body, 12)[0]
        return {struct.unpack_from("<I", body, 16 + i * 38)[0]:
                dict(state=body[20 + i * 38], level=body[33 + i * 38],
                     previous=struct.unpack_from("<I", body, 42 + i * 38)[0]) for i in range(count)}

    def buy(self, trainer, spell, success=True):
        start = len(self.packets)
        self.send(0x1B2, struct.pack("<QI", trainer, spell))
        self.poll(.6)
        replies = [(op, body) for op, body in self.packets[start:] if op in (0x1B3, 0x1B4)]
        assert replies and replies[-1][0] == (0x1B3 if success else 0x1B4), (spell, replies)


@contextmanager
def fixture(race, character_class, name):
    # This disposable DK account uses the configured bot exemption from account progression.
    account = ("RNDBOT" if character_class == 6 else "") + "CLASSFIX" + str(character_class) + "20261012"
    native.ACCOUNT = account
    assert not query(f"SELECT id FROM acore_auth.account WHERE username='{account}';")
    key = os.urandom(40)
    aid = int(query("INSERT INTO acore_auth.account (username,salt,verifier,session_key,os,expansion) VALUES "
        f"('{account}',UNHEX('{os.urandom(32).hex()}'),UNHEX('{os.urandom(32).hex()}'),"
        f"UNHEX('{key.hex()}'),'Win',2);SELECT LAST_INSERT_ID() AS id;")[0]["id"])
    query(f"INSERT INTO acore_auth.account_access (id,gmlevel,RealmID) VALUES ({aid},4,-1);", xml=False)
    if character_class == 6:
        query("INSERT INTO acore_auth.rbac_account_permissions (accountId,permissionId,granted,realmId) "
              f"VALUES ({aid},18,1,-1);", xml=False)
    client, guid, logged, creatures = None, None, False, []
    try:
        client = ClassClient(key)
        client.auth()
        client.send(0x36, name.encode() + b"\0" + bytes([race, character_class, 0, 0, 0, 0, 0, 0, 0]))
        result = client.wait(0x3A)
        rows = query(f"SELECT guid FROM acore_characters.characters WHERE account={aid};")
        assert len(rows) == 1, ("Character creation", result.hex())
        guid = int(rows[0]["guid"])
        if character_class == 6:
            query("UPDATE acore_characters.characters SET map=0,zone=12,position_x=-9515,position_y=-246,"
                  f"position_z=60,orientation=0 WHERE guid={guid} AND account={aid};", xml=False)
        client.login(guid)
        logged = True
        client.select(guid)
        phase = 1 << (12 + character_class % 3)
        for command in (".gm off", ".xp disable", f".modify phase {phase}", ".go xyz -9515 -246 60 0",
                        f".character level {name} 80", ".cheat god on"):
            client.command(command)
        start = len(client.packets)
        client.command(".gps")
        assert any(op == 0x96 and b"Map: 0 (" in body for op, body in client.packets[start:]), \
               "Fixture failed to enter Eastern Kingdoms"

        def spawn(entry, x=-9513, y=-246, z=60):
            client.command(f".go xyz {x} {y} {z} 0")
            client.command(f".npc add temp {entry}")
            assert entry in client.units, entry
            creature = client.units[entry]
            creatures.append(creature)
            client.command(".go xyz -9515 -246 60 0")
            return creature

        REPORT["active_fixture"] = dict(account=aid, character=guid, character_class=character_class)
        save(ROOT / ("Reports/Native_" + REPORT["mode_name"] + "_Progress.json"), REPORT)
        yield client, guid, spawn
    except Exception:
        if client:
            REPORT["diagnostic_casts"] = client.cast_results[-35:]
            REPORT["diagnostic_packets"] = [(hex(op), body.hex()) for op, body in client.packets
                                             if op in (0x130, 0x132, 0x1B3, 0x1B4)][-35:]
            REPORT["diagnostic_chat"] = [body.decode("utf-8", errors="replace") for op, body in client.packets
                                         if op == 0x96][-25:]
        raise
    finally:
        errors = []
        if client and logged:
            for creature in creatures:
                try:
                    client.select(creature)
                    client.command(".npc delete")
                except Exception as error:
                    errors.append(repr(error))
            try:
                client.logout()
                logged = False
            except Exception as error:
                errors.append(repr(error))
        if client and guid and not logged:
            try:
                client.send(0x38, struct.pack("<Q", guid))
                client.wait(0x3C)
                client.poll(.8)
            except Exception as error:
                errors.append(repr(error))
        if client:
            client.sock.close()
        for _ in range(30):
            if not query(f"SELECT guid FROM acore_characters.characters WHERE account={aid};"):
                break
            time.sleep(.1)
        assert not query(f"SELECT guid FROM acore_characters.characters WHERE account={aid};"), errors
        for table, column in (("individualxp", "CharacterGUID"), ("character_world_discovery", "guid")):
            query(f"DELETE FROM acore_characters.{table} WHERE {column}={guid or 0};", xml=False)
        for table in ("account_data", "account_tutorial"):
            query(f"DELETE FROM acore_characters.{table} WHERE accountId={aid};", xml=False)
        for table, column in (("rbac_account_permissions", "accountId"), ("account_access", "id"),
                              ("realmcharacters", "acctid"), ("account", "id")):
            query(f"DELETE FROM acore_auth.{table} WHERE {column}={aid};", xml=False)
        REPORT["cleanup"].append(dict(account=aid, character=guid, complete=not errors, errors=errors))
        assert not errors, errors


def moonfire():
    with fixture(4, 11, "Moonformtest") as (client, guid, spawn):
        dummy = spawn(31146)
        client.select(guid)
        for spell in (768, 5487, 8921, 26988):
            client.command(f".learn {spell}")
        client.command(".modify mana 10000")
        for form, state in ((768, 1), (5487, 5), (9634, 8)):
            if form == 9634:
                client.select(guid)
                client.command(".learn 9634")
            for old in (768, 5487, 9634):
                client.select(guid)
                client.command(f".unaura {old}")
            client.cast_unit(form, guid)
            client.poll(1.2)
            assert client.field(guid, 122) >> 24 == state
            for spell in (8921, 26988):
                start = len(client.cast_results)
                client.cast_unit(spell, dummy)
                client.poll(1.2)
                results = [v for v in client.cast_results[start:] if v["spell"] == spell]
                assert results and (dummy in results[-1]["hits"] or any(
                    miss["target"] == dummy and miss["reason"] in (1, 2) for miss in results[-1]["misses"])), \
                    (form, spell, results)
                assert client.field(guid, 122) >> 24 == state, (form, "Moonfire removed form")
            check("Moonfire casts without leaving form " + str(state), dict(form=form, ranks=[8921, 26988]))


def earthquake():
    with fixture(2, 7, "Quaketalent") as (client, guid, spawn):
        trainer = spawn(986)
        client.select(guid)
        client.command(".modify money 100000000")
        listed = client.trainer(trainer)
        assert 883258 not in listed and listed[51490]["state"] == 0
        assert all(listed[spell]["state"] == 1 for spell in range(883259, 883263))
        client.buy(trainer, 883259, False)
        client.buy(trainer, 51490)
        check("Thunderstorm trains without a talent; Earthquake upgrades are blocked without it", listed[883259])
        client.send(0x251, struct.pack("<II", 2053, 0))
        client.poll(.5)
        assert 883258 not in client.learned
        talents = DBC("Talent", (SERVER / "Data/dbc/Talent.dbc").read_bytes())
        candidates = sorted((r for r in talents.rows.values() if r["TabID"] == 261 and r["ID"] != 2053),
                            key=lambda r: (r["TierID"], r["ID"]))
        spent, learned = 0, {}
        for row in candidates:
            if spent == 50:
                break
            if row["TierID"] * 5 > spent:
                continue
            if row["PrereqTalent[0]"] and learned.get(row["PrereqTalent[0]"], 0) <= row["PrereqRank[0]"]:
                continue
            count = min(sum(row[f"SpellRank[{i}]"] != 0 for i in range(5)), 50 - spent)
            client.send(0x251, struct.pack("<II", row["ID"], count - 1))
            client.poll(.2)
            learned[row["ID"]] = count
            spent += count
        assert spent == 50, (spent, learned)
        client.send(0x251, struct.pack("<II", 2053, 0))
        client.poll(.6)
        assert 883258 in client.learned, "Capstone failed after 50 Elemental points"
        for spell, level in zip(range(883259, 883263), (65, 70, 75, 80)):
            listed = client.trainer(trainer)
            assert listed[spell] == dict(state=0, level=level, previous=spell - 1), listed[spell]
            client.buy(trainer, spell)
            assert spell in client.learned, spell
        check("Earthquake capstone and all four trainer upgrades learn through native packets",
              dict(points=50, levels=[65, 70, 75, 80], spells=list(range(883258, 883263))))
        client.select(guid)
        client.command(".reset talents Quaketalent")
        listed = client.trainer(trainer)
        states = {spell: listed[spell] for spell in range(883259, 883263)}
        assert all(row["state"] == 1 for row in states.values()), states
        assert listed[51490]["state"] == 2
        client.buy(trainer, 883262, False)
        check("Talent reset removes Earthquake ranks and blocks training while retaining Thunderstorm", True)


def main(mode):
    REPORT["mode_name"] = mode
    try:
        {"moonfire": moonfire, "earthquake": earthquake, "dk": death_knight}[mode]()
        REPORT["passed"] = True
    except Exception as error:
        REPORT.update(failure=repr(error), traceback=traceback.format_exc())
        print(REPORT["traceback"], flush=True)
        raise
    finally:
        save(ROOT / ("Reports/Native_" + mode + ".json"), REPORT)


def death_knight():
    from dk_native_validation import test
    test(fixture, check)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("moonfire", "earthquake", "dk"))
    main(parser.parse_args().mode)
