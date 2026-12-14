"""Exercise native vehicle control and spells through disposable real build-12340 sessions."""
import argparse
import os
from pathlib import Path
import re
import struct
import sys
import time
import traceback

APP = Path(__file__).resolve().parent
sys.path.insert(0, str(APP.parents[1] / "apps/world-discoveries"))
from common import query, save
import protocol as native
from native_smoke import Client as BaseClient, unpacked

ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Lightforged_Warframe_20261012")
native.ACCOUNT = "WARFRAME20261012"
POSITION = (-9515.0, -246.0, 60.0, 0.0)


class Client(BaseClient):
    def __init__(self, key):
        super().__init__(key)
        self.controls, self.bars, self.damage, self.flight = [], [], [], []
        self.position = POSITION
        self.splines, self.landing = [], None
        self.roots = []
        self.melee = []

    def receive(self):
        opcode, body = super().receive()
        if opcode == 0xC7:
            guid, at = unpacked(body)
            sequence = struct.unpack_from("<I", body, at)[0]
            self.position = struct.unpack_from("<4f", body, at + 14)
            self.landing = None
            self.send(0xC7, native.packed(guid) + struct.pack("<II", sequence,
                int(time.monotonic() * 1000) & 0xffffffff))
        if opcode == 0x159:
            guid, at = unpacked(body)
            self.controls.append(dict(guid=guid, enabled=bool(body[at])))
            if body[at]:
                self.send(0x26A, struct.pack("<Q", guid))
        if opcode == 0x179 and len(body) >= 60:
            guid, family, duration, flags = struct.unpack_from("<QHII", body)
            spells = [v & 0xffffff for v in struct.unpack_from("<10I", body, 18)]
            self.bars.append(dict(guid=guid, duration=duration, spells=spells))
        if opcode == 0x250:
            target, at = unpacked(body)
            caster, at = unpacked(body, at)
            spell, amount = struct.unpack_from("<II", body, at)
            self.damage.append(dict(time=time.monotonic(), target=target, caster=caster, spell=spell, damage=amount))
        if opcode == 0x14A:
            flags = struct.unpack_from("<I", body)[0]
            attacker, at = unpacked(body, 4)
            target, at = unpacked(body, at)
            amount = struct.unpack_from("<I", body, at)[0]
            self.melee.append(dict(attacker=attacker, target=target, damage=amount, flags=flags))
        if opcode == 0xDD:
            guid, at = unpacked(body)
            if guid >> 48 == 0xF150:
                at += 17
                facing, at = body[at], at + 1
                if facing != 1:
                    at += {0: 0, 2: 12, 3: 8, 4: 4}[facing]
                    flags = struct.unpack_from("<I", body, at)[0]
                    at += 4 + (5 if flags & 0x200000 else 0)
                    duration = struct.unpack_from("<I", body, at)[0]
                    at += 4 + (8 if flags & 0x800 else 0)
                    count = struct.unpack_from("<I", body, at)[0]
                    end = struct.unpack_from("<3f", body, at + 4 + (12 * (count - 1) if flags & 0x42000 else 0))
                    self.landing = (*end, self.position[3])
                    self.splines.append(dict(guid=guid, flags=flags, duration=duration, destination=end))
        if opcode in (0x343, 0x344):
            guid, at = unpacked(body)
            counter = struct.unpack_from("<I", body, at)[0]
            self.flight.append(dict(guid=guid, allowed=opcode == 0x343))
            if guid >> 48 == 0xF150:
                if opcode == 0x343 and self.landing:
                    self.position, self.landing = self.landing, None
                flags = 0x01000000 if opcode == 0x343 else 0
                self.send(0x345, native.packed(guid) + struct.pack("<I", counter) +
                          self.movement(flags) + struct.pack("<I", int(opcode == 0x343)))
        if opcode in (0xE8, 0xEA):
            target, at = unpacked(body)
            counter = struct.unpack_from("<I", body, at)[0]
            self.roots.append(dict(guid=target, rooted=opcode == 0xE8))
            self.send(opcode + 1, native.packed(target) + struct.pack("<I", counter) +
                      self.movement(0x800 if opcode == 0xE8 else 0))
        return opcode, body

    def movement(self, flags=0, position=None):
        raw = struct.pack("<IHI4f", flags, 0, int(time.monotonic() * 1000) & 0xffffffff,
                          *(position or self.position))
        if flags & 0x02200000:
            raw += struct.pack("<f", 0.0)
        return raw + struct.pack("<I", 0)

    def select(self, guid):
        self.send(0x13D, struct.pack("<Q", guid))

    def field(self, guid, index):
        self.select(guid)
        start = len(self.packets)
        self.command(f".debug getvalue {index} 1")
        messages = [body.decode("utf-8", errors="replace") for op, body in self.packets[start:] if op == 0x96]
        values = [re.findall(r"\d+", message) for message in messages if "value" in message.lower()]
        assert values, ("Field query failed", guid, index, messages)
        return int(values[-1][-1])

    def cast(self, spell, vehicle=None, destination=None):
        header = struct.pack("<Q", vehicle) if vehicle else b""
        header += struct.pack("<BIBI", 1, spell, 0, 0x40 if destination else 0)
        if destination:
            header += b"\0" + struct.pack("<3f", *destination)
        self.send(0x1F0 if vehicle else 0x12E, header)
        self.poll(.3)


def main(action):
    assert not query(f"SELECT id FROM acore_auth.account WHERE username='{native.ACCOUNT}';")
    if action == "shutdown":
        assert not query("SELECT guid FROM acore_characters.characters WHERE online<>0;")
    key = os.urandom(40)
    aid = int(query("INSERT INTO acore_auth.account (username,salt,verifier,session_key,os,expansion) VALUES "
        f"('{native.ACCOUNT}',UNHEX('{os.urandom(32).hex()}'),UNHEX('{os.urandom(32).hex()}'),"
        f"UNHEX('{key.hex()}'),'Win',2);SELECT LAST_INSERT_ID() AS id;")[0]["id"])
    query(f"INSERT INTO acore_auth.account_access (id,gmlevel,RealmID) VALUES ({aid},4,-1);", xml=False)
    report = dict(account=aid, tests=[], passed=False, cleanup_complete=False,
                  mode="Native game packets; rendered client and sound listening unverified")
    client, guid, logged, failure = None, None, False, None
    temporary_creatures = []
    try:
        client = Client(key)
        client.auth()
        name = "Warframetest"
        client.send(0x36, name.encode() + b"\0" + bytes([1, 2, 0, 0, 0, 0, 0, 0, 0]))
        client.wait(0x3A)
        rows = query(f"SELECT guid FROM acore_characters.characters WHERE account={aid};")
        assert len(rows) == 1
        guid = int(rows[0]["guid"])
        report["character"] = guid
        client.login(guid)
        logged = True
        client.select(guid)
        for command in (".gm off", ".xp disable", ".modify phase 32768", ".go xyz -9515 -246 60 0",
                        f".character level {name} 70", ".cheat god on", ".learn 250436"):
            client.command(command)
        if action == "shutdown":
            client.command(".server shutdown 30")
            report["tests"].append("Graceful shutdown scheduled")
        else:
            def check(label, evidence=True):
                report["tests"].append(dict(test=label, evidence=evidence))
                save(ROOT / "Reports/Native_Progress.json", report)
                print("PASS:", label, flush=True)

            def summon():
                client.select(guid)
                client.command(".cooldown 250436")
                start = len(client.bars)
                client.cast(250436)
                client.poll(1)
                assert len(client.bars) > start, ("Missing vehicle action bar", client.cast_results[-10:])
                bar = client.bars[-1]
                assert bar["spells"][:4] == [250433, 251699, 250434, 251569], bar
                vehicle = bar["guid"]
                assert vehicle >> 48 == 0xF150
                assert client.field(guid, 6) | (client.field(guid, 7) << 32) == vehicle
                health = 20000 + 10 * client.field(guid, 86)
                assert client.field(vehicle, 24) == client.field(vehicle, 32) == health
                return vehicle

            client.command(".go xyz -9503 -246 60 0")
            client.command(".npc add temp 31146")
            assert 31146 in client.units, "Missing private temporary training dummy"
            dummy = client.units[31146]
            temporary_creatures.append(dummy)
            client.command(".go xyz -9515 -246 60 0")
            vehicle = summon()
            check("Level-70 summon adds 10 health per pilot Stamina, with possession and four buttons",
                  dict(bar=client.bars[-1], max_health=client.field(vehicle, 32)))
            assert any(v == dict(guid=vehicle, enabled=True) for v in client.controls)
            assert dict(guid=vehicle, allowed=True) not in client.flight
            check("Native control is enabled with free flight disabled")
            start = len(client.cast_results)
            damage_start = len(client.damage)
            client.cast(250433, vehicle)
            client.poll(2)
            assert any(v["spell"] == 250433 for v in client.cast_results[start:])
            assert 977100 in client.spells
            hits = [v for v in client.damage[damage_start:] if v["spell"] == 250889 and v["target"] == dummy]
            assert len(hits) == 1 and 0 < hits[0]["damage"] <= 2400, hits
            check("Judgment's moving orb damages each enemy once with level-70 damage", hits)
            start = len(client.cast_results)
            damage_start = len(client.damage)
            root_start = len(client.roots)
            client.cast(251699, vehicle)
            client.poll(.4)
            assert dict(guid=vehicle, rooted=True) in client.roots[root_start:]
            assert dict(guid=vehicle, rooted=False) not in client.roots[root_start:]
            client.poll(1.6)
            assert dict(guid=vehicle, rooted=False) not in client.roots[root_start:]
            client.poll(.7)
            ticks = [v for v in client.cast_results[start:] if v["spell"] == 251700]
            assert len(ticks) == 8, ticks
            hits = [v for v in client.damage[damage_start:] if v["spell"] == 251700 and v["target"] == dummy]
            assert len(hits) == 8 and all(0 < v["damage"] <= 600 for v in hits), hits
            assert dict(guid=vehicle, rooted=False) in client.roots[root_start:]
            check("Purifying Flame roots for 2.5 seconds and all eight ticks, then releases", hits)
            client.position = (-9507.0, -246.0, 60.0, 0.0)
            client.send(0x0EE, native.packed(vehicle) + client.movement())
            client.select(dummy)
            melee_start = len(client.melee)
            client.send(0x141, struct.pack("<Q", dummy))
            for _ in range(6):
                client.poll(2)
                swings = [hit for hit in client.melee[melee_start:]
                          if hit["attacker"] == vehicle and hit["target"] == dummy]
                if any(hit["damage"] > 0 for hit in swings):
                    break
            assert swings and any(hit["damage"] > 0 for hit in swings), swings
            client.send(0x142)
            client.poll(.3)
            check("Right-click attacks originate from the Warframe and deal melee damage", swings)
            start = len(client.cast_results)
            client.cast(250434, vehicle, (-9490.0, -246.0, 60.0))
            client.poll(3)
            impacts = [v for v in client.cast_results[start:] if v["spell"] == 251691]
            assert len(impacts) == 1, (impacts, client.cast_results[start:])
            assert client.controls[-1] == dict(guid=vehicle, enabled=True)
            if client.landing:
                client.position, client.landing = client.landing, None
            check("Ground-targeted leap lands once and returns native control", impacts)
            client.send(0x476)
            client.poll(1)
            assert client.field(guid, 6) == client.field(guid, 7) == 0
            assert client.controls[-1] == dict(guid=guid, enabled=True)
            check("Normal vehicle exit restores player control and clears the charm")
            client.select(guid)
            client.command(".go xyz -9515 -246 60 0")
            vehicle = summon()
            maximum = client.field(vehicle, 32)
            client.select(vehicle)
            client.command(".damage 10000")
            assert client.field(vehicle, 24) == maximum - 10000
            aura_start, spell_start = len(client.auras), len(client.spells)
            client.cast(251569, vehicle)
            assert {251569, 977102} <= {v["spell"] for v in client.auras[aura_start:] if v["target"] == vehicle}
            assert dict(guid=vehicle, rooted=True) in client.roots
            client.cast(250433, vehicle)
            assert 250433 not in client.spells[spell_start:]
            client.poll(6)
            assert client.field(vehicle, 24) >= min(maximum, maximum - 10000 + int(maximum * .25))
            flags = client.field(vehicle, 59)
            assert not flags & (0x20000 | 0x2000), flags
            assert client.roots[-1] == dict(guid=vehicle, rooted=False)
            shield_start = len(client.spells)
            client.cast(251569, vehicle)
            assert 251569 not in client.spells[shield_start:]
            check("Vindication roots, blocks attacks, heals, releases and retains its 30-second cooldown",
                  dict(final_health=client.field(vehicle, 24), maximum=maximum,
                       damage_reduction="DBC verified; incoming-damage runtime comparison separate"))
            client.send(0x476)
            client.poll(1)
            vehicle = summon()
            client.select(guid)
            client.command(".go xyz -9515 -246 60 0")
            assert client.field(guid, 6) == client.field(guid, 7) == 0
            check("Teleport releases the vehicle and restores the player")
            client.poll(1)
            vehicle = summon()
            client.select(vehicle)
            client.command(".die")
            client.poll(1)
            assert client.field(guid, 6) == client.field(guid, 7) == 0
            check("Vehicle death releases the pilot without a despawn crash")
            vehicle = summon()
            client.poll(46)
            assert client.field(guid, 6) == client.field(guid, 7) == 0
            check("Timed expiry releases the pilot without a despawn crash")
            vehicle = summon()
            client.logout()
            logged = False
            client.login(guid)
            logged = True
            assert client.field(guid, 6) == client.field(guid, 7) == 0
            check("Logout and relog leave no stale vehicle control")
            for creature in temporary_creatures:
                client.select(creature)
                client.command(".npc delete")
            temporary_creatures.clear()
        client.logout()
        logged = False
        client.send(0x38, struct.pack("<Q", guid))
        client.wait(0x3C)
        client.poll(.8)  # Character deletion commits on the server's asynchronous database worker.
        guid = None
    except Exception as error:
        failure = repr(error)
        report.update(failure=failure, traceback=traceback.format_exc())
        if client:
            report["diagnostic_casts"] = client.cast_results[-50:]
            report["diagnostic_chat"] = [body.decode("utf-8", errors="replace") for op, body in client.packets
                                         if op == 0x96][-35:]
            report["diagnostic_packets"] = [dict(opcode=hex(op), body=body.hex()) for op, body in client.packets
                if op in (0x130, 0x138, 0x139, 0x13A, 0x179, 0x159, 0x343, 0x344)][-50:]
        print(report["traceback"], flush=True)
    finally:
        errors = []
        if client and logged:
            for creature in temporary_creatures:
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
        for attempt in range(30):
            report["cleanup_complete"] = not query(
                f"SELECT guid FROM acore_characters.characters WHERE account={aid};")
            if report["cleanup_complete"]:
                break
            time.sleep(.1)
        if report["cleanup_complete"]:
            for table, column in (("individualxp", "CharacterGUID"), ("character_world_discovery", "guid")):
                query(f"DELETE FROM acore_characters.{table} WHERE {column}={report.get('character', 0)};", xml=False)
            for table in ("account_data", "account_tutorial"):
                query(f"DELETE FROM acore_characters.{table} WHERE accountId={aid};", xml=False)
            for table, column in (("account_access", "id"), ("realmcharacters", "acctid"), ("account", "id")):
                query(f"DELETE FROM acore_auth.{table} WHERE {column}={aid};", xml=False)
        else:
            errors.append("Fixture retained for reconnect and native deletion after server recovery")
        report.update(cleanup_errors=errors, passed=not failure and report["cleanup_complete"])
        save(ROOT / ("Reports/Shutdown.json" if action == "shutdown" else "Reports/Native_Validation.json"), report)
    assert report["passed"], report.get("failure", report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("test", "shutdown"))
    main(parser.parse_args().action)
