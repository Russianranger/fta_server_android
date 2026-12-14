"""Exercise saved discoveries and equipped trinkets through real build-12340 game sessions."""
import argparse
from contextlib import contextmanager
import os
import re
import struct
import sys
import time
import traceback
import zlib

from support import FIRST, LAST, REPO, ROOT, SERVERS, connect, load, module, query, save

sys.path.insert(0, str(REPO / "apps/lightforged-warframe"))
vehicle = module("discovery_vehicle_protocol", REPO / "apps/lightforged-warframe/native_validation.py")
native, unpacked = vehicle.native, vehicle.unpacked
ACCOUNT, NAME, PHASE = "WD60X20261013", "Wdxcheck", 32768
native.ACCOUNT = ACCOUNT
REPORT = dict(mode="Native build-12340 game packets; rendered WoW client unverified",
              passed=False, discoveries=[], equipment=[], trinkets=[], spawns=[], cleanup_complete=False)


class Client(vehicle.Client):
    def __init__(self, key):
        super().__init__(key)
        self.utility, self.speeds = [], []
        self.logged_guid = None

    def login(self, guid):
        super().login(guid)
        self.logged_guid = guid

    def logout(self):
        super().logout()
        self.logged_guid = None

    def wait(self, opcode, timeout=15):
        return super().wait(opcode, 60 if opcode == 0x1EE else timeout)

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
                    if guid >> 48 == 0xF110 and data[end] == 5 and FIRST <= entry <= LAST:
                        self.objects[entry] = guid
                except (IndexError, struct.error):
                    pass
        if opcode in (0x150, 0x151):
            target, at = unpacked(body)
            caster, at = unpacked(body, at)
            spell = struct.unpack_from("<I", body, at)[0]
            amount = struct.unpack_from("<I", body, at + (4 if opcode == 0x150 else 8))[0]
            self.utility.append(dict(opcode=opcode, target=target, spell=spell, amount=amount))
        if opcode == 0xE2:
            target, at = unpacked(body)
            counter = struct.unpack_from("<I", body, at)[0]
            speed = struct.unpack_from("<f", body, at + 5)[0]
            self.speeds.append(speed)
            self.send(0xE3, native.packed(target) + struct.pack("<I", counter) + self.movement() +
                      struct.pack("<f", speed))
        return opcode, body


def record():
    save(ROOT / "Reports/Native_Progress.json", REPORT)


def write(sql, args=None):
    with connect() as db, db.cursor() as cursor:
        cursor.execute(sql, args)
        identity = cursor.lastrowid
        db.commit()
        return identity


@contextmanager
def fixture():
    assert not query("SELECT id FROM acore_auth.account WHERE username=%s", (ACCOUNT,))
    key = os.urandom(40)
    aid = write("INSERT INTO acore_auth.account (username,salt,verifier,session_key,os,expansion) "
                "VALUES (%s,%s,%s,%s,'Win',2)", (ACCOUNT, os.urandom(32), os.urandom(32), key))
    write("INSERT INTO acore_auth.account_access (id,gmlevel,RealmID) VALUES (%s,4,-1)", (aid,))
    client, guid, logged = None, None, False
    REPORT["account"] = aid
    record()
    try:
        client = Client(key)
        client.auth()
        client.send(0x36, NAME.encode() + b"\0" + bytes([1, 2, 0, 0, 0, 0, 0, 0, 0]))
        response = client.wait(0x3A)
        rows = query("SELECT guid FROM acore_characters.characters WHERE account=%s", (aid,))
        assert len(rows) == 1, ("Character creation", response.hex())
        guid = rows[0]["guid"]
        REPORT["character"] = guid
        client.login(guid)
        logged = True
        client.select(guid)
        for command in (".gm off", ".xp disable", f".modify phase {PHASE}", ".go xyz -9515 -246 60 0"):
            client.command(command)
        yield client, guid
    except Exception:
        if client:
            REPORT["diagnostic"] = dict(packets=[(hex(op), body.hex()) for op, body in client.packets[-25:]],
                chat=[body.decode("utf-8", errors="replace") for op, body in client.packets if op == 0x96][-15:])
        raise
    finally:
        errors = []
        logged = bool(client and client.logged_guid)
        if client and logged:
            for obj in REPORT["spawns"]:
                try:
                    client.command(f".gobject delete {obj['spawn_id']}")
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
        assert not query("SELECT guid FROM acore_characters.characters WHERE account=%s", (aid,)), errors
        assert not query("SELECT guid FROM gameobject WHERE guid IN (" +
                         ",".join(str(v["spawn_id"]) for v in REPORT["spawns"]) + ")") if REPORT["spawns"] else True
        for table, column, identity in (("individualxp", "CharacterGUID", guid),
                                         ("character_world_discovery", "guid", guid),
                                         ("custom_unlocked_appearances", "account_id", aid),
                                         ("account_data", "accountId", aid), ("account_tutorial", "accountId", aid)):
            write(f"DELETE FROM acore_characters.`{table}` WHERE `{column}`=%s", (identity or 0,))
        for table, column in (("account_access", "id"), ("realmcharacters", "acctid"), ("account", "id")):
            write(f"DELETE FROM acore_auth.`{table}` WHERE `{column}`=%s", (aid,))
        REPORT["cleanup_complete"] = not errors
        record()
        assert not errors, errors


def inventory(client, guid, entry):
    client.command(".save")
    rows = query("SELECT c.slot,i.guid,i.count,i.flags FROM acore_characters.character_inventory c "
                 "JOIN acore_characters.item_instance i ON i.guid=c.item "
                 "WHERE c.guid=%s AND c.bag=0 AND i.itemEntry=%s", (guid, entry))
    assert len(rows) == 1, (entry, rows)
    return rows[0]


def equip(client, guid, entry, destination=None):
    item = inventory(client, guid, entry)
    if destination is None:
        client.send(0x10A, bytes([255, item["slot"]]))
    else:
        client.send(0x10F, struct.pack("<QB", 0x4000000000000000 | item["guid"], destination))
    client.poll(.3)
    item = inventory(client, guid, entry)
    assert item["slot"] < 19, ("Equipment rejected", entry, item)
    return item


def discoveries(client, guid, data):
    client.command(f".character level {NAME} 80")
    for spell in (196, 197, 200, 8737, 9116):
        client.command(f".learn {spell}")
    for obj in data["objects"]:
        entry, reward = obj["entry"], obj["reward"]
        if entry in {r["entry"] for r in REPORT["discoveries"]}:
            continue
        client.command(f".character level {NAME} {obj['level']}")
        before = {r["guid"] for r in query("SELECT guid FROM gameobject WHERE id=%s", (entry,))}
        client.objects.pop(entry, None)
        client.command(f".gobject add {entry} 2")
        added = [r for r in query("SELECT guid FROM gameobject WHERE id=%s AND phaseMask=%s", (entry, PHASE))
                 if r["guid"] not in before]
        assert len(added) == 1 and entry in client.objects, (entry, added, client.objects)
        spawn = dict(entry=entry, spawn_id=added[0]["guid"], runtime_guid=client.objects[entry])
        REPORT["spawns"].append(spawn)
        record()
        client.send(0x5E, struct.pack("<IQ", entry, 0))
        assert struct.unpack_from("<II", client.wait(0x5F)) == (entry, 3)
        loot = client.opening(spawn["runtime_guid"])
        expected = [r for r in data["loot"] if r["Entry"] == entry]
        assert {r["Item"] for r in expected if r["Chance"] == 100} <= {r["item"] for r in loot}
        assert {r["item"] for r in loot} <= {r["Item"] for r in expected}
        for item in loot:
            spec = next(r for r in expected if r["Item"] == item["item"])
            assert spec["MinCount"] <= item["count"] <= spec["MaxCount"]
            client.send(0x108, bytes([item["slot"]]))
            client.wait(0x162, 5)
        client.send(0x15F, struct.pack("<Q", spawn["runtime_guid"]))
        client.poll(.1)
        claims = query("SELECT entry,experience FROM acore_characters.character_world_discovery "
                       "WHERE guid=%s AND spawn_id=%s", (guid, spawn["spawn_id"]))
        assert claims == [dict(entry=entry, experience=0)], claims
        client.command(f".gobject respawn {spawn['spawn_id']}")
        client.poll(.8)
        # A short respawn can replace the runtime GUID while retaining the saved spawn ID.
        spawn["runtime_guid"] = client.objects[entry]
        start = len(client.packets)
        client.send(0x12E, struct.pack("<BIBI", 1, 3365, 0, 0x800) + native.packed(spawn["runtime_guid"]))
        assert len(client.wait(0x160)) == 10
        assert any(b"already looted this World Discovery" in b for _, b in client.packets[start:])
        if reward:
            item = equip(client, guid, entry)
            assert item["flags"] & 1, ("Not soulbound", entry)
            REPORT["equipment"].append(dict(entry=entry, required_level=obj["level"], soulbound=True,
                                            equipped_at_required_level=True))
        for item in loot:
            client.command(f".additem {item['item']} -{item['count']}")
        REPORT["discoveries"].append(dict(entry=entry, level=obj["level"], loot=loot, repeat_looting_denied=True))
        record()
        if len(REPORT["discoveries"]) % 10 == 0:
            print("PASS:", len(REPORT["discoveries"]), "discoveries", flush=True)


def trinkets(client, guid, data):
    client.command(f".character level {NAME} 20")
    for obj in data["objects"]:
        reward = obj["reward"]
        if not reward or "use" not in reward:
            continue
        if reward["entry"] in {r["entry"] for r in REPORT["trinkets"]}:
            continue
        entry, spell, use = reward["entry"], reward["spell"], reward["use"]
        client.command(f".additem {entry}")
        item = equip(client, guid, entry, 12)
        client.command(".unaura all")
        client.command(".cooldown")
        client.command(".debug setvalue 24 100")
        client.command(".debug setvalue 25 10")
        field = 124 if use["aura"] == 99 else 99 if use["aura"] == 22 else None
        before = client.field(guid, field) if field else None
        start, utility, speeds = len(client.spells), len(client.utility), len(client.speeds)
        used_at = time.time()
        client.use(item, spell, guid)
        assert spell in client.spells[start:], ("Trinket use rejected", entry)
        proof = dict(entry=entry, spell=spell, used_while_equipped=True, use=use)
        if use["effect"] in (10, 30):
            assert any(r["spell"] == spell and r["amount"] == use["amount"] for r in client.utility[utility:])
            proof["exact_effect_amount"] = use["amount"]
        else:
            assert any(r["spell"] == spell for r in client.auras), ("Aura missing", spell)
            at = len(client.packets)
            client.command(f".list auras id {spell}")
            messages = " ".join(b.decode("utf-8", errors="replace") for op, b in client.packets[at:] if op == 0x96)
            assert re.search(rf"id: {spell} eff: 0 amount: {use['amount']}\b", messages), messages
            assert f"maxduration: {use['duration'] * 1000}" in messages, messages
            proof["runtime_aura_amount"] = use["amount"]
            proof["runtime_duration_seconds"] = use["duration"]
            if field:
                after = client.field(guid, field)
                assert after - before == use["amount"], (spell, before, after)
                proof["stat_delta"] = after - before
            if use["aura"] == 31:
                config = (SERVERS["dinklepack"] / "configs/worldserver.conf").read_text(encoding="utf-8-sig")
                rate = float(re.search(r"(?m)^Rate.MoveSpeed.Player\s*=\s*([\d.]+)", config)[1])
                assert client.speeds[speeds:] and abs(client.speeds[-1] / (7.0 * rate) - 1.1) < .001
                proof["movement_multiplier"] = 1.1
                proof["existing_server_movement_rate"] = rate
        start = len(client.spells)
        client.use(item, spell, guid)
        assert spell not in client.spells[start:], ("Own cooldown ignored", entry)
        # Normal saves intentionally omit cooldowns shorter than five minutes; logout persists them.
        client.logout()
        cooldowns = []
        for _ in range(10):
            cooldowns = query("SELECT * FROM acore_characters.character_spell_cooldown WHERE guid=%s AND spell=%s",
                              (guid, spell))
            if cooldowns:
                break
            time.sleep(.1)
        assert cooldowns and 118 <= cooldowns[0]["time"] - used_at <= 121, cooldowns
        proof["cooldown_seconds"] = 120
        proof["persisted_on_logout"] = True
        client.login(guid)
        client.select(guid)
        client.command(f".modify phase {PHASE}")
        client.command(f".unaura {spell}")
        client.command(f".additem {entry} -1")
        REPORT["trinkets"].append(proof)
        record()
        print("PASS: equipped trinket", entry, flush=True)
    for entry, slot in ((996146, 12), (996147, 13)):
        client.command(f".additem {entry}")
        equip(client, guid, entry, slot)
    client.command(".cooldown")
    first = inventory(client, guid, 996146)
    second = inventory(client, guid, 996147)
    client.use(first, 906100, guid)
    start = len(client.spells)
    client.use(second, 906101, guid)
    assert 906101 not in client.spells[start:], "Shared trinket cooldown ignored"
    client.poll(20.2)
    start = len(client.spells)
    client.use(second, 906101, guid)
    assert 906101 in client.spells[start:], "Shared trinket cooldown did not expire"
    REPORT["shared_trinket_cooldown_seconds"] = 20
    record()


def cleanup_interrupted():
    previous = load(ROOT / "Reports/Native_Validation.json")
    assert not previous["cleanup_complete"]
    aid, guid = previous["account"], previous["character"]
    rows = query("SELECT username,session_key FROM acore_auth.account WHERE id=%s", (aid,))
    assert len(rows) == 1 and rows[0]["username"] == ACCOUNT
    assert not query("SELECT guid FROM acore_characters.characters WHERE account=%s AND online<>0", (aid,))
    client = Client(bytes(rows[0]["session_key"]))
    try:
        client.auth()
        client.send(0x37)
        client.wait(0x3B)
        client.send(0x38, struct.pack("<Q", guid))
        client.wait(0x3C)
        client.poll(.8)
    finally:
        client.sock.close()
    assert not query("SELECT guid FROM acore_characters.characters WHERE guid=%s", (guid,))
    for table, column, identity in (("individualxp", "CharacterGUID", guid),
                                    ("character_world_discovery", "guid", guid),
                                    ("custom_unlocked_appearances", "account_id", aid),
                                    ("account_data", "accountId", aid), ("account_tutorial", "accountId", aid)):
        write(f"DELETE FROM acore_characters.`{table}` WHERE `{column}`=%s", (identity,))
    for table, column in (("account_access", "id"), ("realmcharacters", "acctid"), ("account", "id")):
        write(f"DELETE FROM acore_auth.`{table}` WHERE `{column}`=%s", (aid,))
    previous.update(cleanup_complete=True, interrupted_fixture_cleaned_after_server_restart=True)
    save(ROOT / "Reports/Native_Validation.json", previous)
    print("Cleaned the interrupted offline test character and account.")


def main(action, resume=False):
    if action == "cleanup":
        cleanup_interrupted()
        return
    try:
        if action == "shutdown":
            assert not query("SELECT guid FROM acore_characters.characters WHERE online<>0")
        else:
            assert load(ROOT / "Reports/Installed.json")["installed"]
            if resume:
                prior = load(ROOT / "Reports/Native_Validation.json")
                assert prior["cleanup_complete"], "Clean the previous fixture before resuming"
                for key in ("discoveries", "equipment", "trinkets"):
                    REPORT[key] = prior[key]
                REPORT["prior_cleaned_account"] = prior["account"]
        with fixture() as (client, guid):
            if action == "shutdown":
                client.command(".server shutdown 30")
                REPORT["graceful_shutdown_scheduled"] = True
            else:
                data = load(ROOT / "Reports/Data.json")
                discoveries(client, guid, data)
                trinkets(client, guid, data)
                REPORT["passed"] = True
    except Exception:
        REPORT["error"] = traceback.format_exc()
        raise
    finally:
        save(ROOT / ("Reports/Shutdown.json" if action == "shutdown" else "Reports/Native_Validation.json"), REPORT)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("shutdown", "test", "cleanup"))
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    main(args.action, args.resume)
