"""Exercise real Feral spells with disposable build-12340 characters in a private phase."""
import argparse
import re
import struct
import time
import traceback

from feral_common import ABSORB, DEBUFF, PRIMAL, READY, ROAR, ROOT, THRASH, module, save

base = module("feral_class_native", "apps/lightforged-warframe/class_native_validation.py")
base.ROOT = ROOT
native, unpacked = base.native, base.unpacked
REPORT = dict(passed=False, tests=[], cleanup=[], mode_name="Feral",
              mode="Native build-12340 game sessions; no rendered client")
base.REPORT = REPORT


class FeralClient(base.ClassClient):
    def __init__(self, key):
        super().__init__(key)
        self.active_auras = {}
        self.speeds = []

    def receive(self):
        opcode, body = super().receive()
        if opcode == 0x496:
            target, at = unpacked(body)
            slot, spell = struct.unpack_from("<BI", body, at)
            if not spell:
                self.active_auras.pop((target, slot), None)
            else:
                flags = body[at + 5]
                pos = at + 8
                caster = target
                if not flags & 8:
                    caster, pos = unpacked(body, pos)
                aura = dict(spell=spell, caster=caster)
                if flags & 32:
                    aura["maximum"], aura["duration"] = struct.unpack_from("<II", body, pos)
                self.active_auras[(target, slot)] = aura
        if opcode == 0x24E:
            _, at = unpacked(body)
            _, at = unpacked(body, at)
            if struct.unpack_from("<I", body, at + 8)[0] == 3:
                self.ticks[-1]["critical"] = bool(body[at + 32])
        if opcode == 0x14A:
            flags = struct.unpack_from("<I", body)[0]
            _, at = unpacked(body, 4)
            _, at = unpacked(body, at)
            count = body[at + 8]
            absorb = sum(struct.unpack_from("<" + "I" * count, body, at + 9 + 12 * count)) if flags & 0x60 else 0
            self.melee[-1].update(time=time.monotonic(), absorb=absorb)
        if opcode == 0xE2:
            guid, at = unpacked(body)
            counter = struct.unpack_from("<I", body, at)[0]
            speed = struct.unpack_from("<f", body, len(body) - 4)[0]
            self.speeds.append(dict(time=time.monotonic(), guid=guid, speed=speed))
            self.send(0xE3, native.packed(guid) + struct.pack("<I", counter) + self.movement() + struct.pack("<f", speed))
        return opcode, body

    def has_aura(self, target, spell):
        return any(t == target and r["spell"] == spell for (t, _), r in self.active_auras.items())

    def cast(self, spell, vehicle=None, destination=None):
        super().cast(spell, vehicle, destination)
        self.poll(.5)

    def self_command(self, guid, command):
        self.select(guid)
        self.command(command)
        if command == ".reload spell_proc":
            self.poll(1.5)

    def field(self, guid, index, timeout=5):
        self.select(guid)
        start = len(self.packets)
        self.command(f".debug getvalue {index} 1")
        deadline = time.monotonic() + timeout
        while True:
            for op, body in self.packets[start:]:
                if op == 0x96:
                    match = re.search(rf" in {index} is: (\d+)", body.decode("utf-8", errors="replace"))
                    if match:
                        return int(match[1])
            assert time.monotonic() < deadline, ("Field query timed out", guid, index)
            self.poll(.1)

    def logout(self):
        self.command(".gm on")
        self.send(0x4B)
        self.wait(0x4D, 45)


base.ClassClient = FeralClient


def check(label, evidence=True):
    REPORT["tests"].append(dict(test=label, evidence=evidence))
    save(ROOT / "Reports/Native_Feral_Progress.json", REPORT)
    print("PASS:", label, flush=True)


def form(client, guid, spell):
    for aura in (5487, 9634, 768):
        client.self_command(guid, f".unaura {aura}")
    client.self_command(guid, ".modify mana 10000")
    client.cast_unit(spell, guid)
    client.poll(1.3)
    assert client.field(guid, 122) >> 24 == {5487: 5, 9634: 8, 768: 1}[spell]


def roar():
    with base.fixture(4, 11, "Feralroar") as (client, guid, spawn):
        trainer = spawn(5504)
        client.self_command(guid, ".modify money 1000000")
        client.self_command(guid, ".character level Feralroar 9")
        catalog = client.trainer(trainer)
        assert catalog[ROAR] == dict(state=1, level=10, previous=0), catalog.get(ROAR)
        client.buy(trainer, ROAR, success=False)
        client.self_command(guid, ".character level Feralroar 10")
        assert client.trainer(trainer)[ROAR]["state"] == 0
        client.buy(trainer, ROAR)
        assert ROAR in client.learned
        check("Stampeding Roar is unavailable at level 9 and trainable at level 10 for 3 silver")
        client.self_command(guid, ".learn 5487")
        form(client, guid, 5487)
        baseline_speed = next(r["speed"] for r in reversed(client.speeds) if r["guid"] == guid)
        start = len(client.cast_results)
        client.cast(ROAR)
        cast = [r for r in client.cast_results[start:] if r["spell"] == ROAR]
        assert cast and guid in cast[-1]["hits"], (cast, client.cast_results[-5:])
        aura = next(r for (t, _), r in client.active_auras.items() if t == guid and r["spell"] == ROAR)
        assert aura["maximum"] == 6000 and 0 < aura["duration"] <= 6000
        assert any(r["guid"] == guid and abs(r["speed"] - baseline_speed * 1.6) < .001
                   for r in client.speeds), client.speeds
        start = len(client.cast_results)
        client.cast(ROAR)
        assert not any(r["spell"] == ROAR for r in client.cast_results[start:])
        client.poll(6.2)
        assert not client.has_aura(guid, ROAR)
        check("Level-10 Bear Roar grants 60% speed for 6 seconds and rejects an immediate second cast", aura)
        client.self_command(guid, ".character level Feralroar 80")
        for spell in (9634, 768):
            client.self_command(guid, f".learn {spell}")
            form(client, guid, spell)
            client.self_command(guid, f".cooldown {ROAR}")
            client.cast(ROAR)
            assert client.has_aura(guid, ROAR), spell
            client.self_command(guid, f".unaura {ROAR}")
        check("Roar also casts in Cat and Dire Bear Form")
        with base.fixture(1, 1, "Feralally") as (ally, ally_guid, _):
            ally.self_command(ally_guid, ".modify phase 16384")
            ally.self_command(ally_guid, ".go xyz -9515 -243 60 0")
            client.self_command(guid, f".cooldown {ROAR}")
            start = len(client.cast_results)
            client.cast(ROAR)
            assert ally_guid not in [g for r in client.cast_results[start:] if r["spell"] == ROAR for g in r["hits"]]
            client.send(0x6E, b"Feralally\0" + struct.pack("<I", 0))
            ally.poll(.5)
            ally.send(0x72, struct.pack("<I", 0))
            ally.poll(.4)
            client.poll(.4)
            for raid in (False, True):
                if raid:
                    client.send(0x28E)
                    client.poll(.5)
                    client.send(0x27E, b"Feralally\0\x01")
                    client.poll(.5)
                client.self_command(guid, f".cooldown {ROAR}")
                start = len(client.cast_results)
                client.cast(ROAR)
                ally.poll(.4)
                hits = [g for r in client.cast_results[start:] if r["spell"] == ROAR for g in r["hits"]]
                assert guid in hits and ally_guid in hits, (raid, hits)
                check("Roar reaches a nearby " + ("raid member in another subgroup" if raid else "party member"), hits)
                client.self_command(guid, f".unaura {ROAR}")
                ally.self_command(ally_guid, f".unaura {ROAR}")
            ally.self_command(ally_guid, ".go xyz -9490 -246 60 0")
            client.self_command(guid, f".cooldown {ROAR}")
            start = len(client.cast_results)
            client.cast(ROAR)
            assert ally_guid not in [g for r in client.cast_results[start:] if r["spell"] == ROAR for g in r["hits"]]
            check("Roar excludes unrelated players and group members outside 10 yards")


def swipe():
    with base.fixture(4, 11, "Feralswipe") as (client, guid, spawn):
        near = [spawn(31146, -9512.5, -246), spawn(31146, -9515, -243)]
        far = spawn(31146, -9495, -246)
        for spell in (9634, 48562, 33878, 63503):
            client.self_command(guid, f".learn {spell}")
        form(client, guid, 9634)
        client.self_command(guid, ".cheat power on")
        client.self_command(guid, ".maxskill")
        client.self_command(guid, ".aura 62627")  # Hit and expertise, on this disposable character.
        client.self_command(guid, ".debug setvalue 1029 100.0")
        start, tick_start = len(client.damage), len(client.ticks)
        client.cast(48562)
        hits = [r for r in client.damage[start:] if r["spell"] == 48562 and r["damage"] > 0]
        assert {r["target"] for r in hits} == set(near), (hits, client.cast_results[-6:])
        expected = {r["target"]: max(1, int(r["damage"] * .35) // 4) for r in hits}
        first = min(r["time"] for r in hits)
        client.poll(max(0, first + 1.8 - time.monotonic()))
        client.cast(48562)
        client.poll(max(0, first + 3.5 - time.monotonic()))
        ticks = [r for r in client.ticks[tick_start:] if r["spell"] == THRASH]
        assert {r["target"] for r in ticks} == set(near) and len(ticks) == 2, ticks
        assert all(r["damage"] == expected[r["target"]] and 2.6 <= r["time"] - first <= 3.5 for r in ticks), (expected, ticks)
        check("Swipe bleeds both successfully hit enemies; a refresh does not add or postpone the first tick", ticks)
        client.cast_unit(33878, near[0])
        client.self_command(guid, ".debug setvalue 1029 100.0")
        client.poll(max(0, first + 6.7 - time.monotonic()))
        client.cast(48562)
        assert set(client.cast_results[-1]["hits"]) == set(near), client.cast_results[-1]
        client.poll(max(0, first + 18.4 - time.monotonic()))
        ticks = [r for r in client.ticks[tick_start:] if r["spell"] == THRASH]
        for target in near:
            records = [r for r in ticks if r["target"] == target]
            assert len(records) == 6, records
            assert all(not r["critical"] for r in records), records
            assert all(2.6 <= b["time"] - a["time"] <= 3.4 for a, b in zip(records, records[1:])), records
            for index, row in enumerate(records):
                damage = int(expected[target] * (1.3 if target == near[0] and index > 0 else 1))
                assert abs(row["damage"] - damage) <= 1, (target, expected, records)
        assert all(r["target"] != far for r in ticks)
        check("Refreshes preserve the snapshot and 3-second cadence; Mangle amplifies it and Primal Gore does not crit", ticks)
        end = len(client.ticks)
        client.poll(4)
        assert not any(r["spell"] == THRASH for r in client.ticks[end:])
        check("The refreshed bleed expires without stacking or producing an extra tick")


def tooth():
    with base.fixture(4, 11, "Feraltooth") as (client, guid, spawn):
        target = spawn(123, -9512, -246)
        client.select(target)
        for command in (".npc set level 80", ".debug setvalue 70 400.0", ".debug setvalue 71 400.0",
                        ".debug setvalue 24 200000", ".debug setvalue 32 200000"):
            client.command(command)
        for spell in (9634, 48480, PRIMAL[-1]):
            client.self_command(guid, f".learn {spell}")
        client.self_command(guid, ".reload spell_proc")
        form(client, guid, 9634)
        client.self_command(guid, ".cheat power on")
        client.self_command(guid, ".maxskill")
        client.self_command(guid, ".aura 62627")
        client.self_command(guid, ".cheat god off")
        client.self_command(guid, ".modify hp 100000")
        client.self_command(guid, ".aura " + str(READY))
        start = len(client.cast_results)
        client.cast_unit(48480, target)
        client.send(0x141, struct.pack("<Q", target))
        for _ in range(15):
            client.poll(.5)
            if any(r["spell"] == 48480 and target in r["hits"] for r in client.cast_results[start:]):
                break
        assert any(r["spell"] == 48480 and target in r["hits"] for r in client.cast_results[start:]), client.cast_results[-10:]
        client.send(0x142)
        client.poll(.2)
        for _ in range(15):
            client.poll(.5)
            protected = [r for r in client.melee if r["attacker"] == target and r["target"] == guid and r["absorb"]]
            if protected:
                break
        assert len(protected) == 1, (protected, client.melee[-15:], client.cast_results[-12:])
        hit = protected[0]
        assert abs(hit["absorb"] - (hit["damage"] + hit["absorb"]) * .25) <= 1, hit
        assert not client.has_aura(target, DEBUFF)
        check("An empowered Maul reduces the enemy's next auto-attack by 25% and consumes its debuff", hit)
        client.poll(6)
        assert len([r for r in client.melee if r["attacker"] == target and r["absorb"]]) == 1
        check("Subsequent auto-attacks do not reuse the one-hit protection")
        client.self_command(guid, ".cheat god on")
        client.self_command(guid, f".unaura {READY}")
        client.self_command(guid, ".maxskill")
        client.self_command(guid, ".debug setvalue 62 200.0")  # GetAttackTime reads floating-point milliseconds.
        client.select(target)
        client.send(0x141, struct.pack("<Q", target))
        for _ in range(30):
            client.poll(.5)
            if client.has_aura(guid, READY):
                break
        client.send(0x142)
        assert client.has_aura(guid, READY), (client.melee[-20:], client.auras[-20:])
        check("Bear melee attacks naturally activate Tooth and Claw")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("roar", "swipe", "tooth"))
    args = parser.parse_args()
    REPORT["mode_name"] = "Feral_" + args.mode
    try:
        globals()[args.mode]()
        REPORT["passed"] = True
    except Exception:
        REPORT["failure"] = traceback.format_exc()
        raise
    finally:
        save(ROOT / ("Reports/Native_Feral_" + args.mode + ".json"), REPORT)
