"""Native, narrowly merged finale tuning and Dragon Soul bounds; no spell_dbc duplicates."""
from pathlib import Path
import re
from dragon_soul_assets import ROOT, PREFIX, common

REPO = common.REPO
SQL = Path("data/sql/updates/pending_db_world/rev_20261011050000_well_fel_soak_zz_custom.sql")


def statements():
    text = re.sub(r"(?m)^\s*--.*$", "", (REPO / SQL).read_text())
    return [s.strip() for s in text.split(";") if s.strip() and
            s.strip().upper() not in ("START TRANSACTION", "COMMIT")]


def snapshot(cursor):
    result = {}
    for table, where in (("spell_dbc", "ID IN (939147,939148,939149,977016)"),
                         ("spell_linked_spell", "spell_trigger IN (939147,939148,939149)"),
                         ("spell_script_names", "spell_id IN (939147,939148,939149)"),
                         ("creature_template_model", "CreatureDisplayID=939006")):
        cursor.execute(f"SELECT * FROM {table} WHERE {where}")
        result[table] = sorted(cursor.fetchall(), key=repr)
    return result


def expected(before):
    rows = {key: list(value) for key, value in before.items()}
    rows["spell_linked_spell"] = [r for r in rows["spell_linked_spell"] if
        (r["spell_trigger"], r["spell_effect"], r["type"]) != (939148, 977016, 0)]
    binding = dict(spell_id=939148, ScriptName="spell_fta_mannoroth_fel_burn")
    rows["spell_script_names"] = sorted([r for r in rows["spell_script_names"] if r != binding] + [binding], key=repr)
    return rows


def author(name, raw):
    table = common.DBC(name, raw)
    original = dict(table.records)
    if name == "Spell":
        owned = (939147, 939148, 939149)
        row = dict(table.rows[939147])
        assert row["EffectAura[0]"] == 118 and row["EffectBasePoints[0]"] == -4
        assert row["CumulativeAura"] in (22, 33)
        row["CumulativeAura"] = 33
        row["Description_Lang[0]"] = "Reduces healing received by 3%. Stacks up to 33 times."
        row["AuraDescription_Lang[0]"] = "Healing received reduced by 3% per stack."
        table.put(row)
        row = dict(table.rows[939149])
        assert row["EffectAura[0]"] == 87 and row["EffectMiscValue[0]"] == 127
        assert row["EffectBasePoints[0]"] in (99, 199) and row["DurationIndex"] in (3, 4)
        row.update(DurationIndex=4)
        row["EffectBasePoints[0]"] = 199
        row["Description_Lang[0]"] = "Increases damage taken by $s1% for $d."
        row["AuraDescription_Lang[0]"] = "Damage taken increased by $s1%."
        table.put(row)
        row = dict(table.rows[939148])
        assert row["Effect[0]"] == 2 and row["EffectRadiusIndex[0]"] == 12 and row["SchoolMask"] == 4
        assert row["EffectBasePoints[0]"] in (4499, 5999)
        assert row["Effect[1]"] in (0, 6)
        row.update(Targets=64, DurationIndex=1)
        row.update({"EffectBasePoints[0]": 5999, "EffectDieSides[0]": 1, "ImplicitTargetA[0]": 16,
                    "Effect[1]": 6, "EffectAura[1]": 3, "EffectBasePoints[1]": 249,
                    "EffectDieSides[1]": 1, "EffectAuraPeriod[1]": 1000,
                    "ImplicitTargetA[1]": 16, "EffectRadiusIndex[1]": 12,
                    "Description_Lang[0]": "Inflicts $s1 Fire damage and an additional $s2 Fire damage "
                                           "every $t2 sec for $d.",
                    "AuraDescription_Lang[0]": "Suffering $s2 Fire damage every $t2 sec."})
        assert not any(row[f"ImplicitTargetB[{i}]"] for i in range(3))
        table.put(row)
    elif name == "CreatureModelData":
        owned = (939006,)
        model = common.load(ROOT / "Soul/Model.json")
        row = dict(table.rows[939006])
        assert row["ModelName"] == PREFIX + "DragonSoul.m2" and row["ModelScale"] == 1.0
        for i, axis in enumerate("XYZ"):
            row["GeoBoxMin" + axis] = model["geometry"]["model_bounds_min"][i]
            row["GeoBoxMax" + axis] = model["geometry"]["model_bounds_max"][i]
        table.put(row)
    else:
        raise ValueError(name)
    output = table.encode()
    check = common.DBC(name, output)
    assert all(check.records[i] == r for i, r in original.items() if i not in owned)
    assert check.strings.startswith(common.DBC(name, raw).strings)
    return output, [check.rows[i] for i in owned]


def prepare():
    tables, assets, protected = [], [], []
    soul = common.load(ROOT / "Soul/Proof.json")
    with common.lease("client-archive-write"), common.lease("server-dbc-write"):
        for kind, roots in (("client", common.CLIENTS), ("server", common.SERVERS)):
            for label, root in roots.items():
                effective = common.Effective(root) if kind == "client" else None
                try:
                    if effective:
                        effective.__enter__()

                    def read(name):
                        member = "DBFilesClient\\" + name + ".dbc"
                        if effective:
                            return effective.read(member)[0]
                        return (root / "Data/dbc" / (name + ".dbc")).read_bytes()

                    for name in ("Spell", "CreatureModelData"):
                        raw = read(name)
                        output, rows = author(name, raw)
                        candidate = ROOT / "DBCs" / (name + "_" + common.sha(output) + ".dbc")
                        preimage = ROOT / "Before/DBCs" / label / (name + ".dbc")
                        if not preimage.exists():
                            common.publisher.install_bytes(preimage, raw)
                        common.publisher.install_bytes(candidate, output)
                        tables.append(dict(kind=kind, label=label, name=name, member="DBFilesClient\\" + name + ".dbc",
                            path=str(candidate), target=str(root / "Data/Patch-I.mpq" if effective else
                                                          root / "Data/dbc" / (name + ".dbc")),
                            before_sha256=common.sha(raw), sha256=common.sha(output), rows=rows,
                            unrelated_records_exact=True))
                    for name in ("CreatureDisplayInfo", "SpellDuration", "SpellRadius", "SpellRange", "SpellVisual",
                                 "SpellVisualKit", "SpellVisualEffectName", "CreatureDisplayInfoExtra",
                                 "ItemDisplayInfo"):
                        raw = read(name)
                        protected.append(dict(kind=kind, label=label, member="DBFilesClient\\" + name + ".dbc",
                                              path=str(root / "Data/dbc" / (name + ".dbc")), sha256=common.sha(raw)))
                        if name == "CreatureDisplayInfo":
                            row = common.DBC(name, raw).rows[939006]
                            # The authentic disc is 0.35 native units across; keep its readable 1.75-yard display.
                            assert row["ModelID"] == 939006 and row["CreatureModelScale"] == 5.0
                        elif name == "SpellDuration":
                            rows = common.DBC(name, raw).rows
                            assert rows[1]["Duration"] == 10000 and rows[4]["Duration"] == 120000
                    if effective:
                        for member, path in soul["assets"].items():
                            raw, origin = effective.read(member)
                            if raw is not None:
                                preimage = ROOT / "Before/Assets" / label / member
                                if not preimage.exists():
                                    common.publisher.install_bytes(preimage, raw)
                            assets.append(dict(label=label, member=member, path=path,
                                target=str(root / "Data/patch-ZB.mpq"), sha256=common.digest(path),
                                before_sha256=common.sha(raw) if raw is not None else None))
                finally:
                    if effective:
                        effective.__exit__(None, None, None)
    with common.connect() as conn, conn.cursor() as cur:
        before = snapshot(cur)
        assert {r["ID"] for r in before["spell_dbc"]} == {977016}
        assert {r["CreatureID"] for r in before["creature_template_model"]} == {939027}
        saved = ROOT / "Database_Deployment_Before.json"
        if not saved.exists():
            common.save(saved, before)
        else:
            assert before in (common.load(saved), expected(common.load(saved)))
        for _ in range(2):
            for sql in statements():
                cur.execute(sql)
            assert snapshot(cur) == expected(before)
        conn.rollback()
        assert snapshot(cur) == before
    common.save(ROOT / "Data_Plan.json", dict(tables=tables, assets=assets, protected=protected,
        sql_sha256=common.digest(REPO / SQL), database_dry_run_idempotent=True))
    print("Prepared 12 native DBC merges and 39 private asset members; SQL dry run and rollback passed", flush=True)


if __name__ == "__main__":
    prepare()
