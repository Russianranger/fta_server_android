"""Reduce only Earthquake's private casting-hand effects; preserve its ground presentation."""
from pathlib import Path
import cobra as task

TABLE = "SpellVisualEffectName"
OWNED = (950011, 950012)


def candidate(label, kind, raw, target, missing=False):
    table = task.DBC(TABLE, raw)
    before = {i: dict(table.rows[i]) for i in OWNED}
    precast = dict(before[950011], FileName=r"Spells\Nature_PreCast_Low_Hand.mdx", Scale=0.6)
    cast = dict(before[950012], Scale=0.25)
    assert "lavaburst_precasthands" in before[950011]["FileName"].lower()
    assert "rockbiterweapon_casthandright" in before[950012]["FileName"].lower()
    for row in (precast, cast):
        table.put(row)
    output = table.encode()
    check = task.DBC(TABLE, output)
    assert all(check.records[i] == record for i, record in table.original_records.items() if i not in OWNED)
    assert bytes(check.strings).startswith(bytes(task.DBC(TABLE, raw).strings))
    for identity, allowed in ((950011, {"FileName", "Scale"}), (950012, {"Scale"})):
        assert {f for f in before[identity] if before[identity][f] != check.rows[identity][f]} == allowed
    path = task.ROOT / "DBCs" / (TABLE + "_" + task.sha(output) + ".dbc")
    task.publisher.install_bytes(path, output)
    return dict(label=label, kind=kind, table=TABLE, member="DBFilesClient\\" + TABLE + ".dbc", path=str(path),
        target=str(target), sha256=task.sha(output), before_sha256=None if missing else task.sha(raw),
        unrelated_records_exact=True, ground_effect_row_exact=check.records[983258] == table.original_records[983258])


def main():
    plan = task.load(task.ROOT / "Plan.json")
    assert not any(r["table"] == TABLE for r in plan["tables"]), "Keep the reviewed visual baseline"
    with task.lease("client-archive-write"), task.lease("server-dbc-write"):
        seed = None
        for label, root in task.CLIENTS.items():
            with task.Effective(root) as effective:
                visual = task.DBC("SpellVisual", effective.read(r"DBFilesClient\SpellVisual.dbc")[0])
                kits = task.DBC("SpellVisualKit", effective.read(r"DBFilesClient\SpellVisualKit.dbc")[0])
                users = [r["ID"] for r in visual.rows.values() if any(r[k] in (950014, 950015)
                         for k in ("PrecastKit", "CastKit", "ChannelKit"))]
                assert set(users) == {950006, 983257, 983258}, "Hand kit has non-Earthquake users"
                for identity, effect in ((950014, 950011), (950015, 950012)):
                    assert kits.rows[identity]["LeftHandEffect"] == kits.rows[identity]["RightHandEffect"] == effect
                member = r"DBFilesClient\SpellVisualEffectName.dbc"
                raw, source = effective.read(member)
                assert Path(source).name.lower() == "patch-i.mpq"
                seed = raw if seed is None else seed
                plan["tables"].append(candidate(label, "client", raw, root / "Data/Patch-I.mpq"))
                for member in (r"Spells\Nature_PreCast_Low_Hand.m2",
                               r"Spells\FTA_Earthquake_Third\shaman_earthquake_new.m2"):
                    raw = effective.read(member)[0]
                    if raw is None and label == "ashes_updates" and member == r"Spells\Nature_PreCast_Low_Hand.m2":
                        continue  # The update overlay reuses the original client's verified common-2.MPQ asset.
                    assert raw and raw[:4] in (b"MD20", b"MD21", b"12DM", b"02DM")
                    plan["protected"].append(dict(label=label, member=member, sha256=task.sha(raw)))
        for label, root in task.SERVERS.items():
            path = root / "Data/dbc" / (TABLE + ".dbc")
            raw = path.read_bytes() if path.exists() else seed
            plan["tables"].append(candidate(label, "server", raw, path, not path.exists()))
    plan["earthquake"] = dict(precast_model=r"Spells\Nature_PreCast_Low_Hand.mdx", precast_scale=0.6,
        cast_scale=0.25, ground_visual_kit_unchanged=True, ground_model_unchanged=True, gameplay_verified=False)
    task.save(task.ROOT / "Plan.json", plan)
    print("Earthquake hand effects prepared; ground kit/effect/model and all other spells remain unchanged", flush=True)


if __name__ == "__main__":
    main()
