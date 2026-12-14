"""Prepare or explicitly deploy the two raptor mount models to the three maintained clients."""
import argparse
from contextlib import ExitStack
from datetime import datetime, timezone
import gzip
import importlib.util
import json
from pathlib import Path
import shutil
import sys

from repair_raptor_events import MANIFEST, call_tracks, events, repair, sha


# Reuse the existing process guards, archive allowlist, locks, and block fingerprinting.
HELPERS = Path(__file__).resolve().parents[1] / "player-effect-bounds"
sys.path.insert(0, str(HELPERS))
SPEC = importlib.util.spec_from_file_location("raptor_archive_helpers", HELPERS / "deploy.py")
archive_tools = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(archive_tools)
CLIENTS = archive_tools.CLIENTS
Archive = archive_tools.Archive
Effective = archive_tools.Effective
save = archive_tools.save


def records():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))["models"]


def check(raw, record):
    output = repair(raw, record)
    if repair(output, record) != output:
        raise ValueError("Repair is not idempotent")
    corrupted = raw[:0x130] + bytes([raw[0x130] ^ 1]) + raw[0x131:]
    for invalid in (corrupted, raw[:263], b"MD21" + raw[4:]):
        try:
            repair(invalid, record)
        except ValueError:
            pass
        else:
            raise ValueError("Unexpected input was accepted")
    before, after = events(raw), events(output)
    protected_before = [r for r in before if not (r["token"] == "$CAH" and r["animation"] in (0, 5))]
    protected_after = [r for r in after if not (r["token"] == "$CAH" and r["animation"] in (0, 5))]
    special = [r for r in before if r["animation"] == 94 and r["count"]]
    if protected_before != protected_after or not any(r["token"] == "$FD1" for r in special):
        raise ValueError("Other events or MountSpecial sounds changed")
    changed = [i for i, (a, b) in enumerate(zip(raw, output)) if a != b]
    return output, dict(member=record["member"], changed_byte_offsets=changed,
                        suppressed_tracks=call_tracks(raw), preserved_mount_special=special,
                        all_other_bytes_exact=True, idempotent=True, unexpected_input_rejected=True)


def prepare(root):
    if root.exists():
        raise FileExistsError("Preparation requires a new external directory")
    models, clients, checks, outputs = records(), [], [], {}
    for label, client in CLIENTS.items():
        original, protected = {}, []
        with Effective(client) as effective:
            for record in models:
                member = record["member"]
                raw, source = effective.read(member.replace("/", "\\"))
                if source != client / "Data/patch-ZB.mpq" or (client / member).exists():
                    raise ValueError("Unexpected effective model source: " + str(source))
                output, proof = check(raw, record)
                outputs[member], original[member] = output, raw
                checks.append(dict(client=label, **proof))
            for name in ("Spell", "CreatureDisplayInfo", "CreatureModelData", "CreatureSoundData", "SoundEntries"):
                member = "DBFilesClient\\" + name + ".dbc"
                raw, source = effective.read(member)
                protected.append(dict(member=member, source=str(source), sha256=sha(raw)))
        for member, raw in original.items():
            target = root / "Original" / label / member
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            if target.read_bytes() != raw:
                raise OSError("Rollback preimage readback mismatch")
        clients.append(dict(label=label, client=str(client), archive=str(client / "Data/patch-ZB.mpq"),
                            protected=protected))
    for member, output in outputs.items():
        target = root / "Share" / member
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(output)
        if target.read_bytes() != output:
            raise OSError("Prepared model readback mismatch")
    shutil.copyfile(MANIFEST, root / "Share" / MANIFEST.name)
    instructions = (
        "Raptor mount call repair for WoW 3.3.5a (12340)\n\n"
        "Close WoW and WarcraftXLHost. Import the two Creature/RidingRaptor2 M2 files into\n"
        "your existing Data/patch-ZB.mpq, preserving their archive paths. Keep a backup of\n"
        "those two original members first. Do not replace the whole archive or copy the\n"
        "files loose into WoW: import them with an MPQ editor. No skins or DBCs are needed.\n\n"
        "Removes repetitive standing/running raptor attack calls. Footsteps, movement,\n"
        "spacebar/rearing sounds, geometry and animations are unchanged. This also affects\n"
        "player mounts using these same two models. Other mount families are unchanged.\n\n"
        "Restart WoW. Listen to regular and swift bot/player raptors for at least 60 seconds\n"
        "standing and running. Check footsteps and spacebar/rearing, plus another mount family.\n"
        "Audible in-game confirmation remains required.\n"
    )
    (root / "Share/INSTALL.txt").write_text(instructions, encoding="utf-8", newline="\n")
    save(root / "plan.json", dict(models=models, clients=clients, checks=checks, client_runtime_tested=False))
    print("Prepared and checked two models for three clients: " + str(root), flush=True)


def load_plan(root):
    plan = json.loads((root / "plan.json").read_text(encoding="utf-8"))
    if plan["models"] != records() or sorted(row["label"] for row in plan["clients"]) != sorted(CLIENTS):
        raise ValueError("Plan differs from the source manifest or destination allowlist")
    for row in plan["clients"]:
        client = CLIENTS[row["label"]]
        if Path(row["client"]).resolve() != client.resolve():
            raise ValueError("Client destination mismatch")
        if Path(row["archive"]).resolve() != (client / "Data/patch-ZB.mpq").resolve():
            raise ValueError("Archive destination mismatch")
    return plan


def publish(root, row, models, rollback=False):
    path = Path(row["archive"])
    archive_tools.closed()
    archive_tools.exclusive_probe(path)
    archive_tools.check_effective(row, models)
    before = archive_tools.mpq_blocks.block_state(path)
    stamp = (path.stat().st_size, path.stat().st_mtime_ns)
    excluded, changed = set(), []
    with Archive(path) as archive:
        for record in models:
            original = root / "Original" / row["label"] / record["member"]
            output = root / "Share" / record["member"]
            if repair(original.read_bytes(), record) != output.read_bytes():
                raise ValueError("Prepared or rollback payload changed")
            target = original if rollback else output
            current = archive.read(record["member"].replace("/", "\\"))
            if sha(current) not in (record["before_sha256"], record["after_sha256"]):
                raise ValueError("Archive model changed; rebase before publishing")
            if current != target.read_bytes():
                changed.append((record, target))
        members = [record["member"].replace("/", "\\") for record, _ in changed]
        for member in members + ["(listfile)", "(attributes)", "(signature)"]:
            identity = archive_tools.mpq_blocks.member_index(archive, member)
            if identity is not None:
                excluded.add(identity["index"])
    print(row["label"] + ": verifying original archive blocks", flush=True)
    fingerprints = archive_tools.fingerprints(path, before, excluded)
    mode = "Rollback" if rollback else "Delivery"
    save(root / mode / (row["label"] + "_pending.json"),
         dict(archive=str(path), changed_members=members, verified=False, rollback=rollback))
    archive_tools.closed()
    archive_tools.exclusive_probe(path)
    if stamp != (path.stat().st_size, path.stat().st_mtime_ns):
        raise ValueError("Archive changed during verification")
    if changed:
        with archive_tools.Writer(path) as archive:
            for record, target in changed:
                archive.add(record["member"].replace("/", "\\"), target)
    after = archive_tools.mpq_blocks.block_state(path)
    old_members = {tuple(h[:4]) for h in before["hashes"] if h[4] < 0xFFFFFFFE}
    new_hashes = {tuple(h[:4]): h[4] for h in after["hashes"] if h[4] < 0xFFFFFFFE}
    old_hashes = {tuple(h[:4]): h[4] for h in before["hashes"] if h[4] < 0xFFFFFFFE and h[4] not in excluded}
    if old_members != set(new_hashes) or any(new_hashes.get(k) != v for k, v in old_hashes.items()):
        raise ValueError("Unrelated MPQ member mapping or locale set changed")
    if any(after["blocks"][i] != before["blocks"][i] for i in fingerprints):
        raise ValueError("Unrelated MPQ block metadata changed")
    print(row["label"] + ": verifying preserved archive bytes", flush=True)
    remaining = set(range(after["block_count"])) - set(fingerprints)
    if fingerprints != archive_tools.fingerprints(path, after, remaining):
        raise ValueError("Unrelated compressed MPQ bytes changed")
    archive_tools.check_effective(row, models, after=not rollback)
    installed = []
    with Effective(Path(row["client"])) as effective:
        for record in models:
            raw, source = effective.read(record["member"].replace("/", "\\"))
            target = root / "Original" / row["label"] / record["member"] if rollback else (
                root / "Share" / record["member"])
            if raw != target.read_bytes() or source != path:
                raise ValueError("Installed model readback mismatch")
            installed.append(dict(member=record["member"], sha256=sha(raw)))
    evidence = root / mode / (row["label"] + "_blocks.json.gz")
    with gzip.open(evidence, "wt", encoding="utf-8") as stream:
        json.dump(dict(before=before, after=after, untouched_sha256=fingerprints,
                       excluded=sorted(excluded)), stream)
    receipt = dict(archive=str(path), verified=True, rollback=rollback, installed=installed,
                   written_members=len(changed), unrelated_blocks_exact=len(fingerprints),
                   unrelated_hash_mappings_exact=len(old_hashes), evidence=str(evidence),
                   client_runtime_tested=False, utc=datetime.now(timezone.utc).isoformat())
    save(root / mode / (row["label"] + ".json"), receipt)
    print(row["label"] + ": verified; " + str(len(fingerprints)) + " unrelated blocks exact", flush=True)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "deploy", "rollback"))
    parser.add_argument("root", type=Path, help="External preparation and evidence directory")
    parser.add_argument("--apply", action="store_true", help="Required for deployment or rollback archive writes")
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args.root)
        return
    if not args.apply:
        parser.error("Archive changes require --apply")
    plan = load_plan(args.root)
    with ExitStack() as stack:
        for name in ("client-archive-write", "client-archive-write.lock"):
            stack.enter_context(archive_tools.lease(name))
        rollback = args.action == "rollback"
        receipts = [publish(args.root, row, plan["models"], rollback) for row in plan["clients"]]
    mode = "Rollback" if rollback else "Delivery"
    save(args.root / mode / "deployment.json", dict(complete=True, clients=receipts, client_runtime_tested=False))


if __name__ == "__main__":
    main()
