"""Exercise real WXLGO1 requests and public GO scale fields with disposable native 12340 sessions."""
from contextlib import ExitStack
import math
import re
import struct
import sys
import traceback
import zlib

from scale_common import REPO, ROOT, load, query, save
import fixtures

sys.path.insert(0, str(REPO / "apps/lightforged-warframe"))
import class_native_validation as base


def values(data, at):
    blocks = data[at]
    assert blocks == 1, "The fixture expects the native one-block GameObject value mask"
    mask = struct.unpack_from("<I", data, at + 1)[0]
    assert mask < 1 << 30
    at += 5
    result = {}
    for index in range(32):
        if mask & 1 << index:
            result[index] = struct.unpack_from("<I", data, at)[0]
            at += 4
    return result


class ScaleClient(base.ClassClient):
    def __init__(self, key):
        super().__init__(key)
        self.addons = []
        self.selection = None
        self.wire_scales = {}
        self.created_scales = []
        self.nearby_id = 0

    def receive(self):
        opcode, body = super().receive()
        if opcode in (0x96, 0x3B3) and b"WXLGO1\t" in body:
            fields = body.split(b"WXLGO1\t", 1)[1].split(b"\0", 1)[0].decode().split("|")
            self.addons.append(fields)
            if fields[0] == "SELECTED":
                self.selection = dict(spawn=int(fields[1]), nonce=int(fields[12]), sequence=0,
                                      guid=int(fields[13], 16), x=float(fields[4]), y=float(fields[5]),
                                      z=float(fields[6]), dirty=fields[10] == "1")
            elif fields[0] == "STATE" and self.selection and int(fields[10]) == self.selection["nonce"]:
                self.selection.update(sequence=int(fields[11]), guid=int(fields[12], 16),
                                      x=float(fields[2]), y=float(fields[3]), z=float(fields[4]),
                                      dirty=fields[8] == "1")
            elif fields[0] == "DESELECTED":
                self.selection = None
        if opcode in (0xA9, 0x1F6):
            data = zlib.decompress(body[4:]) if opcode == 0x1F6 else body
            # Decode only fixture GO CREATE blocks. Check GUID, type, entry and public GUID fields;
            # arbitrary movement/value bytes cannot establish a successful scale observation.
            for marker in range(4, len(data) - 4):
                if data[marker] not in (2, 3):
                    continue
                try:
                    guid, at = base.unpacked(data, marker + 1)
                    if guid >> 48 != 0xF110 or (guid >> 24) & 0xFFFFFF != fixtures.ENTRY or data[at] != 5:
                        continue
                    flags = struct.unpack_from("<H", data, at + 1)[0]
                    assert not flags & (0x20 | 0x80 | 0x4)
                    at += 3
                    if flags & 0x100:
                        _, at = base.unpacked(data, at)
                        at += 32
                    elif flags & 0x40:
                        at += 16
                    at += 4 * bool(flags & 0x8) + 4 * bool(flags & 0x10) + 4 * bool(flags & 0x2)
                    at += 8 * bool(flags & 0x200)
                    fields = values(data, at)
                    assert fields[3] == fixtures.ENTRY and fields[0] | fields[1] << 32 == guid
                    scale = struct.unpack("<f", struct.pack("<I", fields[4]))[0]
                    assert math.isfinite(scale) and scale > 0
                    self.wire_scales[guid] = scale
                    self.created_scales.append(dict(guid=f"{guid:016X}", scale=scale))
                except (AssertionError, IndexError, KeyError, struct.error):
                    continue
            for guid in tuple(self.wire_scales):
                needle = b"\0" + base.native.packed(guid)
                start = 4
                while (at := data.find(needle, start)) >= 0:
                    start = at + len(needle)
                    try:
                        fields = values(data, start)
                        if 4 in fields:
                            scale = struct.unpack("<f", struct.pack("<I", fields[4]))[0]
                            assert math.isfinite(scale) and scale > 0
                            self.wire_scales[guid] = scale
                    except (AssertionError, IndexError, struct.error):
                        pass
        return opcode, body

    def request(self, payload):
        name = query(f"SELECT name FROM acore_characters.characters WHERE guid={self.player_guid};")[0]["name"]
        start = len(self.addons)
        self.send(0x95, struct.pack("<II", 7, 0xFFFFFFFF) + name.encode() + b"\0WXLGO1\t"
                  + payload.encode() + b"\0")
        self.poll(.65)
        return self.addons[start:]

    def choose(self, spawn):
        self.nearby_id += 1
        rows = self.request(f"NEARBY|{self.nearby_id}")
        assert any(row[0] == "NEARBY_ITEM" and int(row[3]) == spawn for row in rows), rows
        rows = self.request(f"SELECT_NEARBY|{self.nearby_id}|{spawn}")
        assert self.selection and self.selection["spawn"] == spawn, rows
        return self.selection.copy()

    def selected_request(self, operation, extra=None):
        selected = self.selection
        assert selected
        payload = f"{operation}|{selected['nonce']}|{selected['spawn']}|{selected['sequence']}"
        if extra is not None:
            payload += "|" + str(extra)
        return self.request(payload)


def assert_ack(rows, operation):
    assert any(row[0] == "ACK" and row[1] == operation for row in rows), rows
    assert not any(row[0] == "ERROR" for row in rows), rows


def assert_error(rows, code):
    assert any(row[0] == "ERROR" and row[1] == code for row in rows), rows
    assert not any(row[0] == "ACK" for row in rows), rows


def database_size():
    return float(query(f"SELECT size FROM gameobject_template WHERE entry={fixtures.ENTRY};")[0]["size"])


def floor_height(client):
    client.select(client.player_guid)
    start = len(client.packets)
    client.command(".gps")
    text = "\n".join(body.decode("utf-8", errors="replace") for opcode, body in client.packets[start:]
                     if opcode == 0x96)
    match = re.search(r"FloorZ: ([-\d.]+)", text)
    assert match, text
    return float(match[1])


def main():
    assert load("Installed.json")["installed"] and not load("Fixture.json")["cleaned"]
    report = dict(passed=False, tests=[], cleanup=[], mode_name="TemplateSize",
                  rendered_mouse_interaction_verified=False)
    base.ROOT, base.REPORT, base.ClassClient = ROOT, report, ScaleClient

    def check(test, **evidence):
        report["tests"].append(dict(test=test, **evidence))
        save("Reports/Runtime_Progress.json", report)
        print("PASS:", test, flush=True)

    try:
        with ExitStack() as stack:
            people = []
            for character_class, name in ((1, "Scalefirst"), (2, "Scalesecond")):
                client, guid, _ = stack.enter_context(base.fixture(1, character_class, name))
                client.player_guid = guid
                client.command(".gm on")
                client.command(".modify phase 32768")
                people.append(client)
            first, second = people
            # Stay above the unselected second brazier. The Map dynamic-tree ray must follow its size.
            first.command(".go xyz -9495 -246 80 0")
            initial_floor = floor_height(first)
            assert initial_floor > 60
            second.command(".go xyz -100 0 11.045 903")
            first_rows, second_rows = first.request("HELLO"), second.request("HELLO")
            assert all(any(row[:2] == ["CAP", "1"] and row[3] == "1" for row in rows)
                       for rows in (first_rows, second_rows)), (first_rows, second_rows)
            selected = first.choose(fixtures.SPAWNS[0])
            other_spawn = first.choose(fixtures.SPAWNS[1])
            first.choose(fixtures.SPAWNS[0])
            second.choose(fixtures.SPAWNS[2])
            check("Authorized capability and nearby selection work on continent and instance maps")
            assert abs(database_size() - 1.36) < .00001
            assert_ack(first.selected_request("SET_SIZE", "2"), "SET_SIZE")
            assert first.selection["guid"] != selected["guid"]
            second.poll(1)
            for client, guid in ((first, first.selection["guid"]), (first, other_spawn["guid"]),
                                 (second, second.selection["guid"])):
                assert abs(client.wire_scales[guid] - 2) < .00001, (guid, client.wire_scales)
            assert database_size() == 2
            scaled_floor = floor_height(first)
            expected_floor = 60 + (initial_floor - 60) * 2 / 1.36
            assert abs(scaled_floor - expected_floor) < .002, (initial_floor, scaled_floor, expected_floor)
            check("Size commits to SQL and updates selected, other loaded and cross-map public scale fields",
                  first_scales=first.wire_scales, instance_scales=second.wire_scales)
            check("An unselected brazier's collision surface follows its applied size",
                  before=initial_floor, after=scaled_floor, expected=expected_floor)
            third, guid, _ = stack.enter_context(base.fixture(1, 4, "Scalelater"))
            third.player_guid = guid
            third.command(".modify phase 32768")
            third.command(".go xyz -100 0 11.045 903")
            assert third.created_scales and all(abs(row["scale"] - 2) < .00001 for row in third.created_scales)
            check("Later Hall loading receives the updated size", create_fields=third.created_scales)
            denied = third.request("SET_SIZE|1|9899903|0|50")
            assert any(row[:2] == ["CAP", "0"] for row in denied) and database_size() == 2
            check("GM mode is required for a size mutation")
            assert_ack(first.selected_request("UNDO_SIZE"), "UNDO_SIZE")
            assert abs(database_size() - 1.36) < .00001
            assert abs(floor_height(first) - initial_floor) < .002
            check("Separate size undo restores the persisted template size")
            for value in ("0", "-1", "0.009", "101", "nan", "inf", "invalid"):
                assert_error(first.selected_request("SET_SIZE", value), "BAD_SIZE")
            assert abs(database_size() - 1.36) < .00001
            check("Non-finite, malformed and out-of-range sizes are rejected without a database change")
            selection = first.selection.copy()
            assert_error(first.request(f"SET_SIZE|{selection['nonce'] + 100}|{selection['spawn']}|0|3"),
                         "STALE_SELECTION")
            check("Stale selection requests cannot resize another selection")
            assert_ack(first.selected_request("SET_SIZE", "1.75"), "SET_SIZE")
            assert_ack(second.selected_request("SET_SIZE", "1.25"), "SET_SIZE")
            assert_error(first.selected_request("UNDO_SIZE"), "SIZE_UNDO_STALE")
            assert database_size() == 1.25
            check("Another GM's newer template edit prevents stale size undo")
            selected = first.selection
            rows = first.request(f"PREVIEW2|{selected['nonce']}|{selected['spawn']}|1|"
                                 f"{selected['x'] + 1}|{selected['y']}|{selected['z']}|0|0|0")
            assert_ack(rows, "PREVIEW2")
            assert first.selection["dirty"]
            assert_error(first.selected_request("SET_SIZE", "3"), "UNSAVED_TRANSFORM")
            assert_ack(first.selected_request("CANCEL"), "CANCEL")
            assert not first.selection["dirty"] and database_size() == 1.25
            check("Unsaved position previews block template sizing and cancel independently")
            assert_ack(first.selected_request("SET_SIZE", "1.36"), "SET_SIZE")
            fixture = load("Fixture.json")
            actual = query(f"SELECT * FROM gameobject_template WHERE entry={fixtures.ENTRY};")
            assert actual == fixture["template"], "A template field other than size was changed"
            actual_spawns = query(f"SELECT * FROM gameobject WHERE id={fixtures.ENTRY} ORDER BY guid;")
            assert actual_spawns == fixture["placements"]
            history = query("SELECT gameobject_entry,spawn_guid,editor_account,editor_guid,action,"
                            "before_size,after_size "
                            f"FROM mod_warcraftxl_go_template_size_history WHERE gameobject_entry={fixtures.ENTRY} "
                            "ORDER BY id;")
            assert len(history) == 5 and {row["action"] for row in history} == {"1", "2"}, history
            check("Audit records successful size changes; placement and all other template fields stay unchanged",
                  history=history)
            # Remove through the core first, so map objects and the spawn cache are cleaned too.
            first.request("DISARM")
            second.request("DISARM")
            for spawn in fixtures.SPAWNS[:2]:
                first.command(f".gobject delete {spawn}")
            second.command(f".gobject delete {fixtures.SPAWNS[2]}")
            third.command(f".gobject delete {fixtures.SPAWNS[2]}")
            third.poll(.5)
            assert not query(f"SELECT guid FROM gameobject WHERE id={fixtures.ENTRY};")
        fixtures.cleanup_database()
        report.update(passed=True, cleanup_complete=all(row["complete"] for row in report["cleanup"])
                      and load("Fixture.json")["cleaned"])
    except Exception as error:
        report.update(error=str(error), traceback=traceback.format_exc())
        save("Reports/Runtime.json", report)
        raise
    finally:
        save("Reports/Runtime.json", report)
    assert report["passed"] and report["cleanup_complete"]
    print("All native size-editor checks passed; disposable fixtures cleaned", flush=True)


if __name__ == "__main__":
    main()
