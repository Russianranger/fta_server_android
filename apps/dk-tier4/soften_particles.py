"""Soften only the private DK T4 helm/shoulder RGB ramps, retaining current fits.

Prepare from the effective installed models, then deploy that exact reviewed plan.
Small color preimages reconstruct every original model for byte-exact validation;
no archive backups or historical authoring models are used as replacement inputs.
"""
from datetime import datetime, timezone
from pathlib import Path
import argparse
import copy
import json
import math
import struct
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "apps/dk-tier6"))
from prepare_delivery import CLIENTS, Effective, lease, sha
import deploy_clients as publisher
from native_io import DBC, query

AUTHORING = Path(r"G:\WoW Stuff\Tools-master\DK_Tier4_Authoring_20261007")
ROOT = AUTHORING / "Effects_20261009"
DELIVERY = Path(r"G:\Codex_Workspace\DeploymentArtifacts\DK_Tier4_Effects_20261009")
CONTRACT = AUTHORING / "Visuals/Object_Asset_Contract_Current.json"
FACTOR = 0.8
IDS = (931200, 931201, 931208, 931209, 931216, 931217)


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save(path, value):
    publisher.install_bytes(path, (json.dumps(value, indent=2) + "\n").encode())


def key(member):
    return member.replace("/", "\\").lower()


def require_member(member):
    parts = key(member).split("\\")
    assert len(parts) == 4 and parts[:2] == ["item", "objectcomponents"], member
    assert parts[2] in ("head", "shoulder"), member
    assert parts[3].startswith(("dkt4_blood_", "dkt4_frost_", "dkt4_unholy_")), member
    assert parts[3].endswith(".m2") and ":" not in member and ".." not in parts, member


def soften(raw, model, expected_ramp):
    require_member(model["member"])
    assert raw[:8] == b"MD20\x08\x01\0\0"
    count, start = struct.unpack_from("<II", raw, 296)
    assert count == (5 if model["slot"] == "Head" else 4)
    assert start + count * 476 <= len(raw)
    result, spans, emitters = bytearray(raw), {}, []
    expected = [float(v) for rgb in expected_ramp for v in rgb]
    for index in range(count):
        at = start + index * 476
        assert raw[at + 40] == 4 and struct.unpack_from("<I", raw, at + 4)[0] & 0x20000
        times, time_offset, keys, offset = struct.unpack_from("<4I", raw, at + 260)
        assert times == keys == 3 and offset + keys * 12 <= len(raw)
        assert time_offset + times * 2 <= len(raw)
        values = list(struct.unpack_from("<9f", raw, offset))
        assert values == expected, ("Unexpected installed particle colors", model["member"], index)
        assert all(math.isfinite(v) and 0 <= v <= 255 for v in values)
        if offset not in spans:
            assert all(offset + 36 <= other or other + 36 <= offset for other in spans)
            packed = struct.pack("<9f", *(v * FACTOR for v in values))
            result[offset:offset + 36] = packed
            spans[offset] = dict(offset=offset, before=values, after=list(struct.unpack("<9f", packed)))
        emitters.append(dict(index=index, rgb_offset=offset, native_alpha_and_other_tracks_exact=True))
    proof = dict(member=model["member"], family=model["family"], slot=model["slot"],
        before_sha256=sha(raw), sha256=sha(result), bytes=len(raw), emitters=emitters,
        color_spans=list(spans.values()), brightness_factor=FACTOR,
        only_embedded_particle_rgb_changed=True, alpha_geometry_uv_fit_tracks_textures_exact=True)
    verify(bytes(result), proof)
    return bytes(result), proof


def verify(raw, row):
    require_member(row["member"])
    assert len(raw) == row["bytes"] and sha(raw) == row["sha256"]
    restored = bytearray(raw)
    for span in row["color_spans"]:
        at = span["offset"]
        assert list(struct.unpack_from("<9f", raw, at)) == span["after"]
        expected = struct.pack("<9f", *(v * FACTOR for v in span["before"]))
        assert raw[at:at + 36] == expected
        struct.pack_into("<9f", restored, at, *span["before"])
    assert sha(restored) == row["before_sha256"], "A byte outside the RGB keys changed"


def routing(effective):
    raw, source = effective.read(r"DBFilesClient\ItemDisplayInfo.dbc")
    dbc = DBC("ItemDisplayInfo", raw)
    rows = [dbc.rows[item] for item in IDS]
    assert all(r["ParticleColorID"] == 0 and r["ModelName[0]"].startswith("DKT4_") for r in rows)
    return dict(member=r"DBFilesClient\ItemDisplayInfo.dbc", sha256=sha(raw), source=source, rows=rows)


def prepare():
    plan_path = ROOT / "Plan.json"
    assert not plan_path.exists(), "Existing plan: verify or deploy it; do not compound the reduction"
    contract = load(CONTRACT)
    models = contract["models"]
    assert len(models) == 99 and {m["slot"] for m in models} == {"Head", "Shoulder"}
    database = query("SELECT entry,name,displayid,InventoryType FROM item_template "
                     "WHERE entry IN (931200,931201,931208,931209,931216,931217) ORDER BY entry")
    assert tuple(int(row["entry"]) for row in database) == IDS
    assert all(row["entry"] == row["displayid"] and int(row["InventoryType"]) in (1, 3) for row in database)
    assets, clients = [], []
    with lease("client-archive-write"):
        for label, client in CLIENTS.items():
            with Effective(client) as effective:
                route = routing(effective)
                for model in models:
                    raw, source = effective.read(model["member"])
                    assert raw is not None and Path(source).name.lower() == "patch-zb.mpq"
                    ramp = contract["embedded_private_particle_rgb_ramps"][model["family"]]
                    candidate, proof = soften(raw, model, ramp)
                    if label == "chromiecraft":
                        path = ROOT / "Assets" / Path(model["member"].replace("\\", "/"))
                        publisher.install_bytes(path, candidate)
                        assets.append(dict(proof, path=str(path), authoring_previous_sha256=model["sha256"],
                                           latest_fit_differs_from_authoring=sha(raw) != model["sha256"]))
                    else:
                        expected = next(a for a in assets if a["member"] == model["member"])
                        assert proof["before_sha256"] == expected["before_sha256"], "Client fit divergence"
                protected = []
                for asset in contract["assets"]:
                    if key(asset["member"]).endswith(".m2"):
                        continue
                    raw, source = effective.read(asset["member"])
                    assert raw and sha(raw) == asset["sha256"]
                    protected.append(dict(member=asset["member"], sha256=sha(raw), source=source))
                for member in (r"DBFilesClient\CreatureDisplayInfo.dbc", r"DBFilesClient\Spell.dbc"):
                    raw, source = effective.read(member)
                    protected.append(dict(member=member, sha256=sha(raw), source=source))
                clients.append(dict(label=label, root=str(client), routing=route, protected=protected))
    plan = dict(prepared=True, brightness_factor=FACTOR, assets=assets, clients=clients,
        database_reference=database, authoring_contract_sha256=sha(CONTRACT.read_bytes()),
        particles=sum(len(a["emitters"]) for a in assets), scope="DK T4 private helms and shoulders only",
        client_runtime_tested=False, created_utc=datetime.now(timezone.utc).isoformat())
    save(plan_path, plan)
    print(json.dumps(dict(prepared=True, models=len(assets), emitters=plan["particles"],
        factor=FACTOR, retained_recent_fit_models=sum(a["latest_fit_differs_from_authoring"] for a in assets))))


def check_client(record, assets, installed):
    with Effective(Path(record["root"])) as effective:
        for asset in assets:
            raw, source = effective.read(asset["member"])
            assert Path(source).name.lower() == "patch-zb.mpq"
            assert sha(raw) in ([asset["sha256"]] if installed else [asset["sha256"], asset["before_sha256"]])
            if sha(raw) == asset["sha256"]:
                verify(raw, asset)
        for row in record["protected"] + [record["routing"]]:
            raw, source = effective.read(row["member"])
            assert sha(raw) == row["sha256"] and source == row["source"], row["member"]


def sync_authoring(plan):
    contract = load(CONTRACT)
    original = load(AUTHORING / "Visuals/Object_Asset_Contract.json")
    original_hashes = {key(a["member"]):a["sha256"] for a in original["assets"]}
    by_member = {key(a["member"]):a for a in plan["assets"]}
    already = contract.get("effects_revision") == "20261009-rgb80"
    assert already or sha(CONTRACT.read_bytes()) == plan["authoring_contract_sha256"]
    targets = {}
    for model in contract["models"]:
        row = by_member[key(model["member"])]
        # Older Worgen fits point into revision folders. Keep those historical files
        # intact and consolidate the installed fit plus new RGB into canonical Loose.
        path = AUTHORING / "Visuals/Loose" / Path(model["member"].replace("\\", "/"))
        assert path.resolve().is_relative_to((AUTHORING / "Visuals/Loose").resolve())
        assert sha(path.read_bytes()) in (row["authoring_previous_sha256"], row["sha256"],
            row["before_sha256"], original_hashes[key(model["member"])])
        targets[key(model["member"])] = path
    for model in contract["models"]:
        row = by_member[key(model["member"])]
        path = targets[key(model["member"])]
        publisher.install_bytes(path, Path(row["path"]).read_bytes())
        if not already:
            if "proof" in model:
                model["previous_authoring_proof"] = model.pop("proof")
            model["previous_authoring_path"] = model["path"]
        model["path"] = str(path)
        model["sha256"] = row["sha256"]
        model["proof"] = {k:v for k,v in row.items() if k != "path"}
    for asset in contract["assets"]:
        if key(asset["member"]) in by_member:
            asset["sha256"] = by_member[key(asset["member"])]["sha256"]
            asset["path"] = str(targets[key(asset["member"])])
    if not already:
        contract["previous_particle_rgb_ramps"] = copy.deepcopy(contract["embedded_private_particle_rgb_ramps"])
        contract["embedded_private_particle_rgb_ramps"] = {
            family:[[struct.unpack("<f", struct.pack("<f", v * FACTOR))[0] for v in rgb] for rgb in ramps]
            for family, ramps in contract["previous_particle_rgb_ramps"].items()}
    contract["effects_revision"] = "20261009-rgb80"
    contract["effects_plan"] = str(ROOT / "Plan.json")
    contract["effect_and_fit_baseline"] = "Effective installed models; includes the six newer Gnome helm fits"
    contract["runtime_tested"] = False
    save(CONTRACT, contract)
    save(AUTHORING / "Release/Effects_Current.json", dict(revision=contract["effects_revision"],
        plan=str(ROOT / "Plan.json"), assets=plan["assets"], runtime_tested=False))


def deploy():
    plan = load(ROOT / "Plan.json")
    for row in plan["assets"]:
        verify(Path(row["path"]).read_bytes(), row)
    contract = load(CONTRACT)
    assert (contract.get("effects_revision") == "20261009-rgb80"
            or sha(CONTRACT.read_bytes()) == plan["authoring_contract_sha256"]), "Authoring contract drift"
    # Reuse the reviewed block-preserving writer; route all new receipts to this revision.
    publisher.ROOT = DELIVERY
    publisher.save = lambda name, data: save(DELIVERY / name, data)
    receipts = []
    with lease("client-archive-write"):
        publisher.closed(("WoW", "WarcraftXLHost"))
        for record in plan["clients"]:
            check_client(record, plan["assets"], installed=False)
        for record in plan["clients"]:
            path = Path(record["root"]) / "Data/patch-ZB.mpq"
            receipts.append(publisher.publish_archive(record["label"], path, plan["assets"]))
            check_client(record, plan["assets"], installed=True)
        finish(plan, receipts)


def finish(plan, receipts):
    sync_authoring(plan)
    save(DELIVERY / "Deployment.json", dict(installed=True, archives=receipts, authoring_synced=True,
        models_per_client=len(plan["assets"]), brightness_factor=FACTOR, client_runtime_tested=False,
        no_database_dbc_server_binary_changes=True, full_archive_backups_created=0))


def finalize():
    """Resume authoring publication after all archive receipts passed, without MPQ writes."""
    plan = load(ROOT / "Plan.json")
    for row in plan["assets"]:
        verify(Path(row["path"]).read_bytes(), row)
    receipts = []
    with lease("client-archive-write"):
        for record in plan["clients"]:
            check_client(record, plan["assets"], installed=True)
            receipt = load(DELIVERY / "Delivery/Clients" / (record["label"] + ".json"))
            assert receipt["installed"] and receipt["verified_members"] == len(plan["assets"])
            assert Path(receipt["archive"]) == Path(record["root"]) / "Data/patch-ZB.mpq"
            assert receipt["assets"] == plan["assets"] and Path(receipt["evidence"]).stat().st_size > 0
            receipts.append(receipt)
        finish(plan, receipts)
    print(json.dumps(dict(installed=True, authoring_synced=True, resumed_without_archive_writes=True)))


def check():
    plan = load(ROOT / "Plan.json")
    for row in plan["assets"]:
        verify(Path(row["path"]).read_bytes(), row)
    deployed = (DELIVERY / "Deployment.json").exists()
    with lease("client-archive-write"):
        for client in plan["clients"]:
            check_client(client, plan["assets"], installed=deployed)
    if deployed:
        contract = load(CONTRACT)
        assert contract["effects_revision"] == "20261009-rgb80"
        for asset in contract["assets"]:
            assert sha(Path(asset["path"]).read_bytes()) == asset["sha256"]
    print(json.dumps(dict(passed=True, deployed=deployed, models=99, particles=plan["particles"],
        client_runtime_tested=False, exact_preservation_outside_rgb=True)))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Validation requires Python assertions; do not run with -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "deploy", "verify", "finalize"))
    args = parser.parse_args()
    {"prepare":prepare, "deploy":deploy, "verify":check, "finalize":finalize}[args.action]()
