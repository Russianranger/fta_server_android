"""Extend native Shaman weapon imbues to every melee inventory type, preserving all other data."""
from pathlib import Path
import re
import struct
from imbue_audit import common, REPO, ROOT, DELIVERY

SHARE = ROOT / "Share/Shaman_Imbues_All_Melee"
RANKS = {
    "Flametongue": (8024, 8027, 8030, 16339, 16341, 16342, 25489, 58785, 58789, 58790),
    "Frostbrand": (8033, 8038, 10456, 16355, 16356, 25500, 58794, 58795, 58796),
    "Earthliving": (51730, 51988, 51991, 51992, 51993, 51994),
}
ROCKBITER_PARENTS = (8017, 8018, 8019, 10399)
# The native EffectEnchantItemTmp damage switch selects exactly these helper spells.
ROCKBITER_HELPERS = (36744, 36753, 36751, 36754, 36755, 36761, 36758, 36760)
OWNED = tuple(i for ranks in RANKS.values() for i in ranks) + ROCKBITER_HELPERS
MELEE_INVENTORY = sum(1 << i for i in (13, 17, 21, 22))
MEMBER = r"DBFilesClient\Spell.dbc"
PROTECTED = ("SpellRange", "SpellRuneCost", "SpellVisual", "SpellVisualKit", "SpellVisualKitModelAttach",
             "CreatureDisplayInfo", "ItemDisplayInfo", "SpellIcon", "SpellItemEnchantment", "SoundEntries")
CLIENTS, SERVERS = common.CLIENTS, common.SERVERS
DBC, Effective, publisher, lease = common.DBC, common.Effective, common.publisher, common.lease
save, load, digest, sha, copy = common.save, common.load, common.digest, common.sha, common.copy


def database():
    graph = sorted(map(int, load(ROOT / "Audit_Spells.json")))
    selection = ",".join(map(str, graph))
    queries = {
        "overrides": "SELECT * FROM spell_dbc WHERE ID IN (" + selection + ") ORDER BY ID",
        "proc": "SELECT * FROM spell_proc WHERE ABS(SpellId) IN (" + selection + ") ORDER BY SpellId",
        "scripts": "SELECT * FROM spell_script_names WHERE ABS(spell_id) IN (" + selection + ") "
                   "ORDER BY spell_id,ScriptName",
        "ranks": "SELECT * FROM spell_ranks WHERE first_spell_id IN (8017,8024,8033,51730,10400,51940,8034,8232) "
                 "ORDER BY first_spell_id,`rank`",
        "enchant_proc": "SELECT * FROM spell_enchant_proc_data ORDER BY entry",
    }
    with common.connect() as connection, connection.cursor() as cursor:
        result = {}
        for key, query in queries.items():
            cursor.execute(query)
            result[key] = list(cursor.fetchall())
    assert not result["overrides"], "Existing SQL override needs a separate audit; do not silently replace it"
    for ranks in list(RANKS.values()) + [ROCKBITER_PARENTS]:
        assert tuple(r["spell_id"] for r in result["ranks"] if r["first_spell_id"] == ranks[0]) == ranks
    effects = (REPO / "src/server/game/Spells/SpellEffects.cpp").read_text()
    rockbiter = effects.split("// Rockbiter Weapon apply to both weapon", 1)[1].split("return;\n    }", 1)[0]
    selected = tuple(map(int, re.findall(r"spell_id = ([1-9]\d*);", rockbiter)))
    assert selected == ROCKBITER_HELPERS, "Native Rockbiter dispatch changed"
    return result


def patch(raw, cache):
    before_hash = sha(raw)
    if before_hash in cache:
        return cache[before_hash]
    table = DBC("Spell", raw)
    offsets = {field[0]: 4 * i for i, field in enumerate(table.fields)}
    before = {i: table.rows[i] for i in OWNED}
    for identity, row in before.items():
        assert row["EquippedItemClass"] == 2 and row["EquippedItemSubclass"] == 173555, identity
        assert row["EquippedItemInvTypes"] == 0 and row["Effect[0]"] == 54, identity
    after = {i: dict(row, EquippedItemSubclass=0, EquippedItemInvTypes=MELEE_INVENTORY)
             for i, row in before.items()}
    output, ranges = bytearray(raw), []
    for offset in range(20, 20 + len(table.records) * table.size, table.size):
        identity = struct.unpack_from("<I", raw, offset)[0]
        if identity not in after:
            continue
        for field in ("EquippedItemSubclass", "EquippedItemInvTypes"):
            start = offset + offsets[field]
            ranges.append((start, start + 4))
            struct.pack_into("<I", output, start, after[identity][field])
    previous = 0
    for start, end in sorted(ranges):
        assert raw[previous:start] == output[previous:start]
        previous = end
    assert raw[previous:] == output[previous:] and len(output) == len(raw)
    output = bytes(output)
    path = ROOT / "DBCs" / ("Spell_" + sha(output) + ".dbc")
    publisher.install_bytes(path, output)
    result = dict(path=str(path), sha256=sha(output), before_sha256=before_hash,
                  before_rows=before, after_rows=after, fields=table.fields, changed_fields=len(ranges),
                  unrelated_bytes_exact=True, size=len(output))
    cache[before_hash] = result
    return result


def prepare():
    assert not (ROOT / "Plan.json").exists(), "Preserve the audited baseline"
    snapshot = database()
    tables, protected, cache = [], [], {}
    with lease("client-archive-write"), lease("server-dbc-write"):
        for label, root in CLIENTS.items():
            with Effective(root) as effective:
                raw, source = effective.read(MEMBER)
                assert Path(source).name.lower() == "patch-i.mpq"
                result = patch(raw, cache)
                tables.append(dict(result, label=label, kind="client", table="Spell", member=MEMBER,
                                   target=str(root / "Data/Patch-I.mpq")))
                for name in PROTECTED:
                    member = "DBFilesClient\\" + name + ".dbc"
                    protected.append(dict(label=label, member=member, sha256=sha(effective.read(member)[0])))
            for name in ("Wow.exe", "WarcraftXL.dll", "Utils/WarcraftXLHost.exe"):
                path = root / name
                if path.exists():
                    protected.append(dict(path=str(path), sha256=digest(path)))
        for label, root in SERVERS.items():
            path = root / "Data/dbc/Spell.dbc"
            result = patch(path.read_bytes(), cache)
            tables.append(dict(result, label=label, kind="server", table="Spell", member=MEMBER, target=str(path)))
            for name in PROTECTED:
                path = root / "Data/dbc" / (name + ".dbc")
                if path.exists():
                    protected.append(dict(path=str(path), sha256=digest(path)))
            for name in ("worldserver.exe", "worldserver.pdb"):
                path = root / name
                if path.exists():
                    protected.append(dict(path=str(path), sha256=digest(path)))
    assert all(row["after_rows"] == tables[0]["after_rows"] for row in tables)
    save(ROOT / "Database_Before.json", snapshot)
    save(ROOT / "Plan.json", dict(tables=tables, protected=protected, database_unchanged=True,
        cpp_unchanged=True, gameplay_verified=False))
    print("Prepared 33 native spell corrections across six client/server DBCs; no SQL or runtime changes")


if __name__ == "__main__":
    prepare()
