"""Prepare Wraith Walk's aura fallback, Scourge Strike tuning and free Death and Decay."""
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "apps/dk-control"))
import control_data as shared_task

ROOT = Path(r"G:\WoW Stuff\Tools-master\DK_Wraith_Scourge_20261009")
DELIVERY = Path(r"G:\Codex_Workspace\DeploymentArtifacts\DK_Wraith_Scourge_20261009")
MIGRATION = REPO / "data/sql/updates/pending_db_world/rev_20261009220000_dk_wraith_scourge_zz_custom.sql"
DBC, Effective = shared_task.DBC, shared_task.Effective
CLIENTS, SERVERS = shared_task.CLIENTS, shared_task.SERVERS
save, load, sha = shared_task.save, shared_task.load, shared_task.sha
publisher, lease, shared = shared_task.publisher, shared_task.lease, shared_task.shared
WRAITH = 979600
RANKS = (55090, 55265, 55270, 55271)
COSTS = (1145, 1174, 1176, 1177)
DECAY_RANKS = (43265, 49936, 49937, 49938)
DECAY_COSTS = (101, 791, 792, 793)
OWNED = {"Spell": (WRAITH,) + RANKS, "SpellRuneCost": COSTS + DECAY_COSTS}
TABLES = {"Spell": "spell_dbc", "SpellRuneCost": "spellrunecost_dbc"}
DESCRIPTION = ("Sidestep into the Shadowlands, removing all root effects and increasing your movement speed "
               "by $s1% for $d. Casting a spell or starting a melee attack cancels the effect.")


def sql_list(values):
    lines, current = [], "    "
    for index, value in enumerate(values):
        token = value + ("," if index + 1 < len(values) else "")
        if "\n" in token or len(current) + len(token) > 116:
            if current.strip():
                lines.append(current.rstrip())
            if "\n" in token:
                lines.append("    " + token)
                current = "    "
                continue
            current = "    "
        current += token + " "
    if current.strip():
        lines.append(current.rstrip())
    return "\n".join(lines)


def sql_literal(value):
    if isinstance(value, str) and len(shared.literal(value)) > 100:
        chunks = [shared.literal(value[i:i + 80]) for i in range(0, len(value), 80)]
        return "CONCAT(\n" + ",\n".join("        " + chunk for chunk in chunks) + "\n    )"
    return shared.literal(value)


def write_sql(rows, fields):
    sql = "-- Wraith Walk aura; Scourge Strike ranks 1-4: 90%, 16% per disease, 20 RP; free Death and Decay.\n"
    sql += "-- Shared player/NPCBot rune data; power uses tenths. Death and Decay retains 15 RP generation.\n"
    sql += "START TRANSACTION;\n"
    for name, table in TABLES.items():
        columns = [r["Field"] for r in shared.query("SHOW COLUMNS FROM " + table)]
        assert len(columns) == len(fields[name])
        sql += f"DELETE FROM `{table}` WHERE `ID` IN ({','.join(map(str, OWNED[name]))});\n"
        sql += f"INSERT INTO `{table}` (\n" + sql_list(["`" + c + "`" for c in columns]) + "\n) VALUES\n"
        sql += ",\n".join("(\n" + sql_list([sql_literal(r[f[0]]) for f in fields[name]]) + "\n)"
                           for r in rows[name]) + ";\n"
    sql += "COMMIT;\n"
    assert all(len(line) <= 120 for line in sql.splitlines())
    publisher.install_bytes(MIGRATION, sql.encode())


def author(tables):
    result = {name: [dict(tables[name].rows[i]) for i in ids] for name, ids in OWNED.items()}
    wraith = result["Spell"][0]
    assert wraith["AttributesEx"] == 0x20000004 and wraith["AttributesExE"] == 1
    # Both channel types, the channel-name bit and action-allowed-channel bit are removed.
    # Existing aura cancellation, state particles and aura-driven WXL hover remain in force.
    wraith.update(AttributesEx=wraith["AttributesEx"] & ~0x20000044,
                  AttributesExE=wraith["AttributesExE"] & ~1, ChannelInterruptFlags=0)
    wraith["Description_Lang[0]"] = DESCRIPTION
    for row, cost in zip(result["Spell"][1:], COSTS):
        assert row["RuneCostID"] == cost
        assert [row[f"Effect[{i}]"] for i in range(3)] == [121, 31, 3]
        assert row["EffectBasePoints[1]"] == 69 and row["EffectBasePoints[2]"] == 11
        assert row["EffectDieSides[1]"] == row["EffectDieSides[2]"] == 1
        row["EffectBasePoints[1]"] = 89
        row["EffectBasePoints[2]"] = 15
    for row in result["SpellRuneCost"]:
        assert row["RunicPower"] == 150
        if row["ID"] in COSTS:
            assert (row["Blood"], row["Unholy"], row["Frost"]) == (0, 1, 1)
            row["RunicPower"] = 200  # Stored in tenths, for both players and NPCBots.
        else:
            assert (row["Blood"], row["Unholy"], row["Frost"]) == (1, 1, 1)
            row.update(Blood=0, Unholy=0, Frost=0)
    for spells, costs in ((RANKS, COSTS), (DECAY_RANKS, DECAY_COSTS)):
        users = {r["ID"] for r in tables["Spell"].rows.values() if r["RuneCostID"] in costs}
        assert users == set(spells), users
    for identity, cost in zip(DECAY_RANKS, DECAY_COSTS):
        row = tables["Spell"].rows[identity]
        assert row["RuneCostID"] == cost and row["CategoryRecoveryTime"] == 30000
        assert not any(row[f] for f in ("ManaCost", "ManaCostPerLevel", "ManaCostPct",
                                      "ManaPerSecond", "ManaPerSecondPerLevel"))
    return result


def merge(label, name, raw, source, target, kind, missing=False):
    table = DBC(name, raw)
    before = load(ROOT / "Baseline.json")[name]
    rows = load(ROOT / "Owned_Rows.json")[name]
    for row in rows:
        assert table.rows[row["ID"]] in (before[str(row["ID"])], row), (label, name, row["ID"], "drift")
        if table.rows[row["ID"]] != row:
            table.put(row)
    encoded = table.encode()
    check = DBC(name, encoded)
    assert check.records.keys() == table.original_records.keys()
    assert all(check.records[i] == record for i, record in table.original_records.items() if i not in OWNED[name])
    assert bytes(check.strings).startswith(bytes(DBC(name, raw).strings))
    assert all(check.rows[r["ID"]] == r for r in rows)
    path = ROOT / "DBCs" / (name + "_" + sha(encoded) + ".dbc")
    publisher.install_bytes(path, encoded)
    return dict(label=label, table=name, kind=kind, source=str(source), target=str(target),
                member="DBFilesClient\\" + name + ".dbc", before_sha256=None if missing else sha(raw),
                sha256=sha(encoded), path=str(path), owned_ids=list(OWNED[name]),
                unrelated_records_exact=True, missing_overlay_seed=missing)


def main():
    assert not (ROOT / "Plan.json").exists(), "Keep existing evidence; do not rebase onto the deployed result"
    assert not shared.query("SELECT ID FROM spell_dbc WHERE ID IN (55090,55265,55270,55271)")
    all_costs = ",".join(map(str, COSTS + DECAY_COSTS))
    assert not shared.query(f"SELECT ID FROM spellrunecost_dbc WHERE ID IN ({all_costs})")
    assert not shared.query(f"SELECT ID FROM spell_dbc WHERE RuneCostID IN ({all_costs})")
    assert not shared.query("SELECT ID FROM spell_dbc WHERE ID IN (43265,49936,49937,49938)")
    ranks = shared.query("SELECT spell_id FROM spell_ranks WHERE first_spell_id=55090 ORDER BY `rank`")
    assert tuple(int(r["spell_id"]) for r in ranks) == RANKS
    ranks = shared.query("SELECT spell_id FROM spell_ranks WHERE first_spell_id=43265 ORDER BY `rank`")
    assert tuple(int(r["spell_id"]) for r in ranks) == DECAY_RANKS
    changes, protected = [], []
    fields = {}
    with lease("client-archive-write"), lease("server-dbc-write"):
        for label, client in CLIENTS.items():
            with Effective(client) as effective:
                tables = {n: DBC(n, effective.read("DBFilesClient\\" + n + ".dbc")[0]) for n in TABLES}
                if label == "chromiecraft":
                    rows = author(tables)
                    save(ROOT / "Baseline.json", {n: {i: tables[n].rows[i] for i in ids} for n, ids in OWNED.items()})
                    save(ROOT / "Owned_Rows.json", rows)
                    fields = {n: t.fields for n, t in tables.items()}
                for name in TABLES:
                    raw, source = effective.read("DBFilesClient\\" + name + ".dbc")
                    assert Path(source).name.lower() == "patch-i.mpq"
                    changes.append(merge(label, name, raw, source, client / "Data/Patch-I.mpq", "client"))
                for name in ("CreatureDisplayInfo", "ItemDisplayInfo", "SpellIcon", "SpellVisual", "SpellVisualKit",
                             "SpellChainEffects", "SoundEntries", "SkillLineAbility", "SpellDuration"):
                    member = "DBFilesClient\\" + name + ".dbc"
                    raw, _ = effective.read(member)
                    protected.append(dict(label=label, member=member, sha256=sha(raw)))
                raw, _ = effective.read(r"Sound\Spells\Custom\Spell_DK_WrathWalk_Cast01.ogg")
                protected.append(dict(label=label, member=r"Sound\Spells\Custom\Spell_DK_WrathWalk_Cast01.ogg",
                                      sha256=sha(raw)))
        for label, server in SERVERS.items():
            for name in TABLES:
                path = server / "Data/dbc" / (name + ".dbc")
                source = path if path.exists() else SERVERS["dinklepack"] / "Data/dbc" / path.name
                assert path.exists() or (label == "repack_updates" and name == "SpellRuneCost")
                changes.append(merge(label, name, source.read_bytes(), source, path, "server", not path.exists()))
    write_sql(rows, fields)
    save(ROOT / "Plan.json", dict(tables=changes, protected=protected, sql=str(MIGRATION),
                                  sql_sha256=sha(MIGRATION.read_bytes()), gameplay_verified=False))
    print("Prepared 12 DBC merges and a 13-row world migration; no runtime rebuild required", flush=True)


if __name__ == "__main__":
    main()
