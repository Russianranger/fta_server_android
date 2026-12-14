"""Native game-packet checks of encounter chassis, damage, channel roots and safe exits."""
import argparse
from pathlib import Path
import struct
import sys
import time
import traceback
import zlib

APP = Path(__file__).resolve().parent
sys.path.insert(0, str(APP.parent / "lightforged-warframe"))
import class_native_validation as fixture
from native_validation import unpacked

ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Raid_Warframes_Startup_20261012")
REPORT = dict(passed=False, tests=[], rendered=False)


class RaidClient(fixture.ClassClient):
    def __init__(self, key):
        super().__init__(key)
        self.vehicles = {}

    def receive(self):
        opcode, body = super().receive()
        if opcode == 0x3E:
            self.position = struct.unpack_from("<4f", body, 4)
        if opcode in (0xA9, 0x1F6):
            raw = zlib.decompress(body[4:]) if opcode == 0x1F6 else body
            for at in range(4, len(raw) - 3):
                if raw[at] not in (2, 3):
                    continue
                try:
                    guid, end = unpacked(raw, at + 1)
                    entry = (guid >> 24) & 0xffffff
                    if guid >> 48 == 0xF150 and raw[end] == 3 and entry in (999132, 999133):
                        self.vehicles.setdefault(entry, set()).add(guid)
                except (IndexError, struct.error):
                    pass
        return opcode, body


def check(label, evidence):
    REPORT["tests"].append(dict(test=label, evidence=evidence))
    fixture.save(ROOT / "Reports/Raid_Native_Progress.json", REPORT)
    print("PASS:", label, flush=True)


def test():
    fixture.ROOT = ROOT
    fixture.ClassClient = RaidClient
    fixture.REPORT["mode_name"] = "raid_warframes"
    maxima = []
    with fixture.fixture(1, 2, "Raidmechtest") as (client, player, _):
        client.command(".gm on")
        client.command(".modify phase 1")
        for map_id, entry, count, blast, flame, impact in (
                (902, 999132, 1, 250433, 251699, 251691),
                (901, 999133, 2, 977104, 977106, 977109)):
            client.command(f".go xyz -268 1061 54.31 {map_id} 1.570796")
            client.poll(2)
            start = len(client.packets)
            client.command(".gps")
            assert any(op == 0x96 and f"Map: {map_id} (".encode() in raw
                       for op, raw in client.packets[start:]), "Failed to enter raid map"
            client.command(f".go xyz -268 1061 54.31 {map_id} 1.570796")
            vehicles = sorted(client.vehicles.get(entry, ()))
            assert len(vehicles) == count, (map_id, client.vehicles)
            check(f"Map {map_id} creates exactly {count} Warframe chassis", vehicles)
            vehicle = vehicles[0]
            client.send(0x3F8, struct.pack("<Q", vehicle))
            client.poll(1)
            assert client.bars[-1]["guid"] == vehicle, client.bars
            assert client.bars[-1]["spells"][:4] == [blast, flame, 250434 if map_id == 902 else 977108, 251569]
            maximum = client.field(vehicle, 32)
            maxima.append(maximum)
            assert maximum == 20000 + 10 * client.field(player, 86), maximum
            check(f"Map {map_id} accepts a native spell click, grants control, and scales health", client.bars[-1])
            client.send(0x476)
            client.poll(.8)
            assert client.field(player, 6) == client.field(player, 7) == 0
            check(f"Map {map_id} exits cleanly without despawning the raid chassis", vehicle)
            # A private encounter dummy, just ahead of the parked chassis.
            client.command(f".go xyz -270 1069 54.31 {map_id} 1.570796")
            client.command(".npc add temp 31146")
            dummy = client.units[31146]
            client.command(f".go xyz -268 1061 54.31 {map_id} 1.570796")
            client.send(0x3F8, struct.pack("<Q", vehicle))
            client.poll(.6)
            assert client.bars[-1]["guid"] == vehicle
            # Aim with a normal stationary movement packet from the actual spawn position.
            client.position = (-269.98, 1061.22, 54.31, 1.570796)
            client.send(0x0EE, fixture.native.packed(vehicle) + client.movement())
            client.poll(.4)
            damage_start = len(client.damage)
            client.cast(blast, vehicle)
            client.poll(2)
            damage_spell = 250889 if map_id == 902 else 977105
            hits = [h for h in client.damage[damage_start:] if h["spell"] == damage_spell and h["target"] == dummy]
            assert len(hits) == 1 and hits[0]["damage"] > 0, hits
            assert sum(hits[0][k] for k in ("damage", "resist", "absorb")) == (1600 if map_id == 902 else 1725)
            check(f"Map {map_id} Judgment uses its correct damage spell", hits)
            roots, damage_start = len(client.roots), len(client.damage)
            client.cast(flame, vehicle)
            client.poll(.4)
            assert dict(guid=vehicle, rooted=True) in client.roots[roots:]
            client.poll(1.6)
            assert dict(guid=vehicle, rooted=False) not in client.roots[roots:]
            client.poll(.7)
            assert dict(guid=vehicle, rooted=False) in client.roots[roots:]
            damage_spell = 251700 if map_id == 902 else 977107
            hits = [h for h in client.damage[damage_start:] if h["spell"] == damage_spell and h["target"] == dummy]
            assert len(hits) == 8, hits
            assert all(sum(h[k] for k in ("damage", "resist", "absorb")) ==
                       (400 if map_id == 902 else 650) for h in hits), hits
            check(f"Map {map_id} Flame roots for 2.5 sec, deals eight correctly ranked ticks, then releases", hits)
            client.poll(5)
            roots = len(client.roots)
            client.cast(flame, vehicle)
            assert dict(guid=vehicle, rooted=True) in client.roots[roots:]
            client.send(0x13B, struct.pack("<I", flame))
            client.poll(.6)
            assert dict(guid=vehicle, rooted=False) in client.roots[roots:]
            check(f"Map {map_id} cancelling Flame releases the root", client.roots[roots:])
            client.poll(5)
            damage_start = len(client.damage)
            packet_start = len(client.packets)
            # The 10-yard minimum also includes the chassis radius. Land 20 yards away.
            client.cast(250434 if map_id == 902 else 977108, vehicle, (-270, 1081.22, 54.31))
            client.poll(3)
            hits = [h for h in client.damage[damage_start:] if h["spell"] == impact and h["target"] == dummy]
            assert len(hits) == 1, (hits, [(hex(op), raw.hex()) for op, raw in client.packets[packet_start:]
                                         if op in (0x130, 0x138, 0x132, 0x159, 0xDD)], client.position)
            assert sum(hits[0][k] for k in ("damage", "resist", "absorb")) == (2000 if map_id == 902 else 2250)
            assert client.controls[-1] == dict(guid=vehicle, enabled=True), client.controls[-4:]
            if client.landing:
                client.position, client.landing = client.landing, None
            check(f"Map {map_id} leap lands with the correct damage spell", hits)
            client.send(0x476)
            client.poll(.6)
            client.select(dummy)
            client.command(".npc delete")
        assert maxima[0] == maxima[1]
        check("Both raid versions have identical health with the same pilot Stamina", maxima)
        client.command(".go xyz -9515 -246 60 0")


def edges():
    fixture.ROOT = ROOT
    fixture.ClassClient = RaidClient
    fixture.REPORT["mode_name"] = "raid_warframes_edges"
    with fixture.fixture(1, 2, "Raidmechtest") as (client, player, _):
        client.command(".gm on")
        client.command(".modify phase 1")
        for _ in range(2):
            client.command(".go xyz -268 1061 54.31 902 1.570796")
            client.poll(1)
        vehicle = next(iter(client.vehicles[999132]))
        client.send(0x3F8, struct.pack("<Q", vehicle))
        client.poll(.6)
        client.position = (-269.98, 1061.22, 54.31, 1.570796)
        client.send(0xB5, fixture.native.packed(vehicle) + client.movement(1))
        client.poll(.2)
        start = len(client.packets)
        client.cast(251699, vehicle)
        failures = [raw for op, raw in client.packets[start:] if op == 0x138]
        assert any(raw == struct.pack("<BIB", 1, 251699, 51) for raw in failures), failures
        check("Moving raid Warframes reject Flame with SPELL_FAILED_MOVING", True)
        client.send(0xB7, fixture.native.packed(vehicle) + client.movement())
        client.poll(.3)
        client.select(vehicle)
        client.command(".damage 1000")
        damaged = client.field(vehicle, 24)
        assert damaged == client.field(vehicle, 32) - 1000, damaged
        roots = len(client.roots)
        client.cast(251699, vehicle)
        assert dict(guid=vehicle, rooted=True) in client.roots[roots:]
        client.send(0x476)
        client.poll(.7)
        assert dict(guid=vehicle, rooted=False) in client.roots[roots:]
        assert client.field(player, 6) == client.field(player, 7) == 0
        check("Exiting during Flame interrupts the channel and restores unrooted player control", True)
        client.send(0x3F8, struct.pack("<Q", vehicle))
        client.poll(.6)
        assert client.bars[-1]["guid"] == vehicle
        current = client.field(vehicle, 24)
        assert damaged - 1 <= current <= damaged, (damaged, current)
        check("Re-entering a damaged raid chassis preserves its health instead of healing it", current)
        client.command(".go xyz -9515 -246 60 0")
        assert client.field(player, 6) == client.field(player, 7) == 0
        check("Teleporting out of a raid releases vehicle control cleanly", True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("raid", "edges"), nargs="?", default="raid")
    mode = parser.parse_args().mode
    try:
        {"raid": test, "edges": edges}[mode]()
        REPORT["passed"] = True
    except Exception as error:
        REPORT.update(failure=repr(error), traceback=traceback.format_exc(), diagnostics=fixture.REPORT)
        print(REPORT["traceback"], flush=True)
        raise
    finally:
        name = "Raid_Native.json" if mode == "raid" else "Raid_Edges.json"
        REPORT["cleanup"] = fixture.REPORT.get("cleanup", [])
        fixture.save(ROOT / "Reports" / name, REPORT)
