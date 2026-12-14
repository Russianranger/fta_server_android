"""Binary DBC and local database helpers for the vanilla glyph recipe migration."""
from pathlib import Path
import hashlib
import os
import re
import struct
import subprocess
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / '.codex_work/vanilla-glyph-recipes-20260923'
SERVER = Path(r'F:\Desktop\Dinklepack')
CLIENT = Path(r'G:\WoW Stuff\ChromieCraft_3.3.5a')
MYSQL = Path(r'C:\Program Files\MySQL\MySQL Server 8.4\bin\mysql.exe')
WORK.mkdir(parents=True, exist_ok=True)


def query(sql, database='World', xml=True):
    config = (SERVER / 'configs/worldserver.conf').read_text(encoding='utf-8-sig')
    value = re.search(r'^' + database + r'DatabaseInfo\s*=\s*"([^"]+)"', config, re.M)[1]
    host, port, user, password, db = value.split(';')[:5]
    env = os.environ.copy()
    env['MYSQL_PWD'] = password
    args = [str(MYSQL), '--no-defaults', '--protocol=TCP', '--host=' + host, '--port=' + port,
            '--user=' + user, '--database=' + db, '--default-character-set=utf8mb4']
    args += ['--xml'] if xml else ['--batch', '--raw']
    result = subprocess.run(args, input=sql, text=True, encoding='utf-8', capture_output=True,
                            env=env, timeout=120, creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise RuntimeError(result.stderr)
    if not xml:
        return result.stdout
    tree = ET.fromstring(result.stdout)
    return [{f.attrib['name']: f.text for f in row} for row in tree.findall('row')]


def sha(data):
    return hashlib.sha256(data).hexdigest()


class DBC:
    def __init__(self, data):
        magic, count, self.fields, size, strings = struct.unpack_from('<4s4I', data)
        assert magic == b'WDBC' and size == self.fields * 4
        assert len(data) == 20 + count * size + strings
        self.rows = {r[0]: list(r) for r in struct.iter_unpack('<' + 'I' * self.fields,
                                                           data[20:20 + count * size])}
        assert len(self.rows) == count, 'Duplicate DBC IDs'
        self.strings = bytearray(data[20 + count * size:])

    def string(self, offset):
        return self.strings[offset:self.strings.index(0, offset)].decode('utf-8')

    def add_string(self, value):
        offset = len(self.strings)
        self.strings += value.encode('utf-8') + b'\0'
        return offset

    def encode(self):
        header = struct.pack('<4s4I', b'WDBC', len(self.rows), self.fields, self.fields * 4,
                             len(self.strings))
        return header + b''.join(struct.pack('<' + 'I' * self.fields, *r)
                                 for _, r in sorted(self.rows.items())) + self.strings
