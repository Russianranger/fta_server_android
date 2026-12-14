"""Test the deployed dungeon using disposable native 12340 player sessions."""
from contextlib import ExitStack
import math
import re
import struct
import sys
import traceback

from common import Archive, CLIENTS, ENTRANCES, ENTRY_TRIGGER, EXIT_TRIGGER, INSIDE, OUTSIDE, REPO, RETURN, ROOT, save
from registration import parse
from trigger_order_delivery import CASES, native_hits

sys.path.insert(0, str(REPO / "apps/lightforged-warframe"))
import class_native_validation as base


class HallClient(base.ClassClient):
    def __init__(self, key):
        super().__init__(key)
        self.map_id = 0
        self.aborted = []

    def receive(self):
        opcode, body = super().receive()
        if opcode in (0x3E, 0x236):
            self.map_id = struct.unpack_from("<I", body)[0]
            self.position = struct.unpack_from("<4f", body, 4)
        if opcode == 0x40:
            self.aborted.append(body.hex())
        return opcode, body


def command(client, text):
    start = len(client.packets)
    client.command(text)
    return "\n".join(body.decode("utf-8", errors="replace") for opcode, body in client.packets[start:]
                     if opcode == 0x96)


def trigger(client, entry):
    client.send(0xB4, struct.pack("<I", entry))
    client.poll(1.2)


def main():
    report = dict(passed=False, mode_name="HallOfThanes", tests=[], cleanup=[],
                  rendered_client_verified=False)
    base.ROOT, base.REPORT, base.ClassClient = ROOT, report, HallClient

    def check(name, **evidence):
        report["tests"].append(dict(test=name, **evidence))
        save(ROOT / "Reports/Runtime_Progress.json", report)
        print("PASS:", name, flush=True)

    try:
        with Archive(CLIENTS["chromie"] / "Data/Patch-I.mpq") as archive:
            dbc = parse("AreaTrigger", archive.read("DBFilesClient\\AreaTrigger.dbc"))
        report["native_client_trigger_scan"] = []
        for entry, map_id, point in CASES:
            hits = native_hits(dbc, map_id, point)
            assert hits and hits[0] == entry, (entry, "Native client cannot discover this trigger", hits)
            report["native_client_trigger_scan"].append(dict(entry=entry, map=map_id, point=point, hits=hits))
        with base.fixture(1, 1, "Thaneslevel") as (client, guid, spawn):
            client.select(guid)
            client.command(".character level Thaneslevel 9")
            client.command(".go xyz " + " ".join(map(str, OUTSIDE)) + " 0")
            trigger(client, ENTRY_TRIGGER)
            gps = command(client, ".gps")
            assert "Map: 0 (" in gps and client.map_id == 0, gps
            check("Level 9 entry refused", gps=gps)
            client.command(".character level Thaneslevel 10")
            trigger(client, ENTRY_TRIGGER)
            gps = command(client, ".gps")
            assert "Map: 903 (" in gps and client.map_id == 903 and "Hall of Thanes" in gps, gps
            assert math.dist(client.position[:3], INSIDE[:3]) < 1
            check("Level 10 entry uses native area trigger and registered instance", gps=gps)
            status = command(client, ".questiebridge status")
            assert re.search(r"Questie bridge: enabled (?:1|true), revision [1-9]\d+.*mapped areas [1-9]\d*",
                             status), status
            check("Questie bridge responds from the running deployment", output=status)
            client.command(".go xyz -110 0 11.045 903")
            trigger(client, EXIT_TRIGGER)
            assert client.map_id == 0 and math.dist(client.position[:3], RETURN[:3]) < 1
            check("Exit returns to the supported walkway outside the entry trigger", position=client.position)
            client.command(".character level Thaneslevel 13")
            for entry, position in ENTRANCES:
                client.command(".go xyz " + " ".join(map(str, position)) + " 0")
                trigger(client, entry)
                assert client.map_id == 903 and math.dist(client.position[:3], INSIDE[:3]) < 1
                check("Old Ironforge entrance reaches the shared interior landing", trigger=entry,
                      outside=position, inside=client.position)
                client.command(".go xyz -110 0 11.045 903")
                trigger(client, EXIT_TRIGGER)
            client.command(".go xyz " + " ".join(map(str, OUTSIDE)) + " 0")
            trigger(client, ENTRY_TRIGGER)
            client.command(".go xyz 160 0 0.1 903")
            client.select(guid)
            client.command(".cheat god off")
            client.command(".die")
            assert client.field(guid, 24) == 0
            client.send(0x15A, bytes(1))
            client.poll(1.8)
            assert client.map_id == 903 and math.dist(client.position[:3], INSIDE[:3]) < 1
            hp, maximum = client.field(guid, 24), client.field(guid, 32)
            assert hp > 0 and 0.49 <= hp / maximum <= 0.65, (hp, maximum)
            check("Easy Respawn release returns alive to the interior entrance", hp=hp, maximum=maximum,
                  map=client.map_id, position=client.position)
            client.command(".go xyz 160 0 -79 903")
            client.poll(.5)
            assert client.field(guid, 24) > 0
            client.command(".go xyz 160 0 -81 903")
            client.poll(.5)
            assert client.field(guid, 24) == 0
            check("Void death plane kills below Z -80 and leaves the upper side alive")
            client.send(0x15A, bytes(1))
            client.poll(1)
            assert client.map_id == 903 and client.field(guid, 24) > 0
            assert math.dist(client.position[:3], INSIDE[:3]) < 1
            check("Release after a void fall resurrects at the safe Hall entrance")
            for start, end in (((-90, 0, 10.4), (160, 0, 0.1)), ((160, 0, 0.1), (350, 0, 0.1))):
                client.command(".go xyz " + " ".join(map(str, end)) + " 903")
                client.command(".npc add temp 31146")
                dummy = client.units[31146]
                try:
                    client.command(".go xyz " + " ".join(map(str, start)) + " 903")
                    client.select(dummy)
                    text = command(client, ".mmap path")
                    match = re.search(r"Result: true - Length: (\d+) - Type: (\d+)", text)
                    assert match and int(match[1]) >= 2 and int(match[2]) == 1, text
                    check("Live Detour route across the dungeon", start=start, end=end, output=text)
                finally:
                    client.select(dummy)
                    client.command(".npc delete")
            client.command(".go xyz -9515 -246 60 0")
        # A raid-shaped test group can hold six people while the normal instance enforces its cap.
        classes = (1, 2, 4, 5, 8, 9)
        names = ("Thanesone", "Thanestwo", "Thanesthree", "Thanesfour", "Thanesfive", "Thanessix")
        with ExitStack() as stack:
            people = []
            for character_class, name in zip(classes, names):
                client, guid, _ = stack.enter_context(base.fixture(1, character_class, name))
                client.select(guid)
                client.command(f".character level {name} 13")
                people.append((client, guid, name))
            leader = people[0][0]
            leader.send(0x6E, names[1].encode() + b"\0" + bytes(4))
            leader.poll(.4)
            people[1][0].poll(.4)
            people[1][0].send(0x72, bytes(4))
            people[1][0].poll(.5)
            leader.poll(.5)
            leader.send(0x28E)
            leader.poll(.5)
            for other, guid, name in people[2:]:
                leader.command(f".group join {names[0]} {name}")
                other.poll(.3)
            group = command(leader, ".group list " + names[0])
            assert "Group type: Raid and consists of 6 players." in group, group
            instances = []
            for index, (client, guid, name) in enumerate(people):
                entry, position = ENTRANCES[index % len(ENTRANCES)]
                client.command(".go xyz " + " ".join(map(str, position)) + " 0")
                trigger(client, entry)
                if index < 5:
                    assert client.map_id == 903, (index, command(client, ".gps"))
                    gps = command(client, ".gps")
                    instances.append(int(re.search(r"InstanceID: (\d+)", gps)[1]))
                else:
                    assert client.map_id == 0 and client.aborted, (client.map_id, client.aborted)
            assert len(set(instances)) == 1 and instances[0] > 0, instances
            check("Five players enter the shared normal instance; sixth is rejected",
                  instance=instances[0], rejected_transfer=people[5][0].aborted)
            for client, guid, name in people:
                client.command(".go xyz -9515 -246 60 0")
            leader.command(".group disband")
        report["passed"] = True
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        report["cleanup_complete"] = bool(report["cleanup"]) and all(r["complete"] for r in report["cleanup"])
        save(ROOT / "Reports/Runtime.json", report)
    assert report["cleanup_complete"]


if __name__ == "__main__":
    main()
