"""Native client/server checks: level curves, raid boarding and persistent hard-mode disqualification."""
from datetime import datetime, timezone
import json
import math
import re
import struct
import sys
import traceback
from release import REPO, ROOT, connect, module, save

sys.path.insert(0, str(REPO / "apps/lightforged-warframe"))
import class_native_validation as fixture
raid = module("portal_raid_client", "apps/raid-warframes/native_check.py")
fixture.ROOT = ROOT
fixture.REPORT = dict(passed=False, tests=[], cleanup=[], mode_name="dark_portal_balance",
                      mode="Native build-12340 packets; no rendered client")


class HealingClient(fixture.ClassClient):
    def __init__(self, key):
        super().__init__(key)
        self.heals = []

    def receive(self):
        opcode, body = super().receive()
        if opcode == 0x24E:
            target, at = fixture.unpacked(body)
            _, at = fixture.unpacked(body, at)
            spell, count, aura = struct.unpack_from("<III", body, at)
            if spell == 251569:
                assert count == 1 and aura == 20
                amount, overheal, absorb = struct.unpack_from("<III", body, at + 12)
                self.heals.append(dict(target=target, amount=amount, overheal=overheal, absorb=absorb))
        return opcode, body


def value(low, high, level):
    return max(1, math.floor(low * (level / 60) ** (math.log(high / low) / math.log(70 / 60)) + .5))


def check(label, evidence):
    fixture.REPORT["tests"].append(dict(test=label, evidence=evidence))
    save(ROOT / "Reports/Native_Progress.json", fixture.REPORT)
    print("PASS:", label, flush=True)


def curves():
    fixture.ClassClient = HealingClient
    with fixture.fixture(1, 2, "Curvemech") as (client, player, spawn):
        client.select(player)
        client.command(".learn 250436")
        dummy = spawn(31146, -9503, -246, 60)
        rows = []
        for level in (1, 30, 60, 65, 70, 80):
            client.select(dummy)
            client.command(f".npc set level {level}")
            client.select(player)
            client.command(f".character level Curvemech {level}")
            client.command(".go xyz -9515 -246 60 0 0")
            client.command(".cooldown 250436")
            before = len(client.bars)
            client.cast(250436)
            client.poll(.8)
            assert len(client.bars) > before, (level, client.cast_results[-5:])
            vehicle = client.bars[-1]["guid"]
            stamina = client.field(player, 86)
            health = client.field(vehicle, 32)
            assert health == value(14000, 24500, level) + 2 * stamina, (level, health, stamina)
            assert client.field(vehicle, 54) == level
            client.position = (-9515, -246, 60, 0)
            client.send(0x0EE, fixture.native.packed(vehicle) + client.movement())
            start = len(client.damage)
            client.cast(250433, vehicle)
            client.poll(2)
            hits = [h for h in client.damage[start:] if h["spell"] == 250889 and h["target"] == dummy]
            assert len(hits) == 1, (level, hits, client.cast_results[-6:])
            blast = sum(hits[0][key] for key in ("damage", "resist", "absorb"))
            assert blast == value(1250, 1800, level), (level, blast)
            start = len(client.damage)
            client.cast(251699, vehicle)
            client.poll(4.1)
            hits = [h for h in client.damage[start:] if h["spell"] == 251700 and h["target"] == dummy]
            assert hits, (level, client.cast_results[-6:])
            flame = value(325, 700, level)
            assert all(sum(h[key] for key in ("damage", "resist", "absorb")) == flame for h in hits), hits
            start = len(client.damage)
            client.cast(250434, vehicle, (-9494, -246, 60))
            client.poll(3)
            hits = [h for h in client.damage[start:] if h["spell"] == 251691 and h["target"] == dummy]
            assert len(hits) == 1, (level, hits, client.cast_results[-6:])
            leap = sum(hits[0][key] for key in ("damage", "resist", "absorb"))
            assert leap == value(1400, 2300, level), (level, leap)
            if level == 70:
                client.select(vehicle)
                client.command(".damage 5000")
                heal_start = len(client.heals)
                client.cast(251569, vehicle)
                client.poll(1.1)
                ticks = [tick for tick in client.heals[heal_start:] if tick["target"] == vehicle]
                assert ticks and all(tick["amount"] == health * 6 // 100 for tick in ticks), ticks
                check("Vindication heals 6% of scaled maximum health per tick", ticks)
            client.send(0x476)
            client.poll(.5)
            rows.append(dict(level=level, base_health=value(14000, 24500, level), stamina=stamina,
                             total_health=health, judgment=blast, flame_tick=flame, leap=leap))
            check(f"Pilot level {level}: health and all three ability damage curves", rows[-1])
        save(ROOT / "Reports/Native_Curve_Values.json", rows)


def instances():
    fixture.ClassClient = raid.RaidClient
    with fixture.fixture(1, 2, "Eligiblemech") as (client, player, spawn):
        client.command(".gm on")
        client.command(".modify phase 1")
        for map_id, entry, count, blast, flame, leap in (
                (902, 999132, 1, 977110, 977112, 977114),
                (901, 999133, 2, 977104, 977106, 977108)):
            map_start = len(client.packets)
            client.command(f".go xyz -268 1061 54.31 {map_id} 1.570796")
            client.poll(1.5)
            start = len(client.packets)
            client.command(".gps")
            assert any(op == 0x96 and f"Map: {map_id} (".encode() in raw
                       for op, raw in client.packets[start:]), "Failed to enter private raid"
            instance_id = next(int(match[1]) for op, raw in client.packets[start:] if op == 0x96
                               for match in [re.search(rb"InstanceID: (\d+)", raw)] if match)
            vehicles = sorted(client.vehicles.get(entry, ()))
            assert len(vehicles) == count
            # Spawning the empty raid chassis must leave the hard-mode worldstate enabled.
            worldstates = [struct.unpack("<II", body) for op, body in client.packets[map_start:] if op == 0x2C3]
            for op, body in client.packets[map_start:]:
                if op == 0x2C2 and struct.unpack_from("<I", body)[0] == map_id:
                    state_count = struct.unpack_from("<H", body, 12)[0]
                    worldstates += [struct.unpack_from("<II", body, 14 + 8 * i) for i in range(state_count)]
            assert (9106, 1) in worldstates, (map_id, worldstates)
            with connect() as db, db.cursor() as cursor:
                cursor.execute("SELECT id,data FROM acore_characters.instance WHERE id=%s AND map=%s",
                               (instance_id, map_id))
                prior = cursor.fetchone()
            vehicle = vehicles[0]
            start = len(client.packets)
            client.send(0x3F8, struct.pack("<Q", vehicle))
            client.poll(.8)
            assert client.bars[-1]["guid"] == vehicle
            assert client.bars[-1]["spells"][:4] == [blast, flame, leap, 251569]
            assert any(op == 0x96 and b"no longer earn hard-mode rewards" in raw
                       for op, raw in client.packets[start:])
            with connect() as db, db.cursor() as cursor:
                cursor.execute("SELECT id,data FROM acore_characters.instance WHERE id=%s AND map=%s",
                               (instance_id, map_id))
                current = cursor.fetchone()
            assert " V8 " in current["data"] and current["data"].split()[-1] == "1", current
            client.send(0x476)
            client.poll(.4)
            assert client.field(player, 6) == client.field(player, 7) == 0
            with connect() as db, db.cursor() as cursor:
                cursor.execute("SELECT data FROM acore_characters.instance WHERE id=%s", (current["id"],))
                after_exit = cursor.fetchone()["data"]
            assert after_exit.split()[-1] == "1"
            updates = [struct.unpack("<II", body) for op, body in client.packets[start:] if op == 0x2C3]
            assert (9106, 0) in updates and (9106, 1) not in updates
            check(f"Raid {map_id}: boarding marks persistent Warframe use; correct action bar and safe exit",
                  dict(instance=current["id"], prior_save=prior, after_save=current, vehicles=count,
                       initial_worldstates=worldstates, after_exit_save=after_exit, after_boarding_states=updates))
            client.command(".go xyz -9515 -246 60 0")


if __name__ == "__main__":
    try:
        if sys.argv[1] == "curves":
            curves()
        elif sys.argv[1] == "instances":
            instances()
        fixture.REPORT.update(passed=True, verified_utc=datetime.now(timezone.utc).isoformat())
    except Exception:
        fixture.REPORT["error"] = traceback.format_exc()
        raise
    finally:
        save(ROOT / ("Reports/Native_" + sys.argv[1] + ".json"), fixture.REPORT)
