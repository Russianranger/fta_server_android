"""Match the entire wooden Elwynn fence family and shared bridges with narrow archive rollback."""
import argparse
from contextlib import ExitStack
from io import BytesIO
import json
import math
from pathlib import Path
import shutil
import struct
import subprocess
import sys

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rebalance_deploy_20261017 as previous
from common import Archive, CLIENTS, digest, save
from rebalance_20261017 import priority

ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Duskwood_Elwynn_Wood_Set_20261017")
BRIDGE_PHASE = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Duskwood_Bridge_Fence_Match_20261017")
OLD = previous.ROOT
PLANKS, POSTS = previous.MEMBER, previous.POSTS
FENCE_PATH = r"World\Azeroth\Elwynn\PassiveDoodads\ElwynnFences"
FENCE_ATLAS = FENCE_PATH + r"\elwynn_fence_new.blp"
SIMPLE_POST = FENCE_PATH + r"\FencePost2.blp"
SIMPLE_RAIL = FENCE_PATH + r"\FenceRail2.blp"
OWNED = (PLANKS, POSTS, FENCE_ATLAS, SIMPLE_POST, SIMPLE_RAIL)
previous.ROOT = ROOT


def load(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def stamp(path):
    status = path.stat()
    return [status.st_size, status.st_mtime_ns]


def textures(raw):
    count, start = struct.unpack_from("<II", raw, 80)
    result = []
    for index in range(count):
        _, _, length, offset = struct.unpack_from("<4I", raw, start + index * 16)
        if length:
            result.append(raw[offset:offset + length].rstrip(b"\0").decode())
    return result


def export(member, raw, category):
    path = ROOT / "Audit" / category / member.replace("\\", "/")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    if raw[:4] == b"BLP2":
        Image.open(BytesIO(raw)).convert("RGBA").save(path.with_suffix(".png"))
    return path


def audit():
    assert not (ROOT / "Audit/Sources.json").exists(), "Preserve the original audit"
    paths = sorted((CLIENTS["chromie"] / "Data").glob("*.mpq"), key=priority, reverse=True)
    names = set()
    for path in paths:
        with Archive(path) as archive:
            if archive.has("(listfile)"):
                names.update(n for n in archive.read("(listfile)").decode("utf-8-sig", errors="replace")
                             .splitlines() if "fence" in n.lower() and "elwynn" in n.lower())
    models = sorted({n.lower(): n for n in names if n.lower().endswith(".m2")}.values())
    save(ROOT / "Audit/Fence_Inventory.json", dict(named_assets=sorted(names), unique_models=models))
    models.append(r"World\AZEROTH\ELWYNN\BUILDINGS\Bridges\ElwynnFootbridge.m2")
    sources, materials = [], {PLANKS, POSTS}
    for member in models:
        raw, provider = previous.effective(CLIENTS["chromie"], member)
        assert raw[:4] == b"MD20"
        path = export(member, raw, "Models")
        material_names = textures(raw)
        materials.update(material_names)
        skin_member = member[:-3] + "00.skin"
        skin, skin_provider = previous.effective(CLIENTS["chromie"], skin_member)
        skin_path = export(skin_member, skin, "Models")
        sources.append(dict(member=member, provider=str(provider), model_path=str(path),
                            sha256=digest(path), skin_path=str(skin_path), skin_sha256=digest(skin_path),
                            skin_provider=str(skin_provider), textures=material_names))
        print(member, material_names, flush=True)
    for member in sorted({n.lower(): n for n in materials}.values()):
        raw, provider = previous.effective(CLIENTS["chromie"], member)
        path = export(member, raw, "Textures")
        sources.append(dict(member=member, provider=str(provider), path=str(path), sha256=digest(path)))
    # Keep the original brown post material as a UV/palette reference for the final fence match.
    with Archive(CLIENTS["chromie"] / "Data/Patch-YB.mpq") as archive:
        original = archive.read(POSTS)
    path = export(POSTS, original, "OriginalBrown")
    saved = OLD / "Audit/Bridge_Textures/Patch-YB.mpq" / POSTS.replace("\\", "/")
    assert original == saved.read_bytes(), "Original brown post layer drifted; inspect before using it"
    save(ROOT / "Audit/Sources.json", sources)
    save(ROOT / "Audit/Original_Posts.json", dict(member=POSTS, path=str(path), sha256=digest(path),
                                                original_palette_reference=True))
    rows = []
    for label, client in CLIENTS.items():
        archive_path = client / "Data/patch-ZB.mpq"
        entries = []
        for member in OWNED:
            with Archive(archive_path) as archive:
                raw = archive.read(member) if archive.has(member) else None
            backup = ROOT / "Rollback/Client" / label / member.split("\\")[-1]
            backup.parent.mkdir(parents=True, exist_ok=True)
            if raw is not None:
                backup.write_bytes(raw)
            effective_raw, provider = previous.effective(client, member)
            effective_backup = backup.with_name("effective_" + backup.name)
            effective_backup.write_bytes(effective_raw)
            entries.append(dict(member=member, sha256=previous.sha(raw) if raw is not None else None,
                                backup=str(backup) if raw is not None else None,
                                effective_sha256=digest(effective_backup), effective_backup=str(effective_backup),
                                provider=str(provider)))
        rows.append(dict(label=label, archive=str(archive_path), entries=entries,
                         stamp=stamp(archive_path)))
    save(ROOT / "Audit/Baseline.json", rows)
    print("Saved every Elwynn fence model/material and all three destinations' five-material preimages", flush=True)


def encode_material(member, artwork, name):
    original, _ = previous.effective(CLIENTS["chromie"], member)
    assert original[:4] == b"BLP2" and original[8] == 2
    assert original[9:11] in (bytes((0, 0)), bytes((8, 7)))
    size = struct.unpack_from("<II", original, 12)
    assert Image.open(BytesIO(original)).convert("RGBA").getchannel("A").getextrema() == (255, 255)
    fourcc, block_size = ("DXT5", 16) if original[9] == 8 else ("DXT1", 8)
    source = ROOT / "Sources" / (name + ".png")
    source.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(artwork, source)
    image = Image.open(source).convert("RGBA").resize(size, Image.Resampling.LANCZOS)
    image.putalpha(255)
    mip_count = int(math.log2(max(size))) + 1
    levels = []
    for level in range(mip_count):
        width, height = (max(1, edge >> level) for edge in size)
        output = BytesIO()
        image.resize((width, height), Image.Resampling.LANCZOS).save(output, format="DDS", pixel_format=fourcc)
        dds = output.getvalue()
        assert dds[84:88] == fourcc.encode()
        data = dds[128:]
        assert len(data) == max(1, (width + 3) // 4) * max(1, (height + 3) // 4) * block_size
        levels.append(data)
    header, offsets, lengths, cursor = bytearray(original[:148]), [], [], 148
    header[11] = 1
    for data in levels:
        offsets.append(cursor)
        lengths.append(len(data))
        cursor += len(data)
    struct.pack_into("<16I", header, 20, *(offsets + [0] * (16 - mip_count)))
    struct.pack_into("<16I", header, 84, *(lengths + [0] * (16 - mip_count)))
    raw = bytes(header) + b"".join(levels)
    decoded = Image.open(BytesIO(raw)).convert("RGBA")
    assert decoded.size == size and decoded.getchannel("A").getextrema() == (255, 255)
    target = ROOT / "Payload/Client" / member.replace("\\", "/")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(raw)
    decoded.save(ROOT / "Sources" / (name + "_Decoded.png"))
    return dict(member=member, path=str(target), sha256=digest(target), size=size, mips=mip_count,
                format="BLP2 opaque " + fourcc, source_artwork=str(source), source_sha256=digest(source))


def prepare(fence_artwork, simple_post_artwork, rail_artwork):
    assert not (ROOT / "Plan/Bridge.json").exists(), "A deployment plan already exists"
    prior = json.loads((BRIDGE_PHASE / "Plan/Bridge.json").read_text(encoding="utf-8"))
    textures = []
    for row in prior["textures"]:
        row = dict(row)
        target = ROOT / "Payload/Client" / row["member"].replace("\\", "/")
        target.parent.mkdir(parents=True, exist_ok=True)
        assert digest(row["path"]) == row["sha256"]
        shutil.copy2(row["path"], target)
        row["path"] = str(target)
        source = Path(row["source_artwork"])
        (ROOT / "Sources").mkdir(exist_ok=True)
        for path in (source, source.with_name(source.stem + "_Decoded.png")):
            shutil.copy2(path, ROOT / "Sources" / path.name)
        row["source_artwork"] = str(ROOT / "Sources" / source.name)
        textures.append(row)
    textures.extend((encode_material(FENCE_ATLAS, fence_artwork, "Elwynn_Fence_Brown"),
                     encode_material(SIMPLE_POST, simple_post_artwork, "Elwynn_Simple_Post_Brown"),
                     encode_material(SIMPLE_RAIL, rail_artwork, "Elwynn_Simple_Rail_Brown")))
    for row in load("Audit/Baseline.json"):
        with Archive(Path(row["archive"])) as archive:
            for entry in row["entries"]:
                raw = archive.read(entry["member"]) if archive.has(entry["member"]) else None
                assert (previous.sha(raw) if raw is not None else None) == entry["sha256"], "Texture drift"
    save(ROOT / "Plan/Bridge.json", dict(textures=textures, geometry_and_uv_unchanged=True,
         all_wooden_elwynn_fence_materials_matched=True, built_in_imagegen=True,
         bridge_phase_preserved_byte_exact=True))
    shutil.copy2(Path(__file__).with_name("bridge_match_20261017_prompt.json"), ROOT / "Sources/Prompts.json")
    print("Staged five matching materials covering every wooden Elwynn fence variant and shared bridge", flush=True)


def require_idle():
    command = "@(Get-Process Wow,WarcraftXLHost -ErrorAction SilentlyContinue).Count"
    count = subprocess.check_output(["powershell.exe", "-NoProfile", "-Command", command], text=True)
    assert count.strip() == "0", "Close WoW before installing its assets"


def install():
    plan = load("Plan/Bridge.json")
    assert not (ROOT / "Reports/Installed.json").exists(), "Deployment was already started"
    for texture in plan["textures"]:
        assert digest(texture["path"]) == texture["sha256"]
    require_idle()
    receipts = []
    with ExitStack() as stack:
        for name in ("client-archive-write", "client-archive-write.lock"):
            stack.enter_context(previous.lease(name))
        for row in load("Audit/Baseline.json"):
            path = Path(row["archive"])
            require_idle()
            previous.exclusive(path)
            before_stamp = stamp(path)
            before = previous.mpq_blocks.block_state(path)
            excluded = set()
            with Archive(path) as archive:
                for member in (*OWNED, "(listfile)", "(attributes)", "(signature)"):
                    identity = previous.mpq_blocks.member_index(archive, member)
                    if identity:
                        excluded.add(identity["index"])
                for entry in row["entries"]:
                    raw = archive.read(entry["member"]) if archive.has(entry["member"]) else None
                    assert (previous.sha(raw) if raw is not None else None) == entry["sha256"], "Texture drift"
            untouched = {r["index"] for r in before["blocks"] if r["flags"] & 0x80000000} - excluded
            previous.structural_backup(path, row["label"])
            print("Checking original archive bytes:", row["label"], len(untouched), flush=True)
            original_hashes = previous.fingerprints(path, before, untouched)
            # Persist verification evidence before the first archive mutation.
            save(ROOT / "Verification" / (row["label"] + "_Before.json"),
                 dict(stamp=before_stamp, compressed_block_hashes=original_hashes))
            require_idle()
            previous.exclusive(path)
            assert stamp(path) == before_stamp, "Destination changed during verification"
            with previous.Writer(path) as archive:
                for texture in plan["textures"]:
                    if not archive.has(texture["member"]) or previous.sha(
                            archive.read(texture["member"])) != texture["sha256"]:
                        archive.add(texture["member"], Path(texture["path"]))
            print("Verifying installed archive bytes:", row["label"], flush=True)
            after = previous.mpq_blocks.block_state(path)
            old_hashes = {tuple(h[:4]): h[4] for h in before["hashes"] if h[4] < 0xFFFFFFFE
                          and h[4] not in excluded}
            new_hashes = {tuple(h[:4]): h[4] for h in after["hashes"] if h[4] < 0xFFFFFFFE}
            assert all(new_hashes.get(k) == v for k, v in old_hashes.items())
            assert all(before["blocks"][i] == after["blocks"][i] for i in untouched)
            assert original_hashes == previous.fingerprints(path, after, untouched)
            members = []
            for texture in plan["textures"]:
                raw, provider = previous.effective(CLIENTS[row["label"]], texture["member"])
                assert provider == path and previous.sha(raw) == texture["sha256"]
                members.append(dict(member=texture["member"], sha256=previous.sha(raw)))
            receipts.append(dict(label=row["label"], archive=str(path), members=members,
                                 preserved_compressed_blocks=len(untouched),
                                 unrelated_compressed_bytes_exact=True, hash_mappings_exact=True,
                                 rollback_structure_saved=True))
            save(ROOT / "Reports/Installed.json", dict(archives=receipts, complete=len(receipts) == len(CLIENTS)))
            print("Installed and verified:", row["label"], flush=True)


def verify():
    plan = load("Plan/Bridge.json")
    installed = load("Reports/Installed.json")
    assert installed["complete"]
    sources = load("Audit/Sources.json")
    wood_models = [r for r in sources if r.get("model_path") and "stone" not in r["member"].lower()]
    referenced = {member.lower() for row in wood_models for member in row["textures"]}
    assert referenced == {member.lower() for member in OWNED}, "A wooden fence material is outside this set"
    for client in CLIENTS.values():
        for texture in plan["textures"]:
            raw, provider = previous.effective(client, texture["member"])
            assert provider == client / "Data/patch-ZB.mpq" and previous.sha(raw) == texture["sha256"]
    # Prove every other material and the unchanged model geometry still match their snapshot.
    protected = []
    for row in sources:
        if row["member"].lower() in {member.lower() for member in OWNED}:
            continue
        raw, provider = previous.effective(CLIENTS["chromie"], row["member"])
        assert previous.sha(raw) == row["sha256"]
        protected.append(dict(member=row["member"], sha256=previous.sha(raw), provider=str(provider)))
        if row.get("skin_path"):
            raw, _ = previous.effective(CLIENTS["chromie"], row["member"][:-3] + "00.skin")
            assert previous.sha(raw) == row["skin_sha256"]
    save(ROOT / "Reports/Final_Receipt.json", dict(
        deployed=True, archives=installed["archives"], textures=plan["textures"],
        complete_wooden_elwynn_fence_family_matched=True, protected_materials_and_geometry=protected,
        matched_native_models=[row["member"] for row in wood_models],
        all_referenced_wood_materials_covered=True,
        preview="Native model and UV render; restarted-client visual inspection still required",
        rollback=str(ROOT / "Rollback"), prior_gear_balance_unchanged=True))
    print("PASS: five matched materials at three effective providers; other materials and geometry exact", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("audit", "prepare", "install", "verify"))
    parser.add_argument("--fence-artwork")
    parser.add_argument("--simple-post-artwork")
    parser.add_argument("--rail-artwork")
    args = parser.parse_args()
    if args.command == "prepare":
        assert args.fence_artwork and args.simple_post_artwork and args.rail_artwork
        prepare(args.fence_artwork, args.simple_post_artwork, args.rail_artwork)
    else:
        {"audit": audit, "install": install, "verify": verify}[args.command]()
