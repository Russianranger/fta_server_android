"""Stage scoped native DBC changes against each deployed table; never mirror spells into SQL."""
from pathlib import Path
from finale_assets import ROOT, CIRCLES, common

SQL = Path("data/sql/updates/pending_db_world/rev_20261011030000_well_finale_presentation_zz_custom.sql")


def author(name, raw):
    before = common.DBC(name, raw)
    table = common.DBC(name, raw)
    if name == "Spell":
        # Reuse the installed magus fireball's cast/impact kit and spell mechanics.
        row = dict(table.rows[939117], ID=939154, RangeIndex=6)
        row.update({"EffectBasePoints[0]": 1499, "EffectDieSides[0]": 1,
                    "Name_Lang[0]": "Fel Flame", "Description_Lang[0]": "Inflicts $s1 Fire damage."})
        assert row["Effect[0]"] == 2 and row["SchoolMask"] == 4
        assert 939154 not in table.rows or table.rows[939154] == row, "Spell ID was already allocated"
        table.put(row)
        owned = {939154}
        # Pierced Armor is already +100%, 60 seconds and a visible negative aura in all maintained DBCs.
        # The script now applies the aura directly at the validated blade impact.
        armor = table.rows[939149]
        assert armor["Attributes"] & 0x04000000 and not armor["Attributes"] & 0x40
        assert armor["EffectAura[0]"] == 87 and armor["EffectBasePoints[0]"] == 99
        assert armor["EffectMiscValue[0]"] == 127 and armor["DurationIndex"] == 3
    elif name == "CreatureModelData":
        owned = set(CIRCLES)
        for identity in owned:
            row = dict(table.rows[identity], GeoBoxMinZ=0.0, GeoBoxMaxZ=1.3)
            assert "Circle" in row["ModelName"] and row["ModelScale"] == 1.0
            table.put(row)
    else:
        raise ValueError(name)
    output = table.encode()
    after = common.DBC(name, output)
    assert all(after.records[i] == record for i, record in before.records.items() if i not in owned)
    assert after.strings.startswith(before.strings)
    return output, [after.rows[i] for i in sorted(owned)]


def prepare():
    tables, protected = [], []
    for kind, roots in (("client", common.CLIENTS), ("server", common.SERVERS)):
        for label, root in roots.items():
            effective = common.Effective(root) if kind == "client" else None
            try:
                if effective:
                    effective.__enter__()
                for name in ("Spell", "CreatureModelData"):
                    member = "DBFilesClient\\" + name + ".dbc"
                    target = root / "Data/Patch-I.mpq" if effective else root / "Data/dbc" / (name + ".dbc")
                    raw = effective.read(member)[0] if effective else target.read_bytes()
                    result, rows = author(name, raw)
                    path = ROOT / "DBCs" / (name + "_" + common.sha(result) + ".dbc")
                    common.publisher.install_bytes(path, result)
                    tables.append(dict(kind=kind, label=label, name=name, member=member, path=str(path),
                                       target=str(target), before_sha256=common.sha(raw), sha256=common.sha(result),
                                       rows=rows, unrelated_records_exact=True))
                for name in ("CreatureDisplayInfo", "GameObjectDisplayInfo", "SpellDuration", "SpellVisual",
                             "SpellVisualKit", "SpellVisualEffectName"):
                    member = "DBFilesClient\\" + name + ".dbc"
                    path = root / "Data/dbc" / (name + ".dbc")
                    raw = effective.read(member)[0] if effective else path.read_bytes()
                    protected.append(dict(kind=kind, label=label, member=member, path=str(path),
                                          sha256=common.sha(raw)))
            finally:
                if effective:
                    effective.__exit__(None, None, None)
    with common.connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT * FROM spell_dbc WHERE ID BETWEEN 939147 AND 939154")
        assert not cur.fetchall(), "Unexpected native spell overrides; audit ownership before deployment"
    common.save(ROOT / "Data_Plan.json", dict(tables=tables,
        assets=common.load(ROOT / "Circle_Assets.json"), protected=protected))
    print("Native DBC plan prepared for six locations; no spell_dbc inserts")


if __name__ == "__main__":
    prepare()
