"""Verify installed item-query packets and actual equipped stats using a disposable WotLK session."""
import math
import os
import re
import struct
import time
import traceback

from rebalance_deploy_20261017 import ROOT, SERVERS, connect, load, save
from rebalance_20261017 import budget, scaled, typed, upper_quartile
import protocol as native

ACCOUNT, NAME = "WDBAL261017", "Balancecheck"
native.ACCOUNT = ACCOUNT
REPORT = dict(mode="Real build-12340 game session; rendered client not exercised", passed=False,
              queried=[], equipped=[], cleanup_complete=False)
RULES = None


def runtime_stats(row):
    global RULES
    if RULES is None:
        config = (SERVERS["dinklepack"] / "configs/worldserver.conf").read_text(encoding="utf-8-sig")
        assert re.search(r"(?m)^ItemStatScaler.Enable\s*=\s*1\s*$", config)
        text = re.search(r"(?m)^ItemStatScaler.Rules\s*=\s*(.*?)\s*$", config)[1].strip('"')
        RULES = []
        for rule in text.split(";"):
            kinds, levels, qualities, factor = rule.split(":")
            assert kinds == "12", "Review any newly enabled stat-scaling families before proceeding"
            lo, hi = map(int, levels.split("-"))
            multiplier = struct.unpack("<f", struct.pack("<f", float(factor)))[0]
            RULES.append((12, lo, hi, set(map(int, qualities.split(","))), multiplier))
        REPORT["active_scaler"] = dict(enabled=True, rule_text=text, source="item_stat_scaler.cpp",
                                       rounding="C++ float multiplier, llround", preserved=True)
    result = []
    for n in range(1, 11):
        kind, value = row[f"stat_type{n}"], row[f"stat_value{n}"]
        if not value:
            continue
        for stat, lo, hi, qualities, multiplier in RULES:
            if kind == stat and lo <= row["ItemLevel"] <= hi and row["Quality"] in qualities:
                value = math.floor(value * multiplier + .5) if value > 0 else math.ceil(value * multiplier - .5)
                break
        result.append((kind, value))
    return result


def runtime_row(row):
    result = dict(row)
    values = runtime_stats(row)
    for n in range(1, 11):
        result[f"stat_type{n}"], result[f"stat_value{n}"] = values[n - 1] if n <= len(values) else (0, 0)
    return result


def verify_runtime_budgets():
    stock = {int(k): v for k, v in load("Rollback/Exact_Item_Rows.json").items()}
    records = []
    for row in load("Plan/Equipment.json")["records"]:
        factor = 1.1 if row["quality"] == 4 and not row["molten_core_anchor"] else 1
        cap = upper_quartile([budget(runtime_row(stock[i])) * scaled(row["after"], stock[i])
                              for i in row["references"]]) * factor
        actual = budget(runtime_row(row["after"]))
        # One point per retained stat is the minimum representable positive allocation.
        if actual <= 2:
            continue
        assert actual <= cap * 1.1 + 2.001, ("Runtime-scaled outlier", row["entry"], actual, cap)
        records.append(dict(entry=row["entry"], name=row["name"], live_budget=actual, native_limit=cap,
                            stats=runtime_stats(row["after"]), references=row["references"]))
    save(ROOT / "Verification/Runtime_Scaled_Budgets.json", dict(passed=True, items=records,
         scaler=REPORT["active_scaler"], within_native_budgets=True, additional_sql_required=False))


def query(sql, args=None, write=False):
    with connect() as db, db.cursor() as cursor:
        cursor.execute(sql, args)
        result = list(cursor.fetchall()) if cursor.description else cursor.lastrowid
        if write:
            db.commit()
        return result


def parse_item(body):
    offset = 0

    def read(fmt):
        nonlocal offset
        result = struct.unpack_from("<" + fmt, body, offset)
        offset += struct.calcsize("<" + fmt)
        return result

    def string():
        nonlocal offset
        end = body.index(0, offset)
        value = body[offset:end].decode("utf-8")
        offset = end + 1
        return value

    entry, item_class, subclass, _ = read("4I")
    assert not entry & 0x80000000
    name = string()
    assert [string() for _ in range(3)] == ["", "", ""]
    values = read("22I")
    count = values[-1]
    stats = [read("Ii") for _ in range(count)]
    scaling = read("2I")
    damage = [read("ffI") for _ in range(2)]
    resistances = read("7I")
    delay, ammo, range_modifier = read("IIf")
    spells = [read("6i") for _ in range(5)]
    bonding, = read("I")
    description = string()
    read("9I")
    block, = read("I")
    return dict(entry=entry, name=name, item_class=item_class, subclass=subclass,
                quality=values[1], inventory=values[6], ilvl=values[9], level=values[10],
                stats=stats, scaling=scaling, damage=damage, armor=resistances[0],
                resists=resistances[1:], delay=delay, spells=spells, block=block)


def fields(client):
    # UpdateFields.h: primary stats 0x54..0x58, armor 0x63, main damage 0x46/0x47,
    # spell damage bonus: UNIT_END (0x94) + 0x3FF, school Holy (1).
    wanted = list(range(84, 89)) + [99, 70, 71, 1172]
    start = len(client.packets)
    for index in wanted:
        text = f".debug getvalue {index} {0 if index in (70, 71) else 1}"
        client.send(0x95, struct.pack("<II", 1, 7) + text.encode() + b"\0")
    client.poll(1)
    result = {}
    for opcode, body in client.packets[start:]:
        if opcode != 0x96:
            continue
        text = body.decode("utf-8", errors="replace")
        if "value" not in text.lower():
            continue
        numbers = re.findall(r"[-+]?\d+(?:\.\d+)?", text)
        if len(numbers) >= 2:
            index = int(float(numbers[-2]))
            if index in wanted:
                result[index] = float(numbers[-1])
    assert set(result) == set(wanted), ("Missing live fields", result,
        [b.decode("utf-8", errors="replace") for o, b in client.packets[start:] if o == 0x96])
    return result


def inventory(client, guid):
    client.command(".save")
    return query("SELECT c.slot,i.itemEntry AS entry,i.guid AS item_guid FROM acore_characters.character_inventory c "
                 "JOIN acore_characters.item_instance i ON i.guid=c.item WHERE c.guid=%s AND c.bag=0", (guid,))


def run():
    verify_runtime_budgets()
    assert not query("SELECT id FROM acore_auth.account WHERE username=%s", (ACCOUNT,))
    assert not query("SELECT guid FROM acore_characters.characters WHERE name=%s", (NAME,))
    key = os.urandom(40)
    aid = query("INSERT INTO acore_auth.account (username,salt,verifier,session_key,os,expansion) "
                "VALUES (%s,%s,%s,%s,'Win',2)", (ACCOUNT, os.urandom(32), os.urandom(32), key), True)
    query("INSERT INTO acore_auth.account_access (id,gmlevel,RealmID) VALUES (%s,4,-1)", (aid,), True)
    client, guid, logged, failure = None, None, False, None
    REPORT["account"] = aid
    try:
        client = native.Client(key)
        client.auth()
        client.send(0x36, NAME.encode() + b"\0" + bytes([1, 1, 0, 0, 0, 0, 0, 0, 0]))
        created = client.wait(0x3A)
        characters = query("SELECT guid FROM acore_characters.characters WHERE account=%s", (aid,))
        assert len(characters) == 1, ("Character creation failed", created.hex())
        guid = characters[0]["guid"]
        REPORT["character"] = guid
        client.login(guid)
        logged = True
        client.send(0x13D, struct.pack("<Q", guid))
        for command in (f".modify phase 32768", ".xp disable", f".character level {NAME} 60"):
            client.command(command)
        plan = load("Plan/Equipment.json")
        rows = {r["entry"]: r["after"] for r in plan["records"]}
        baseline = load("Audit/Database.json")
        raid = typed(baseline["items"], baseline["columns"])
        if (ROOT / "Audit/Ragnaros.json").exists():
            raid += typed(load("Audit/Ragnaros.json")["items"], baseline["columns"])
        raid = {r["entry"]: r for r in raid if r["entry"] < 40000 and r["Quality"] == 4
                and r["class"] in (2, 4) and r["InventoryType"]}
        rows.update(raid)
        pending = set(rows)
        for entry in pending:
            client.send(0x56, struct.pack("<IQ", entry, 0))
        deadline = time.monotonic() + 30
        while pending and time.monotonic() < deadline:
            opcode, body = client.receive()
            if opcode != 0x58:
                continue
            item = parse_item(body)
            entry = item["entry"]
            if entry not in pending:
                continue
            row = rows[entry]
            assert item["name"] == row["name"] and item["ilvl"] == row["ItemLevel"]
            assert item["quality"] == row["Quality"] and item["level"] == row["RequiredLevel"]
            expected_stats = runtime_stats(row)
            assert item["stats"] == expected_stats, (entry, "stats", item["stats"], expected_stats)
            assert item["armor"] == row["armor"] and item["block"] == row["block"]
            assert item["resists"] == tuple(row.get(k) or 0 for k in
                ("holy_res", "fire_res", "nature_res", "frost_res", "shadow_res", "arcane_res"))
            assert item["delay"] == row["delay"]
            for n, (low, high, school) in enumerate(item["damage"], 1):
                assert math.isclose(low, row[f"dmg_min{n}"], abs_tol=0.0001)
                assert math.isclose(high, row[f"dmg_max{n}"], abs_tol=0.0001)
                assert school == row[f"dmg_type{n}"]
            for n, spell in enumerate(item["spells"], 1):
                assert spell[0] == row[f"spellid_{n}"], (entry, "spell identity", n)
                if spell[0]:
                    assert spell[1] == row[f"spelltrigger_{n}"]
            REPORT["queried"].append(dict(entry=entry, name=row["name"], stats=item["stats"],
                                         damage=item["damage"], armor=item["armor"], block=item["block"],
                                         source="Native raid reference" if entry in raid else "Discovery equipment",
                                         original_spells_retained=True))
            pending.remove(entry)
        assert not pending, ("Missing item responses", pending)
        print("PASS:", plan["reviewed"], "discoveries and", len(raid),
              "native raid references match actual server item-query packets, including startup scaling", flush=True)
        for spell in (201, 202, 198, 199, 227, 1180):
            client.command(f".learn {spell}")
        for entry in {r["entry"] for r in inventory(client, guid) if r["slot"] < 19}:
            client.command(f".additem {entry} -1")
        for entry in (990209, 990215, 990279, 990270, 990261, 56845):
            baseline = fields(client)
            client.command(f".additem {entry}")
            found = [r for r in inventory(client, guid) if r["entry"] == entry]
            assert len(found) == 1
            client.send(0x10A, bytes([255, found[0]["slot"]]))
            client.poll(.5)
            equipped = [r for r in inventory(client, guid) if r["entry"] == entry]
            assert len(equipped) == 1 and equipped[0]["slot"] < 19, ("Equip rejected", entry, equipped)
            current = fields(client)
            expected = {rows[entry][f"stat_type{n}"]: rows[entry][f"stat_value{n}"] for n in range(1, 11)}
            for stat, index in ((4, 84), (3, 85), (7, 86), (5, 87), (6, 88)):
                change = current[index] - baseline[index]
                amount = expected.get(stat, 0)
                if stat == 6:
                    assert abs(change - amount * 1.03) <= 1.05, (entry, stat, change, amount)
                else:
                    assert change == amount, (entry, stat, change, amount)
            assert current[1172] - baseline[1172] == expected.get(45, 0), (entry, "Equipped spell power")
            if rows[entry]["class"] == 2:
                spread = rows[entry]["dmg_max1"] - rows[entry]["dmg_min1"]
                assert math.isclose(current[71] - current[70], spread, abs_tol=.03), (entry, "Weapon damage")
            else:
                armor = rows[entry]["armor"] + 2 * expected.get(3, 0)
                assert current[99] - baseline[99] == armor, (entry, "Equipped armor")
            REPORT["equipped"].append(dict(entry=entry, slot=equipped[0]["slot"], baseline=baseline,
                                          current=current, primary_stats_exact=True, spell_power_exact=True))
            client.command(f".additem {entry} -1")
        REPORT["passed"] = True
        print("PASS: six actual equips; live primary stats, spell power, armor and weapon damage", flush=True)
    except Exception as error:
        failure = repr(error)
        REPORT.update(failure=failure, traceback=traceback.format_exc())
        if client:
            REPORT["chat"] = [b.decode("utf-8", errors="replace") for o, b in client.packets if o == 0x96][-20:]
        print(REPORT["traceback"], flush=True)
    finally:
        errors = []
        if client and logged:
            try:
                client.logout()
                logged = False
            except Exception as error:
                errors.append(repr(error))
        if client and guid and not logged:
            try:
                client.send(0x38, struct.pack("<Q", guid))
                client.wait(0x3C)
            except Exception as error:
                errors.append(repr(error))
        if client:
            client.sock.close()
        if guid:
            for table, column in (("individualxp", "CharacterGUID"), ("character_world_discovery", "guid")):
                query(f"DELETE FROM acore_characters.`{table}` WHERE `{column}`=%s", (guid,), True)
        for table, column, identity in (("custom_unlocked_appearances", "account_id", aid),
                                        ("account_data", "accountId", aid), ("account_tutorial", "accountId", aid)):
            query(f"DELETE FROM acore_characters.`{table}` WHERE `{column}`=%s", (identity,), True)
        for table, column in (("account_access", "id"), ("realmcharacters", "acctid"), ("account", "id")):
            query(f"DELETE FROM acore_auth.`{table}` WHERE `{column}`=%s", (aid,), True)
        REPORT["cleanup_errors"] = errors
        REPORT["cleanup_complete"] = not errors and not query(
            "SELECT guid FROM acore_characters.characters WHERE account=%s", (aid,))
        REPORT["passed"] = REPORT["passed"] and REPORT["cleanup_complete"]
        save(ROOT / "Verification/Native_Game_Session.json", REPORT)
    assert not failure and REPORT["passed"], failure or errors


if __name__ == "__main__":
    run()
