"""Prepare and publish narrow icon repairs plus Grave Rot's private spell icon."""
from pathlib import Path
import argparse
import json
import struct
import sys
from PIL import Image

from icon_contract import inspect, normalize, sha

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "apps/dk-tier6"))
from prepare_delivery import CLIENTS, SERVERS, Effective, lease
from native_io import DBC, query
import deploy_clients as publisher
from png_to_wotlk_blp_fixed_v6_exe_ready import build_blp2_paletted

ROOT = Path(r"G:\WoW Stuff\Tools-master\Icon_Format_Audit_20261009")
DELIVERY = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Icon_Repairs_GraveRot_20261009")
ICON_ID = 981305
SPELL_IDS = (970354, 970365)
ICON_MEMBER = r"Interface\Icons\Spell_DK_GraveRot.blp"
MASTER = ROOT / "GraveRot/Grave_Rot_Master.png"


def save(path, value):
    publisher.install_bytes(path, (json.dumps(value, indent=2) + "\n").encode())


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def candidate(member, raw, before=None, **extra):
    assert member.lower().startswith("interface\\icons\\") and member.lower().endswith(".blp")
    assert ":" not in member and ".." not in member.split("\\")
    proof, images = inspect(raw)
    path = ROOT / "Assets" / member.replace("\\", "/")
    publisher.install_bytes(path, raw)
    return dict(member=member, path=str(path), sha256=sha(raw), before_sha256=before,
                validation=proof, **extra)


def merge_dbc(name, raw, label, source, target, kind):
    table = DBC(name, raw)
    if name == "SpellIcon":
        row = dict(ID=ICON_ID, TextureFilename=ICON_MEMBER[:-4])
        assert ICON_ID not in table.rows or table.rows[ICON_ID] == row, "Icon ID collision"
        if ICON_ID not in table.rows:
            table.put(row)
        owned = {ICON_ID}
    else:
        owned = set(SPELL_IDS)
        assert table.size == 4 * len(table.fields)
        for identity in SPELL_IDS:
            row = dict(table.rows[identity])
            assert row["Name_Lang[0]"] == "Grave Rot" and row["SpellIconID"] in (3141, ICON_ID)
            # Replace exactly one uint32 in each existing record, preserving string offsets.
            index = next(i for i, field in enumerate(table.fields) if field[0] == "SpellIconID")
            record = bytearray(table.records[identity])
            struct.pack_into("<I", record, index * 4, ICON_ID)
            table.records[identity] = bytes(record)
    output = table.encode()
    check = DBC(name, output)
    assert bytes(check.strings).startswith(bytes(DBC(name, raw).strings))
    assert all(check.records[i] == record for i, record in table.original_records.items() if i not in owned)
    if name == "Spell":
        for identity in SPELL_IDS:
            expected = dict(table.rows[identity], SpellIconID=ICON_ID)
            assert check.rows[identity] == expected
        assert check.strings == table.strings
    else:
        assert check.rows[ICON_ID] == row
    path = ROOT / "DBCs" / (name + "_" + sha(output) + ".dbc")
    publisher.install_bytes(path, output)
    return dict(label=label, kind=kind, table=name, member="DBFilesClient\\" + name + ".dbc",
        source=source, target=str(target), path=str(path), before_sha256=sha(raw), sha256=sha(output),
        owned_ids=sorted(owned), unrelated_records_and_strings_preserved=True)


def prepare():
    assert not (ROOT / "Plan.json").exists(), "Keep the existing prepared plan; verify it before deployment"
    rows = load(ROOT / "Primary_Icon_Audit.json")
    selected = [r for r in rows if r["dimensions"] != [64, 64] or r["format_issues"]]
    assert len(selected) == 105
    assets, protected, tables = [], [], []
    assert not query("SELECT ID FROM spell_dbc WHERE ID IN (970354,970365) "
                     "OR SpellIconID=981305 OR ActiveIconID=981305"), "Rebase database icon routing"
    with lease("client-archive-write"), lease("server-dbc-write"):
        for label, client in CLIENTS.items():
            with Effective(client) as effective:
                for source in selected:
                    member = source["member"]
                    assert (member.startswith((r"interface\icons\dkt4_", r"interface\icons\inv_wds_"))
                            or member == r"interface\icons\inv_dinkle_goblinglider.blp")
                    raw, archive = effective.read(member)
                    assert sha(raw) == source["sha256"] and Path(archive).name.lower() == "patch-zb.mpq"
                    if label == "chromiecraft":
                        fixed, proof, image = normalize(raw)
                        assets.append(candidate(member, fixed, sha(raw), repair=proof))
                        preview = ROOT / "Decoded" / (Path(member).stem + ".png")
                        preview.parent.mkdir(parents=True, exist_ok=True)
                        image.save(preview)
                raw, archive = effective.read(ICON_MEMBER)
                assert raw is None, "Private icon asset already exists"
                for name in ("Spell", "SpellIcon"):
                    raw, source = effective.read("DBFilesClient\\" + name + ".dbc")
                    assert Path(source).name.lower() == "patch-i.mpq"
                    tables.append(merge_dbc(name, raw, label, source, client / "Data/Patch-I.mpq", "client"))
                for member in (r"DBFilesClient\CreatureDisplayInfo.dbc", r"DBFilesClient\ItemDisplayInfo.dbc"):
                    raw, source = effective.read(member)
                    protected.append(dict(label=label, member=member, source=source, sha256=sha(raw)))
        for label, server in SERVERS.items():
            for name in ("Spell", "SpellIcon"):
                path = server / "Data/dbc" / (name + ".dbc")
                tables.append(merge_dbc(name, path.read_bytes(), label, str(path), path, "server"))
    master = Image.open(MASTER).convert("RGBA")
    icon = master.convert("RGB").resize((64, 64), Image.Resampling.LANCZOS).convert("RGBA")
    icon.putalpha(master.getchannel("A").resize((64, 64), Image.Resampling.LANCZOS))
    mips = []
    for level in range(7):
        side = max(1, 64 >> level)
        mip = icon.convert("RGB").resize((side, side), Image.Resampling.LANCZOS).convert("RGBA")
        mip.putalpha(icon.getchannel("A").resize((side, side), Image.Resampling.LANCZOS))
        mips.append(mip)
    raw = build_blp2_paletted(mips, 8)
    proof, decoded = inspect(raw)
    assert all(a.getchannel("A").tobytes() == b.getchannel("A").tobytes() for a, b in zip(mips, decoded))
    decoded[0].save(ROOT / "GraveRot/Grave_Rot_64.png")
    assets.append(candidate(ICON_MEMBER, raw, master=str(MASTER), master_sha256=sha(MASTER.read_bytes())))
    plan = dict(assets=assets, tables=tables, protected=protected, icon_id=ICON_ID, spells=list(SPELL_IDS),
        audited=len(rows), resized=104, mipmap_flag_repaired=1, new_icons=1, runtime_tested=False)
    save(ROOT / "Plan.json", plan)
    print(json.dumps(dict(prepared=True, audited=len(rows), asset_changes=len(assets), dbc_candidates=len(tables))))


def verify_plan(plan, installed=False):
    for asset in plan["assets"]:
        raw = Path(asset["path"]).read_bytes()
        assert sha(raw) == asset["sha256"]
        assert inspect(raw)[0] == asset["validation"]
    for row in plan["tables"]:
        assert publisher.digest(row["path"]) == row["sha256"]
    if installed:
        for label, client in CLIENTS.items():
            with Effective(client) as effective:
                rows = plan["assets"] + [r for r in plan["tables"] if r["kind"] == "client" and r["label"] == label]
                for row in rows:
                    raw, source = effective.read(row["member"])
                    assert sha(raw) == row["sha256"], row["member"]
                for row in [r for r in plan["protected"] if r["label"] == label]:
                    raw, source = effective.read(row["member"])
                    assert sha(raw) == row["sha256"] and source == row["source"]
        for row in [r for r in plan["tables"] if r["kind"] == "server"]:
            assert publisher.digest(row["target"]) == row["sha256"]


def deploy():
    plan = load(ROOT / "Plan.json")
    verify_plan(plan)
    publisher.ROOT = DELIVERY
    publisher.save = lambda name, value: save(DELIVERY / name, value)
    receipts = []
    with lease("client-archive-write"), lease("server-dbc-write"):
        publisher.closed(("WoW", "WarcraftXLHost"))
        for row in plan["tables"]:
            if row["kind"] == "server":
                assert publisher.digest(row["target"]) in (row["before_sha256"], row["sha256"])
        for label, client in CLIENTS.items():
            with Effective(client) as effective:
                for row in plan["assets"] + [r for r in plan["tables"] if r["label"] == label]:
                    raw, source = effective.read(row["member"])
                    assert (sha(raw) if raw is not None else None) in (row["before_sha256"], row["sha256"])
            receipts.append(publisher.publish_archive(label + "_icons", client / "Data/patch-ZB.mpq", plan["assets"]))
            rows = [r for r in plan["tables"] if r["kind"] == "client" and r["label"] == label]
            receipts.append(publisher.publish_archive(label + "_dbc", client / "Data/Patch-I.mpq", rows))
        for row in [r for r in plan["tables"] if r["kind"] == "server"]:
            publisher.install_bytes(row["target"], Path(row["path"]).read_bytes())
        verify_plan(plan, installed=True)
    save(DELIVERY / "Deployment.json", dict(installed=True, archives=receipts, asset_changes_per_client=106,
        server_dbc_files=6, unrelated_archive_blocks_and_dbc_records_preserved=True, runtime_tested=False))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Do not disable validation with -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "verify", "deploy"))
    action = parser.parse_args().action
    if action == "verify":
        verify_plan(load(ROOT / "Plan.json"), installed=(DELIVERY / "Deployment.json").exists())
        print("Icon plan verification passed")
    else:
        {"prepare":prepare, "deploy":deploy}[action]()
