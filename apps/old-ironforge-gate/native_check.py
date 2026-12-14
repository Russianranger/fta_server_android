"""Exercise the deployed keyed door using a disposable private-phase native session."""
import argparse
from pathlib import Path
import struct
import sys
import time
import traceback
import zlib

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'apps/lightforged-warframe'))
import class_native_validation as base
from native_validation import native, unpacked


class DoorClient(base.ClassClient):
    def __init__(self, key):
        super().__init__(key)
        self.door, self.states = None, []
        self.state_times = []

    def receive(self):
        opcode, body = super().receive()
        if opcode in (0xA9, 0x1F6):
            data = zlib.decompress(body[4:]) if opcode == 0x1F6 else body
            if self.door is None:
                for at in range(4, len(data) - 3):
                    if data[at] in (2, 3):
                        try:
                            guid, end = unpacked(data, at + 1)
                            if guid >> 48 == 0xF110 and (guid >> 24) & 0xFFFFFF == 900950 and data[end] == 5:
                                self.door = guid
                        except (IndexError, struct.error):
                            pass
            if self.door:
                marker = b'\0' + native.packed(self.door)
                at = data.find(marker, 4)
                while at >= 0:
                    try:
                        cursor = at + len(marker)
                        words, cursor = data[cursor], cursor + 1
                        assert words == 1
                        mask, = struct.unpack_from('<I', data, cursor)
                        cursor += 4
                        fields = {}
                        for bit in range(32):
                            if mask & (1 << bit):
                                fields[bit], = struct.unpack_from('<I', data, cursor)
                                cursor += 4
                        if 17 in fields:
                            self.states.append(fields[17] & 255)
                            self.state_times.append(time.monotonic())
                    except (IndexError, AssertionError, struct.error):
                        pass
                    at = data.find(marker, at + len(marker))
        return opcode, body

    def use_key(self, item):
        self.send(0xAB, struct.pack('<BBBIQIBI', 255, int(item['slot']), 1, 3366,
            0x4000000000000000 | int(item['guid']), 0, 0, 0x800) + native.packed(self.door))
        self.poll(1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    report = dict(passed=False, mode_name='Old_Ironforge_Key', tests=[], cleanup=[],
        mode='Real build-12340 protocol; disposable character and temporary private-phase door',
        rendered_client_verified=False)
    base.ROOT, base.REPORT, base.ClassClient = args.root, report, DoorClient
    try:
        permanent = base.query('SELECT * FROM gameobject WHERE id=900950 ORDER BY guid;')
        with base.fixture(1, 1, 'Ironforgekey') as (client, player, _):
            client.command('.gobject add temp 900950 60')
            assert client.door, 'Native door did not spawn'
            client.select(player)
            client.command('.learn 3365')
            client.send(0x12E, struct.pack('<BIBI', 1, 3365, 0, 0x800) + native.packed(client.door))
            client.poll(1)
            assert 0 not in client.states, ('Keyless opening changed door state', client.states)
            assert any(op == 0x130 and len(body) >= 6 and struct.unpack_from('<I', body, 1)[0] == 3365
                       for op, body in client.packets), 'Expected native locked spell failure'
            report['tests'].append(dict(test='Opening without a key rejected', passed=True))
            client.command('.additem 11000')
            client.command('.additem 900950')
            client.command('.save')
            items = base.query('SELECT c.slot,i.guid,i.itemEntry FROM acore_characters.character_inventory c '
                'JOIN acore_characters.item_instance i ON c.item=i.guid '
                f'WHERE c.guid={player} AND i.itemEntry IN (11000,900950);')
            assert len(items) == 2, items
            wrong = next(row for row in items if int(row['itemEntry']) == 11000)
            correct = next(row for row in items if int(row['itemEntry']) == 900950)
            client.use_key(wrong)
            assert 0 not in client.states, ('Wrong key opened the door', client.states)
            report['tests'].append(dict(test='Unrelated Shadowforge key rejected', passed=True))
            client.use_key(correct)
            client.poll(5)
            assert 0 in client.states, ('Correct key did not open native door', client.states)
            assert any(result['spell'] == 3366 for result in client.cast_results), client.cast_results
            report['tests'].append(dict(test='Old Ironforge key opens native door', passed=True))
            client.poll(11)
            assert client.states[-1] == 1, ('Door did not close automatically', client.states)
            elapsed = client.state_times[-1] - client.state_times[client.states.index(0)]
            assert 9.5 <= elapsed <= 12.5, ('Unexpected close delay', elapsed)
            client.command('.save')
            remaining = base.query('SELECT count FROM acore_characters.item_instance '
                f"WHERE guid={int(correct['guid'])} AND itemEntry=900950;")
            assert remaining == [dict(count='1')], remaining
            report['tests'].append(dict(test='Door closes after 10 seconds and key remains reusable', passed=True,
                                        native_states=client.states, close_delay_seconds=elapsed))
        assert base.query('SELECT * FROM gameobject WHERE id=900950 ORDER BY guid;') == permanent
        report['permanent_gates_preserved'] = [int(row['guid']) for row in permanent]
        report['normal_rendered_client_click_verified'] = False
        report['passed'] = True
    except BaseException:
        report['error'] = traceback.format_exc()
        raise
    finally:
        report['cleanup_complete'] = bool(report['cleanup']) and all(row['complete'] for row in report['cleanup'])
        base.save(args.root / 'Reports/Native_Key_Check.json', report)
    assert report['passed'] and report['cleanup_complete']
    print('Native lock, wrong-key rejection, opening, auto-close and reusable key passed.', flush=True)


if __name__ == '__main__':
    main()
