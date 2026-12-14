"""Merge only owned item records into each deployment's current native DBCs."""

from pathlib import Path
from woe_loot import ROOT, REPO, common


def dbcs():
    owned = common.load(ROOT / "Owned_DBC_Rows.json")
    owned.update(common.load(ROOT / "DarkPortal/DBC.json"))
    oldrows = common.load(ROOT / "DarkPortal/DBC_Before.json")
    plan = []
    protected = []
    olditems = {r["entry"]: r for r in common.load(ROOT / "Audit/Database.json")["existing_items"]}
    olditems.update({r["entry"]: r for r in common.load(ROOT / "DarkPortal/Extra_Before.json")})

    def patch(label, kind, name, raw, target, source):
        table = common.DBC(name, raw)
        before = dict(table.records)
        strings = bytes(table.strings)
        for r in owned[name]:
            current = table.rows.get(r["ID"])
            if current and current != r:
                if name == "Item" and r["ID"] in olditems:
                    assert current["DisplayInfoID"] == olditems[r["ID"]]["displayid"]
                else:
                    assert current == oldrows.get(name, {}).get(str(r["ID"])), (
                        label, name, r["ID"], "DBC allocation collision")
            if current != r:
                table.put(r)
        ids = {r["ID"] for r in owned[name]}
        assert all(table.records[i] == b for i, b in before.items() if i not in ids)
        assert bytes(table.strings).startswith(strings)
        output = table.encode()
        check = common.DBC(name, output)
        assert all(check.rows[r["ID"]] == r for r in owned[name])
        path = ROOT / "DBCs" / (name + "_" + common.sha(output) + ".dbc")
        common.publisher.install_bytes(path, output)
        common.publisher.install_bytes(ROOT / "Before/DBCs" / (name + "_" + common.sha(raw) + ".dbc"), raw)
        plan.append(
            dict(
                label=label,
                kind=kind,
                member="DBFilesClient\\" + name + ".dbc",
                table=name,
                path=str(path),
                target=str(target),
                source=str(source),
                before_sha256=common.sha(raw),
                sha256=common.sha(output),
                unrelated_records_and_strings_preserved=True,
            )
        )

    with common.lease("server-dbc-write"), common.lease("client-archive-write"):
        for label, root in common.SERVERS.items():
            for name in owned:
                target = root / "Data/dbc" / (name + ".dbc")
                patch(label, "server", name, target.read_bytes(), target, target)
        for label, root in common.CLIENTS.items():
            with common.Effective(root) as reader:
                for name in owned:
                    raw, source = reader.read("DBFilesClient\\" + name + ".dbc")
                    patch(label, "client", name, raw, root / "Data/Patch-I.mpq", source)
                for name in ("CreatureDisplayInfo", "CreatureModelData", "SpellVisual"):
                    member = "DBFilesClient\\" + name + ".dbc"
                    raw, source = reader.read(member)
                    protected.append(dict(label=label, member=member, sha256=common.sha(raw)))
    common.save(ROOT / "DBC_Plan.json", plan)
    common.save(ROOT / "Protected.json", protected)
    print("Staged", len(plan), "DBC files against current target baselines; unrelated rows preserved")


if __name__ == "__main__":
    dbcs()
