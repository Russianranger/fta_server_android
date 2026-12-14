"""Local, credential-safe data readers; task payloads and evidence stay outside deployment roots."""
import hashlib
import json
from pathlib import Path
import sys

NATIVE_TOOLS = Path(r"G:\WoW Stuff\Tools-master\SpellVisualAuthoring")
sys.path.insert(0, str(NATIVE_TOOLS))
from native_io import Archive, DBC, LIB, query

CLIENTS = {
    'chromie': Path(r"G:\WoW Stuff\ChromieCraft_3.3.5a"),
    'client': Path(r"G:\From_The_Ashes_Client"),
    'client_updates': Path(r"G:\From_The_Ashes_Client_Updates"),
}
SERVERS = {
    'dinklepack': Path(r"F:\Desktop\Dinklepack"),
    'repack': Path(r"G:\From_The_Ashes_Repack"),
    'repack_updates': Path(r"G:\From_The_Ashes_Repack_Updates"),
}
REPO = Path(__file__).resolve().parents[2]
PREFIX = 'World/Custom/WorldDiscoveries/Level1_20/'
MIGRATION = '2026_10_11_03_world_discoveries_level_1_20_zz_custom.sql'


def digest(path):
    sha = hashlib.sha256()
    with Path(path).open('rb') as source:
        while block := source.read(32 * 1024 * 1024):
            sha.update(block)
    return sha.hexdigest()


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def blank(dbc):
    return {key: '' if kind == 'string' else 0 for key, kind, _ in dbc.fields}


def insert(table, rows):
    if not rows:
        return ''
    fields = list(rows[0])
    assert all(list(row) == fields for row in rows)

    def literal(value):
        if value is None:
            return 'NULL'
        if isinstance(value, str):
            return "'" + value.replace('\\', '\\\\').replace("'", "''") + "'"
        return str(value)

    def wrapped(values, prefix, suffix):
        lines, current = [], prefix
        for i, value in enumerate(values):
            token = value + (', ' if i < len(values) - 1 else suffix)
            if len(current) + len(token) > 118 and current != prefix:
                lines.append(current.rstrip())
                current = '    '
            current += token
        lines.append(current.rstrip())
        return '\n'.join(lines)

    header = wrapped(['`' + f + '`' for f in fields], 'INSERT INTO `' + table + '` (', ') VALUES') + '\n'
    values = ',\n'.join(wrapped([literal(row[f]) for f in fields], '(', ')') for row in rows)
    return header + values + ';\n'


def semantic_merge(name, raw, additions):
    dbc = DBC(name, raw)
    for row in additions:
        if row['ID'] in dbc.rows:
            if dbc.rows[row['ID']] != row:
                raise ValueError(f'Conflicting {name} ID {row["ID"]}')
        else:
            dbc.put(row)
    dbc.verify_preserved()
    return dbc.encode(), dict(added=sum(v['ID'] not in dbc.original_records for v in additions),
                              preserved=len(dbc.original_records))
