"""Allow every melee weapon subclass in Windfury's enchant and triggered attacks."""
from pathlib import Path
import struct
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "apps/hunter-cobra-range"))
import cobra as common

ROOT = Path(r"G:\WoW Stuff\Tools-master\Shaman_Windfury_Weapons_20261009")
DELIVERY = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Shaman_Windfury_Weapons_20261009")
SHARE = ROOT / "Share/Windfury_All_Melee_Fix"
RANKS = (8232, 8235, 10486, 16362, 25505, 58801, 58803, 58804)
OWNED = RANKS + (25504, 33750)
MELEE_INVENTORY = sum(1 << i for i in (13, 17, 21, 22))
BEFORE_MASKS = dict.fromkeys(RANKS, 173555) | {25504: 1090611, 33750: 43153}
MEMBER = r"DBFilesClient\Spell.dbc"
PROTECTED = ("SpellRange", "SpellRuneCost", "SpellVisual", "SpellVisualKit", "SpellVisualKitModelAttach",
             "CreatureDisplayInfo", "ItemDisplayInfo", "SpellIcon", "SpellItemEnchantment")
CLIENTS, SERVERS = common.CLIENTS, common.SERVERS
DBC, Effective, publisher, lease = common.DBC, common.Effective, common.publisher, common.lease
save, load, digest, sha, copy = common.save, common.load, common.digest, common.sha, common.copy


def database():
    """Read-only snapshot: no SQL overrides are required for this native DBC correction."""
    with common.connect() as connection, connection.cursor() as cursor:
        result = {}
        queries = {
            "spells": "SELECT * FROM spell_dbc WHERE ID IN (" + ",".join(map(str, OWNED + (33757,))) + ") ORDER BY ID",
            "proc": "SELECT * FROM spell_proc WHERE SpellId IN (8232,-8232,33757,25504,33750) ORDER BY SpellId",
            "scripts": "SELECT * FROM spell_script_names WHERE spell_id=33757 ORDER BY ScriptName",
            "ranks": "SELECT * FROM spell_ranks WHERE first_spell_id=8232 ORDER BY `rank`",
            "enchant_proc": "SELECT * FROM spell_enchant_proc_data ORDER BY entry",
            "skills": "SELECT * FROM playercreateinfo_skills WHERE classMask & 64 ORDER BY raceMask,skill",
            "grants": "SELECT * FROM playercreateinfo_spell_custom WHERE classmask & 64 ORDER BY racemask,Spell",
        }
        for key, query in queries.items():
            cursor.execute(query)
            result[key] = list(cursor.fetchall())
    assert not result["spells"], "Unexpected live Windfury SQL override; re-audit before editing DBCs"
    assert tuple(r["spell_id"] for r in result["ranks"]) == RANKS
    return result


def patch(raw, cache):
    before_hash = sha(raw)
    if before_hash in cache:
        return cache[before_hash]
    table = DBC("Spell", raw)
    offsets = {f[0]: 4 * i for i, f in enumerate(table.fields)}
    before = {i: table.rows[i] for i in OWNED}
    after = {}
    for identity, row in before.items():
        assert row["EquippedItemClass"] == 2 and row["EquippedItemSubclass"] == BEFORE_MASKS[identity]
        after[identity] = dict(row, EquippedItemSubclass=0)
        if identity in RANKS:
            assert row["EquippedItemInvTypes"] == 0 and row["Effect[0]"] == 54
            after[identity]["EquippedItemInvTypes"] = MELEE_INVENTORY
        else:
            expected = 2236416 if identity == 25504 else 4202496
            assert row["EquippedItemInvTypes"] == expected and row["Effect[0]"] == 58
    output, ranges = bytearray(raw), []
    for offset in range(20, 20 + len(table.records) * table.size, table.size):
        identity = struct.unpack_from("<I", raw, offset)[0]
        if identity not in after:
            continue
        for field in ("EquippedItemSubclass", "EquippedItemInvTypes"):
            if before[identity][field] == after[identity][field]:
                continue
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
    assert not (ROOT / "Plan.json").exists(), "Preserve the reviewed baseline"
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
            for name in ("Wow.exe", "WarcraftXL.dll"):
                path = root / name
                protected.append(dict(path=str(path), sha256=digest(path)))
            print(label + ": prepared all ten Windfury rows", flush=True)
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
            print(label + ": prepared unchanged-executable deployment", flush=True)
    assert all(r["after_rows"] == tables[0]["after_rows"] for r in tables)
    save(ROOT / "Database_Before.json", snapshot)
    save(ROOT / "Plan.json", dict(tables=tables, protected=protected, database_unchanged=True,
        cpp_unchanged=True, gameplay_verified=False))
    print("Prepared six DBC deployments; database and runtime binaries remain unchanged", flush=True)


if __name__ == "__main__":
    prepare()
