"""Reviewed ghost/pose revision; preserves the initial release and current unrelated rows."""
from pathlib import Path
import copy
import sys
import prepare as task

INITIAL_ROOT = task.ROOT
INITIAL_DELIVERY = task.DELIVERY
task.ROOT = INITIAL_ROOT / "Ghost_Pose_Revision"
task.DELIVERY = INITIAL_DELIVERY / "Ghost_Pose_Revision"


def merge(label, name, raw, rows, source, target, kind):
    assert name == "SpellVisualKit"
    table = task.DBC(name, raw)
    baseline = {r["ID"]:r for r in task.load(INITIAL_ROOT / "Owned_Rows.json")[name]}
    wanted = {r["ID"]:r for r in rows}
    assert set(wanted) == {task.SPELL, task.SPELL + 1}
    for identity, row in wanted.items():
        assert table.rows[identity] in (baseline[identity], row), (label, identity, "owned row drift")
        table.put(row)
    output = table.encode()
    check = task.DBC(name, output)
    assert check.strings == task.DBC(name, raw).strings
    assert set(check.records) == set(table.original_records)
    assert all(check.records[i] == value for i,value in table.original_records.items() if i not in wanted)
    assert all(check.rows[i] == row for i,row in wanted.items())
    path = task.ROOT / "DBCs" / (name + "_" + task.sha(output) + ".dbc")
    task.publisher.install_bytes(path, output)
    return dict(label=label, table=name, kind=kind, source=source, target=str(target),
        member="DBFilesClient\\" + name + ".dbc", before_sha256=task.sha(raw), sha256=task.sha(output),
        path=str(path), owned_ids=list(wanted), unrelated_records_exact=True)


def prepare():
    assert not (task.ROOT / "Plan.json").exists()
    owned = copy.deepcopy(task.load(INITIAL_ROOT / "Owned_Rows.json"))
    owned["SpellVisualKit"][0]["BaseEffect"] = 717
    owned["SpellVisualKit"][1]["AnimID"] = 1076
    changes, protected, dependencies = [], [], []
    base_dependencies = {}
    with task.lease("client-archive-write"), task.lease("server-dbc-write"):
        for label, client in task.CLIENTS.items():
            with task.Effective(client) as effective:
                member = r"DBFilesClient\SpellVisualKit.dbc"
                raw, source = effective.read(member)
                assert Path(source).name.lower() == "patch-i.mpq"
                changes.append(merge(label, "SpellVisualKit", raw, owned["SpellVisualKit"], source,
                                     client / "Data/Patch-I.mpq", "client"))
                for member in (r"DBFilesClient\Spell.dbc", r"DBFilesClient\SkillLineAbility.dbc",
                    r"DBFilesClient\SpellVisual.dbc", r"DBFilesClient\SpellVisualEffectName.dbc",
                    r"DBFilesClient\AnimationData.dbc", r"DBFilesClient\CreatureDisplayInfo.dbc",
                    r"DBFilesClient\ItemDisplayInfo.dbc", r"DBFilesClient\SpellIcon.dbc"):
                    raw, source = effective.read(member)
                    assert raw
                    protected.append(dict(label=label, member=member, source=source, sha256=task.sha(raw)))
                effects = task.DBC("SpellVisualEffectName", effective.read(r"DBFilesClient\SpellVisualEffectName.dbc")[0])
                assert effects.rows[717]["FileName"].lower() == r"spells\ghost_state.mdx"
                animations = task.DBC("AnimationData", effective.read(r"DBFilesClient\AnimationData.dbc")[0])
                assert animations.rows[1076]["Name"] == "Monk2HLIdle"
                assert animations.rows[1076]["Weaponflags"] == 32
                for member in (r"Spells\Ghost_state.m2", r"Spells\Ghost_state00.skin", r"Particles\Flame02.blp"):
                    raw, source = effective.read(member)
                    if raw is None:
                        assert label == "ashes_updates" and member in base_dependencies, (label, member)
                        dependencies.append(dict(label=label, member=member,
                            recipient_base_dependency=base_dependencies[member]))
                    else:
                        if member in base_dependencies:
                            assert task.sha(raw) == base_dependencies[member]["sha256"]
                        base_dependencies[member] = dict(source=source, sha256=task.sha(raw))
                        dependencies.append(dict(label=label, member=member, **base_dependencies[member]))
        for label, server in task.SERVERS.items():
            path = server / "Data/dbc/SpellVisualKit.dbc"
            changes.append(merge(label, "SpellVisualKit", path.read_bytes(), owned["SpellVisualKit"],
                                 str(path), path, "server"))
    initial = task.load(INITIAL_ROOT / "Plan.json")
    task.save(task.ROOT / "Owned_Rows.json", owned)
    task.save(task.ROOT / "Plan.json", dict(tables=changes, protected=protected, dependencies=dependencies,
        sql=str(task.MIGRATION), sql_sha256=initial["sql_sha256"], initial_plan=str(INITIAL_ROOT / "Plan.json"),
        database_migration_unchanged=True, native_particle_effect=717, gameplay_verified=False))
    print("Prepared six visual-kit revisions; native ghost dependencies and weapon pose verified")


def main():
    mode = sys.argv[1]
    if mode == "prepare":
        prepare()
        return
    # Load task-local modules explicitly: shared authoring tools also have build/deploy/verify modules.
    import importlib.util
    def local(name):
        spec = importlib.util.spec_from_file_location("wraith_revision_" + name, Path(__file__).with_name(name + ".py"))
        value = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(value)
        return value
    if mode in ("server", "client-freeze", "client-build"):
        sys.argv = ["build.py", mode]
        local("build").main()
    elif mode in ("data", "callbacks", "hover"):
        verify = local("verify")
        proof = dict(data=verify.data(), sql=verify.sql()) if mode == "data" else (
            verify.callbacks() if mode == "callbacks" else local("verify_hover").main())
        task.save(task.ROOT / "Verification" / (mode + ".json"), proof)
        print(proof)
    elif mode in ("clients", "servers", "sources"):
        task.merge = merge
        deploy = local("deploy")
        if mode == "clients":
            deploy.clients()
        elif mode == "servers":
            deploy.servers(database_already_applied=True)
        else:
            with task.lease("server-publish"):
                task.save(task.DELIVERY / "Source_Mirrors.json", dict(passed=True, files=deploy.sources()))
    else:
        raise ValueError(mode)


if __name__ == "__main__":
    assert __debug__
    main()
