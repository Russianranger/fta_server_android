"""Scoped Mage glyph data and deployment helpers; importing this module writes nothing."""
from pathlib import Path
import hashlib
import importlib.util
import json
import struct
import sys

REPO = Path(__file__).resolve().parents[2]
ROOT = Path(r'G:\Codex_Workspace\DeploymentArtifacts\Mage_Glyphs_Envenom_20261017')
TOOLS = Path(r'G:\WoW Stuff\Tools-master\SpellVisualAuthoring')
sys.path.insert(0, str(TOOLS))
from native_io import Archive, query

CLIENTS = {
    'chromiecraft': Path(r'G:\WoW Stuff\ChromieCraft_3.3.5a'),
    'client': Path(r'G:\From_The_Ashes_Client'),
    'client_updates': Path(r'G:\From_The_Ashes_Client_Updates'),
}
SERVERS = {
    'dinklepack': Path(r'F:\Desktop\Dinklepack'),
    'repack': Path(r'G:\From_The_Ashes_Repack'),
    'repack_updates': Path(r'G:\From_The_Ashes_Repack_Updates'),
}
EDITOR = Path(r'G:\WoW Stuff\WoW Spell Editor\WoW-Spell-Editor')
SOURCES = (
    Path('src/server/game/Spells/Auras/SpellAuras.cpp'),
    Path('src/server/game/Entities/Unit/Unit.cpp'),
)
OWNED = {56368: {81: (4, 9)}, 56369: {95: (108, 4)}}


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8', newline='\n')


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def module(name, relative):
    path = REPO / relative
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def spell_rows(raw):
    magic, count, fields, size, strings = struct.unpack_from('<4s4I', raw)
    assert magic == b'WDBC' and fields == 234 and size == 936
    assert len(raw) == 20 + count * size + strings
    rows = {}
    for index in range(count):
        offset = 20 + index * size
        row = struct.unpack_from('<234I', raw, offset)
        assert row[0] not in rows
        rows[row[0]] = (offset, row)
    return rows


def patch(raw):
    """Change two native fields, preserving every other byte, record and string offset."""
    rows, output, changes = spell_rows(raw), bytearray(raw), []
    for sid, fields in OWNED.items():
        offset, row = rows[sid]
        assert row[74] == 1 and row[208] == 3, ('Unexpected glyph definition', sid)
        for field, (before, after) in fields.items():
            assert row[field] in (before, after), ('Owned field drift', sid, field, row[field])
            if row[field] != after:
                struct.pack_into('<I', output, offset + field * 4, after)
                changes.append(dict(spell=sid, field=field, before=before, after=after))
    assert len(output) == len(raw)
    restored = bytearray(output)
    for sid, fields in OWNED.items():
        offset, row = rows[sid]
        for field in fields:
            struct.pack_into('<I', restored, offset + field * 4, row[field])
    assert restored == raw
    return bytes(output), dict(changes=changes, unowned_bytes_exact=True, records=len(rows))


def merge_editor(raw, canonical):
    """Synchronize just the two glyph definitions in an older authoring DBC."""
    rows, reference = spell_rows(raw), spell_rows(canonical)
    end = 20 + len(rows) * 936
    reference_end = 20 + len(reference) * 936
    strings, records = bytearray(raw[end:]), bytearray(raw[20:end])
    source_strings = canonical[reference_end:]
    string_fields = [start + locale for start in (136, 153, 170, 187) for locale in range(16)]
    changed = []
    for sid in OWNED:
        offset, original = rows[sid]
        row = list(reference[sid][1])
        for field in string_fields:
            value = source_strings[row[field]:source_strings.index(0, row[field]) + 1]
            found = strings.find(value)
            if found < 0:
                found = len(strings)
                strings.extend(value)
            row[field] = found
        struct.pack_into('<234I', records, offset - 20, *row)
        if tuple(row) != original:
            changed.append(sid)
    header = bytearray(raw[:20])
    struct.pack_into('<I', header, 16, len(strings))
    output = bytes(header + records + strings)
    check = spell_rows(output)
    assert len(check) == len(rows) and output[end:end + len(raw[end:])] == raw[end:]
    assert all(raw[offset:offset + 936] == output[offset:offset + 936]
               for sid, (offset, _) in rows.items() if sid not in OWNED)
    return output, dict(owned_glyph_rows=list(OWNED), changed_rows=changed,
                        unowned_records_exact=True, original_strings_exact=True, records=len(rows))
