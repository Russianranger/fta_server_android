"""Test ordinary chest opening and pickup using disposable build-12340 world sessions."""
import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import struct
import sys
import traceback
import zlib

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "apps/dk-tier6"))
from verify_database import connect
sys.path.insert(0, str(REPO / "apps/world-discoveries"))
from common import save
from native_smoke import Client as BaseClient, unpacked
import protocol as native

ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Horseman_Chest_Opening_20261012")
ENTRIES = tuple(range(910950, 910959))
ACCOUNT = "WARDROBEOPEN20261012"
REPORT = dict(passed=False, tests=[], cleanup=[], rendered=False)


def query(sql, args=()):
    with connect() as db, db.cursor() as cursor:
        cursor.execute(sql, args)
        result = cursor.fetchall()
        db.commit()
        return result


def check(label, evidence):
    REPORT["tests"].append(dict(test=label, evidence=evidence))
    save(ROOT / ("Native_" + REPORT["mode"] + "_Progress.json"), REPORT)
    print("PASS:", label, flush=True)


class Client(BaseClient):
    def receive(self):
        opcode, body = super().receive()
        if opcode in (0xA9, 0x1F6):
            data = zlib.decompress(body[4:]) if opcode == 0x1F6 else body
            for at in range(4, len(data) - 3):
                if data[at] not in (2, 3):
                    continue
                try:
                    guid, end = unpacked(data, at + 1)
                    entry = (guid >> 24) & 0xffffff
                    if guid >> 48 == 0xF110 and data[end] == 5 and entry in (*ENTRIES, 2843):
                        self.objects[entry] = guid
                except (IndexError, struct.error):
                    pass
        return opcode, body

    def select(self, guid):
        self.send(0x13D, struct.pack("<Q", guid))

    def open_chest(self, guid, invalid=False):
        start = len(self.packets)
        self.send(0x12E, struct.pack("<BIBI", 1, 3365, 0, 0x800) + native.packed(guid))
        if invalid:
            body = self.wait(0x130, 5)
            assert struct.unpack_from("<IB", body, 1) == (3365, 12), body.hex()
            self.poll(.1)
            assert not any(op == 0x160 for op, _ in self.packets[start:])
            return []
        body = self.wait(0x160, 10)
        assert len(body) >= 14 and struct.unpack_from("<Q", body)[0] == guid, body.hex()
        assert not any(op == 0x130 for op, _ in self.packets[start:])
        count = body[13]
        assert len(body) == 14 + 22 * count, body.hex()
        return [dict(slot=body[14 + i * 22], item=struct.unpack_from("<I", body, 15 + i * 22)[0],
                     count=struct.unpack_from("<I", body, 19 + i * 22)[0]) for i in range(count)]


@contextmanager
def character(sex):
    native.ACCOUNT = ACCOUNT
    assert not query("SELECT id FROM acore_auth.account WHERE username=%s", (ACCOUNT,))
    key = os.urandom(40)
    with connect() as db, db.cursor() as cursor:
        cursor.execute("INSERT INTO acore_auth.account (username,salt,verifier,session_key,os,expansion) "
                       "VALUES (%s,%s,%s,%s,'Win',2)", (ACCOUNT, os.urandom(32), os.urandom(32), key))
        account = cursor.lastrowid
        cursor.execute("INSERT INTO acore_auth.account_access (id,gmlevel,RealmID) VALUES (%s,4,-1)", (account,))
        db.commit()
    client, guid, logged = None, None, False
    try:
        client = Client(key)
        client.auth()
        name = "Chestverify"
        client.send(0x36, name.encode() + b"\0" + bytes([1, 8, sex, 0, 0, 0, 0, 0, 0]))
        result = client.wait(0x3A)
        rows = query("SELECT guid FROM acore_characters.characters WHERE account=%s", (account,))
        assert len(rows) == 1, result.hex()
        guid = rows[0]["guid"]
        client.login(guid)
        logged = True
        client.select(guid)
        for command in (".gm off", ".xp disable", ".modify phase 32768", ".go xyz -9515 -246 60 0",
                        ".character level Chestverify 80", ".cheat god on"):
            client.command(command)
        yield client, guid
    finally:
        if client and logged:
            client.command(".gm on")
            client.command(".go xyz -9515 -246 60 0")
            client.logout()
            logged = False
        if client and guid and not logged:
            client.send(0x38, struct.pack("<Q", guid))
            client.wait(0x3C)
            client.poll(1)
        if client:
            client.sock.close()
        assert not query("SELECT guid FROM acore_characters.characters WHERE account=%s", (account,))
        with connect() as db, db.cursor() as cursor:
            for table, column, value in (
                ("acore_characters.individualxp", "CharacterGUID", guid or 0),
                ("acore_characters.character_world_discovery", "guid", guid or 0),
                ("acore_characters.account_data", "accountId", account),
                ("acore_characters.account_tutorial", "accountId", account),
                ("acore_characters.custom_unlocked_appearances", "account_id", account),
                ("acore_auth.account_access", "id", account),
                ("acore_auth.realmcharacters", "acctid", account),
                ("acore_auth.account", "id", account)):
                cursor.execute(f"DELETE FROM {table} WHERE {column}=%s", (value,))
            db.commit()
        REPORT["cleanup"].append(dict(account=account, character=guid, complete=True))


def expected_items(entry, sex):
    rows = query("SELECT l.Item, c.ConditionValue1 AS sex FROM gameobject_loot_template l "
                 "LEFT JOIN conditions c ON c.SourceTypeOrReferenceId=4 AND c.SourceGroup=l.Entry "
                 "AND c.SourceEntry=l.Item AND c.ConditionTypeOrReference=20 "
                 "WHERE l.Entry=%s AND l.Chance=100 AND l.LootMode=1", (entry,))
    return {row["Item"] for row in rows if row["sex"] is None or row["sex"] == sex}


def pickup(client, player, chest, items):
    if items:
        item = items[0]
        sql = ("SELECT COALESCE(SUM(i.count),0) AS count FROM acore_characters.character_inventory c "
               "JOIN acore_characters.item_instance i ON i.guid=c.item WHERE c.guid=%s AND i.itemEntry=%s")
        before = int(query(sql, (player, item["item"]))[0]["count"])
        client.send(0x108, bytes([item["slot"]]))
        client.wait(0x162, 5)
        client.command(".save")
        after = int(query(sql, (player, item["item"]))[0]["count"])
        assert after == before + item["count"], (item, before, after)
    client.send(0x15F, struct.pack("<Q", chest))
    client.poll(.1)


def death_reward(client, player, sex, entry, position, village=False):
    client.command(".go xyz " + position)
    before = dict(client.objects)
    client.command(f".npc add temp {entry}")
    assert entry in client.units, (entry, client.units)
    client.select(client.units[entry])
    if village:
        client.command(".npc do 235431")
    client.command(".die")
    client.poll(1)
    rewards = [(chest_entry, guid) for chest_entry, guid in client.objects.items()
               if chest_entry in ENTRIES and before.get(chest_entry) != guid]
    assert len(rewards) == 1, (entry, rewards)
    chest_entry, chest = rewards[0]
    items = client.open_chest(chest)
    assert {row["item"] for row in items} == expected_items(chest_entry, sex), (entry, items)
    pickup(client, player, chest, items)
    check("Village Shade reward opens after corpse removal" if village else
          "Scarlet Monastery Horseman reward opens after corpse removal",
          dict(creature=entry, chest=chest_entry, items=items, final_death_forced=True))


def main(mode):
    REPORT["mode"] = mode
    sexes = (0,) if mode in ("before", "shutdown") else (0, 1)
    for sex in sexes:
        with character(sex) as (client, player):
            if mode == "shutdown":
                client.command(".server shutdown 45")
                check("Graceful worldserver restart scheduled", True)
                continue
            if mode == "after":
                versions = [struct.unpack_from("<I", body)[0] for op, body in client.packets if op == 0x4AB]
                assert versions and versions[-1] >= 18, versions
                check("Worldserver requests refreshed client caches", dict(sex=sex, version=versions[-1]))
            client.command(".gobject add temp 2843 120")
            chest = client.objects[2843]
            loot = client.open_chest(chest)
            assert loot
            client.send(0x15F, struct.pack("<Q", chest))
            client.poll(.1)
            check("Ordinary Battered Chest opens with normal player permissions", dict(sex=sex))
            for entry in ENTRIES:
                client.send(0x5E, struct.pack("<IQ", entry, 0))
                template = client.wait(0x5F)
                assert struct.unpack_from("<II", template) == (entry, 3), template.hex()
                at = 12
                for _ in range(7):
                    at = template.index(0, at) + 1
                assert struct.unpack_from("<I", template, at)[0] == (0 if mode == "before" else 57)
                client.command(f".gobject add temp {entry} 120")
                chest = client.objects[entry]
                items = client.open_chest(chest, invalid=mode == "before")
                if mode != "before":
                    assert {row["item"] for row in items} == expected_items(entry, sex), (entry, sex, items)
                    pickup(client, player, chest, items)
                check(("Reproduced invalid-target failure" if mode == "before" else "Opened wardrobe and verified pickup")
                      + f" {entry}", dict(sex=sex, items=items))
            if mode == "after" and sex == 1:
                death_reward(client, player, sex, 23682, "1754 1346 17.5 189")
                death_reward(client, player, sex, 23543, "-9445.1 63.27 58.16 0", village=True)
    REPORT["passed"] = True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("before", "after", "shutdown"))
    arguments = parser.parse_args()
    try:
        main(arguments.mode)
    except Exception:
        REPORT["failure"] = traceback.format_exc()
        raise
    finally:
        save(ROOT / ("Native_" + arguments.mode + ".json"), REPORT)
