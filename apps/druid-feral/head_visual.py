"""Move only the custom Roar kit from the feet to the head in every maintained DBC."""
import argparse
from contextlib import ExitStack
from pathlib import Path

from feral_common import Archive, CLIENTS, DBC, ROAR, ROOT, change, delivery, digest, effective, load, save, sha
import release

HEAD = ROOT / "RoarHead"
MEMBER = "DBFilesClient\\SpellVisualKit.dbc"


def patch(raw):
    dbc = DBC("SpellVisualKit", raw)
    assert dbc.rows[ROAR]["HeadEffect"] == 0 and dbc.rows[ROAR]["BaseEffect"] == ROAR
    before = dict(dbc.rows[ROAR])
    change(dbc, ROAR, {"HeadEffect": ROAR, "BaseEffect": 0})
    result = dbc.encode()
    checked = DBC("SpellVisualKit", result)
    assert all(checked.records[i] == record for i, record in dbc.original_records.items() if i != ROAR)
    assert {k: v for k, v in checked.rows[ROAR].items() if k not in ("HeadEffect", "BaseEffect")} == {
        k: v for k, v in before.items() if k not in ("HeadEffect", "BaseEffect")}
    return result


def staged(label, raw):
    output, backup = HEAD / "Staged" / label, HEAD / "Rollback" / label
    output.parent.mkdir(parents=True, exist_ok=True)
    backup.parent.mkdir(parents=True, exist_ok=True)
    backup.write_bytes(raw)
    output.write_bytes(patch(raw))
    return dict(path=str(output), backup=str(backup), before=sha(raw), after=digest(output))


def prepare():
    assert not (HEAD / "Plan.json").exists(), "The head-visual plan already exists"
    previous = load(ROOT / "Plan.json")
    save(HEAD / "Before_Main_Plan.json", previous)
    plan = dict(archives=[], files=[], installed=False, effect=ROAR, attachment="HeadEffect")
    for key, client in CLIENTS.items():
        target = client / "Data/Patch-I.mpq"
        with effective.Effective(client) as current, Archive(target) as archive:
            raw, _ = current.read(MEMBER)
            assert raw == archive.read(MEMBER), "A later archive shadows the Roar visual kit"
        entry = dict(member=MEMBER, **staged(Path(key) / "SpellVisualKit.dbc", raw))
        plan["archives"].append(dict(key=key, target=str(target), entries=[entry],
            stamp=[target.stat().st_size, target.stat().st_mtime_ns]))
    for index, row in enumerate(previous["files"]):
        if Path(row["target"]).name == "SpellVisualKit.dbc":
            target = Path(row["target"])
            assert digest(target) == row["after"]
            plan["files"].append(dict(target=str(target), **staged(Path("Files") / str(index) / target.name,
                target.read_bytes())))
    reference = ROOT / "Prepared/Reference/SpellVisualKit.dbc"
    (HEAD / "Reference_before.dbc").write_bytes(reference.read_bytes())
    reference.write_bytes(patch(reference.read_bytes()))
    save(HEAD / "Plan.json", plan)
    print("Prepared and checked head attachment in three archives and all loose visual-kit DBCs.", flush=True)


def install():
    delivery.idle()
    (HEAD / "Reports").mkdir(parents=True, exist_ok=True)
    plan = load(HEAD / "Plan.json")
    assert not plan["installed"]
    receipts = []
    with ExitStack() as stack:
        for name in ("client-archive-write", "client-archive-write.lock", "server-publish", "server-publish.lock",
                     "server-dbc-write", "server-dbc-write.lock"):
            stack.enter_context(delivery.lease(name))
        delivery.idle()
        for row in plan["archives"]:
            if not row.get("installed"):
                delivery.archive(HEAD, row)
                save(HEAD / "Plan.json", plan)
        for index, row in enumerate(plan["files"]):
            assert digest(row["target"]) in (row["before"], row["after"]), row["target"]
            release.runtime.publish(Path(row["target"]), Path(row["path"]).read_bytes(),
                Path("RoarHead") / str(index) / "SpellVisualKit.dbc", receipts)
    main = load(ROOT / "Plan.json")
    for row in main["archives"]:
        if Path(row["target"]).name == "Patch-I.mpq":
            entry = next(r["entries"][0] for r in plan["archives"] if r["target"] == row["target"])
            owned = next(r for r in row["entries"] if r["member"] == MEMBER)
            owned.update(path=entry["path"], after=entry["after"])
    for row in main["files"]:
        if Path(row["target"]).name == "SpellVisualKit.dbc":
            entry = next(r for r in plan["files"] if r["target"] == row["target"])
            row.update(staged=entry["path"], after=entry["after"])
    save(ROOT / "Plan.json", main)
    plan.update(installed=True, published=receipts, unrelated_records_preserved=True)
    save(HEAD / "Plan.json", plan)
    print("Installed and verified the Roar head attachment in every maintained folder.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "install"))
    globals()[parser.parse_args().mode]()
