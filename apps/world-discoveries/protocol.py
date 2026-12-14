"""Disposable private-phase protocol test; creates no lasting character or world placements."""
from common import SERVERS
import hashlib
import os
import re
import struct

SERVER = SERVERS['dinklepack']
import hmac
import select
import socket
import time
import zlib

ACCOUNT = 'WDLEVEL20261011'
CHARACTER = 'Wdlowsmoke'


class RC4:
    def __init__(self, key):
        self.s = list(range(256))
        j = 0
        for i in range(256):
            j = (j+self.s[i]+key[i % len(key)]) & 255
            self.s[i], self.s[j] = self.s[j], self.s[i]
        self.i = self.j = 0
        self.update(bytes(1024))

    def update(self, data):
        out = bytearray()
        for b in data:
            self.i = (self.i+1) & 255
            self.j = (self.j+self.s[self.i]) & 255
            self.s[self.i], self.s[self.j] = self.s[self.j], self.s[self.i]
            out.append(b ^ self.s[(self.s[self.i]+self.s[self.j]) & 255])
        return bytes(out)


def packed(guid):
    raw = guid.to_bytes(8, 'little')
    return bytes([sum(1 << i for i, b in enumerate(raw) if b)])+bytes(b for b in raw if b)


class Client:
    def __init__(self, key):
        self.key = key
        self.sock = socket.create_connection(('127.0.0.1', 8085), timeout=10)
        self.recvcrypt = self.sendcrypt = None
        self.packets = []
        self.objects = {}

    def exact(self, n):
        data = b''
        while len(data) < n:
            part = self.sock.recv(n-len(data))
            if not part:
                raise RuntimeError('World session closed')
            data += part
        return data

    def receive(self):
        header = self.exact(4)
        if self.recvcrypt:
            header = self.recvcrypt.update(header)
        if header[0] & 128:
            tail = self.exact(1)
            header += self.recvcrypt.update(tail) if self.recvcrypt else tail
            size = int.from_bytes(bytes([header[0] & 127])+header[1:3], 'big')
            opcode = int.from_bytes(header[3:5], 'little')
        else:
            size = int.from_bytes(header[:2], 'big')
            opcode = int.from_bytes(header[2:4], 'little')
        assert 2 <= size <= 2000000, (opcode, size)
        body = self.exact(size-2)
        self.packets.append((opcode, body))
        if opcode in (0xA9, 0x1F6):
            data = zlib.decompress(body[4:]) if opcode == 0x1F6 else body
            # Read CREATE_OBJECT's packed GUID and type marker, not arbitrary value bytes.
            # The runtime map GUID is independent of the saved database spawn ID.
            for marker in range(4,len(data)-2):
                if data[marker] not in (2,3):continue
                i=marker+1
                mask=data[i]
                n = mask.bit_count()
                if not mask or i+1+n >= len(data) or data[i+1+n]!=5:
                    continue
                raw = bytearray(8)
                j = i+1
                for bit in range(8):
                    if mask & (1 << bit):
                        raw[bit] = data[j]
                        j += 1
                guid = int.from_bytes(raw, 'little')
                entry = (guid >> 24) & 0xFFFFFF
                if guid >> 48 == 0xF110 and 996000 <= entry <= 996039:
                    self.objects[entry] = guid
        return opcode, body

    def send(self, opcode, data=b''):
        header = struct.pack('>H', len(data)+4)+struct.pack('<I', opcode)
        if self.sendcrypt:
            header = self.sendcrypt.update(header)
        self.sock.sendall(header+data)

    def poll(self, seconds=0.3):
        deadline = time.monotonic()+seconds
        while time.monotonic() < deadline:
            if select.select([self.sock], [], [], max(0, deadline-time.monotonic()))[0]:
                self.receive()

    def wait(self, opcode, timeout=15):
        start = len(self.packets)
        deadline = time.monotonic()+timeout
        while time.monotonic() < deadline:
            if select.select([self.sock], [], [], 0.2)[0]:
                current, body = self.receive()
                if current == opcode:
                    return body
        raise RuntimeError(f'Timed out waiting for opcode {opcode:#x}; recent: '+
            str([(hex(o),b.hex() if o==0x130 else len(b)) for o,b in self.packets[start:]]))

    def auth(self):
        opcode, challenge = self.receive()
        assert opcode == 0x1EC
        local = os.urandom(4)
        digest = hashlib.sha1(ACCOUNT.encode()+bytes(4)+local+challenge[4:8]+self.key).digest()
        config = (SERVER/'configs/worldserver.conf').read_text()
        realm = int(re.search(r'^RealmID\s*=\s*(\d+)', config, re.M)[1])
        addon = struct.pack('<I', 8)+zlib.compress(struct.pack('<II', 0, int(time.time())))
        body = struct.pack('<II', 12340, 0)+ACCOUNT.encode()+b'\0'+struct.pack('<I', 0)+local
        body += struct.pack('<IIIQ', 0, 0, realm, 0)+digest+addon
        self.send(0x1ED, body)
        self.recvcrypt = RC4(hmac.new(bytes.fromhex('CC98AE04E897EACA12DDC09342915357'),
                                    self.key, hashlib.sha1).digest())
        self.sendcrypt = RC4(hmac.new(bytes.fromhex('C2B3723CC6AED9B5343C53EE2F4367CE'),
                                    self.key, hashlib.sha1).digest())
        assert self.wait(0x1EE)[0] == 0x0C, 'Disposable account authentication failed'

    def login(self, guid):
        self.send(0x37)
        self.wait(0x3B)
        self.send(0x3D, struct.pack('<Q', guid))
        self.wait(0x236)
        self.poll(2)

    def command(self, text):
        self.send(0x95, struct.pack('<II', 1, 7)+text.encode()+b'\0')
        self.poll(0.6)

    def opening(self, guid):
        self.send(0x12E, struct.pack('<BIBI', 1, 3365, 0, 0x800)+packed(guid))
        body = self.wait(0x160, 15)
        assert int.from_bytes(body[:8], 'little') == guid and body[13] > 0, body.hex()
        count = body[13]
        return [dict(slot=body[14+i*22], item=int.from_bytes(body[15+i*22:19+i*22], 'little'),
            count=int.from_bytes(body[19+i*22:23+i*22], 'little')) for i in range(count)]

    def logout(self):
        self.send(0x4B)
        self.wait(0x4D, 25)
