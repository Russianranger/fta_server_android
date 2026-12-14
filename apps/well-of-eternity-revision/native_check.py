"""Exercise the deployed council split, private alchemy channel and outro movement."""
from datetime import datetime, timezone
import re
import struct
import sys
import time
import traceback
from release import REPO, ROOT, connect, module, save

fixture = module("well_revision_packet_fixture", "apps/lightforged-warframe/class_native_validation.py")
fixture.ROOT = ROOT
fixture.REPORT = dict(passed=False, tests=[], cleanup=[], mode_name="well_revision",
    mode="Native build-12340 packets; rendered visuals and heard audio unverified")


class WellClient(fixture.ClassClient):
    def __init__(self, key):
        super().__init__(key)
        self.casts = []
        self.sounds = []
        self.soul_falls = []

    def logout(self):
        # Failure cleanup must also leave combat before requesting the normal logout/delete sequence.
        self.command(".gm on")
        self.command(".go xyz -9515 -246 60 0")
        super().logout()

    def receive(self):
        opcode, body = super().receive()
        if opcode == 0x132:
            source, at = fixture.unpacked(body)
            caster, at = fixture.unpacked(body, at)
            spell = struct.unpack_from("<I", body, at + 1)[0]
            self.casts.append(dict(time=time.monotonic(), source=source, caster=caster, spell=spell))
        if opcode in (0x278, 0x2D2):
            self.sounds.append(struct.unpack_from("<I", body)[0])
        if opcode == 0xDD:
            guid, at = fixture.unpacked(body)
            if (guid >> 24) & 0xffffff == 939027:
                origin = struct.unpack_from("<3f", body, at + 1)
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
                    self.soul_falls.append(dict(origin=origin, destination=end, flags=flags, duration=duration))
        return opcode, body


def check(label, evidence):
    fixture.REPORT["tests"].append(dict(test=label, evidence=evidence))
    save(ROOT / "Reports/Native_Well_Progress.json", fixture.REPORT)
    print("PASS:", label, flush=True)


def until(client, condition, timeout, description):
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, description
        client.poll(.3)


def cleanup_collections():
    # Character deletion retains account-wide collections; these disposable accounts are also deleted.
    with connect() as db, db.cursor() as cursor:
        for row in fixture.REPORT["cleanup"]:
            if not row["complete"]:
                continue
            cursor.execute("SELECT id FROM acore_auth.account WHERE id=%s", (row["account"],))
            assert not cursor.fetchall()
            cursor.execute("DELETE FROM acore_characters.custom_unlocked_appearances WHERE account_id=%s",
                           (row["account"],))
            row["collected_appearances_removed"] = cursor.rowcount
        db.commit()


def test(scenes_only=False):
    fixture.ClassClient = WellClient
    with fixture.fixture(1, 1, "Wellraidtest") as (client, player, _):
        client.command(".gm on")
        client.command(".modify phase 1")
        client.command(".go xyz 3449.1 -5266.4 230 939 0")
        client.poll(1)
        client.select(player)
        start = len(client.packets)
        client.command(".gps")
        instance_id = next(int(match[1]) for op, raw in client.packets[start:] if op == 0x96
            for match in [re.search(rb"InstanceID: (\d+)", raw)] if match)
        with connect() as db, db.cursor() as cursor:
            cursor.execute("SELECT guid FROM acore_characters.character_instance WHERE instance=%s", (instance_id,))
            assert all(row["guid"] == player for row in cursor.fetchall()), "Instance is not disposable"
        fixture.REPORT["private_instance"] = instance_id
        client.command(".instance setbossstate 0 3")
        if not scenes_only:
            client.command(".gm off")
            until(client, lambda: len([r for r in client.casts if r["spell"] == 920089]) >= 5,
                  35, "The first five-ray volley did not fire")
            first = [r for r in client.casts if r["spell"] == 920089][:5]
            assert len({r["caster"] for r in first}) == 5
            check("The initial council pair retains five native Glacial Ray channels", first)
            killed = set()
            for wave in range(2):
                until(client, lambda: len({guid for entry, guid in client.units.items()
                    if entry in (939021, 939022, 939023) and guid not in killed}) >= 2,
                    20, "The next council pair did not appear")
                magi = {guid for entry, guid in client.units.items()
                        if entry in (939021, 939022, 939023) and guid not in killed}
                assert len(magi) == 2
                for magus in magi:
                    client.select(magus)
                    client.command(".die")
                killed |= magi
            until(client, lambda: 939043 in client.units, 15, "Final-pair mirror image did not appear")
            image = client.units[939043]
            assert client.field(image, 59) & 33555202 == 33555202
            assert client.field(image, 67) == 939001
            until(client, lambda: any(op == 0x96 and b"Ten Glacial Rays!" in raw
                  for op, raw in client.packets), 12, "Ten-ray warning was not sent")
            start = len(client.casts)
            until(client, lambda: len([r for r in client.casts[start:] if r["spell"] == 920089]) >= 10,
                  5, "Both five-ray fans did not fire")
            split = [r for r in client.casts[start:] if r["spell"] == 920089]
            assert len(split) == 10 and len({r["caster"] for r in split}) == 10
            assert max(r["time"] for r in split) - min(r["time"] for r in split) < .25
            assert 26015 in client.sounds
            check("The final pair creates one image and ten simultaneous channels with original sound 26015",
                  dict(image=image, channels=split, sound=26015))
        # End only this disposable encounter, then verify the scene spell on its actual story actor.
        client.command(".gm on")
        client.command(".instance setbossstate 1 3")
        with connect() as db, db.cursor() as cursor:
            cursor.execute("SELECT position_x,position_y,position_z FROM creature WHERE id=939006 AND map=939")
            location = cursor.fetchone()
        client.command(".go xyz {position_x} {position_y} {position_z} 939 0".format(**location))
        client.poll(1)
        assert 939006 in client.units
        illidan = client.units[939006]
        client.select(illidan)
        start = len(client.casts)
        client.command(".cast self 939155")
        assert any(r["spell"] == 939155 and r["caster"] == illidan
                   for r in client.casts[start:]), client.cast_results[-5:]
        check("Illidan accepts the private native alchemy channel", dict(actor=illidan, spell=939155))
        client.command(".unaura 939155")
        client.select(player)
        client.command(".instance setbossstate 2 3")
        client.command(".go xyz 3421.29 -5467.88 64.59 939 0")
        until(client, lambda: any(abs(r["destination"][2] + 267) < .01 for r in client.soul_falls),
              23, "The Dragon Soul's falling spline was not received")
        fall = next(r for r in client.soul_falls if abs(r["destination"][2] + 267) < .01)
        assert all(abs(a - b) < .01 for a, b in zip(fall["origin"], (3421.29, -5467.88, 64.59)))
        assert all(abs(a - b) < .01 for a, b in zip(fall["destination"], (3421.29, -5467.88, -267)))
        assert fall["flags"] & 0x200 and fall["duration"] > 0
        check("The outro sends an accelerating vertical fall to the requested underwater coordinate", fall)
        client.command(".go xyz -9515 -246 60 0")


if __name__ == "__main__":
    try:
        test("--scenes-only" in sys.argv[1:])
        fixture.REPORT.update(passed=True, verified_utc=datetime.now(timezone.utc).isoformat())
    except Exception:
        fixture.REPORT["error"] = traceback.format_exc()
        raise
    finally:
        cleanup_collections()
        save(ROOT / "Reports/Native_Well.json", fixture.REPORT)
