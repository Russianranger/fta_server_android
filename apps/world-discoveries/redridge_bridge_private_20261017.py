"""Trace and isolate the Duskwood to Redridge bridge materials without changing shared textures."""
import argparse
from contextlib import ExitStack
from io import BytesIO
import json
import math
from pathlib import Path
import struct
import subprocess
import sys

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rebalance_deploy_20261017 as delivery
from common import Archive, CLIENTS, digest, query, save

ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Duskwood_Redridge_Bridge_Private_20261017")
BROWN = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Duskwood_Elwynn_Wood_Set_20261017")
PRIVATE = r"World\Custom\FromTheAshes\DuskwoodRedridgeBridge\Textures"
MODEL = r"WORLD\WMO\KHAZMODAN\COLLIDABLEDOODADS\WETLANDSFOOTBRIDGE\WETLANDSFOOTBRIDGE01.WMO"
POSTS = r"WORLD\AZEROTH\DUSKWOOD\PASSIVEDOODADS\FENCE\WESTFALLFENCE.BLP"
PLANKS = r"DUNGEONS\TEXTURES\WOOD\WETLANDSPLANK01.BLP"
REMAP = {POSTS.lower(): PRIVATE + r"\Post_Wood.blp", PLANKS.lower(): PRIVATE + r"\Bridge_Planks.blp"}
OWNED = (MODEL, *REMAP.values())
delivery.ROOT = ROOT


def load(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def stamp(path):
    value = path.stat()
    return [value.st_size, value.st_mtime_ns]


def chunks(raw):
    offset = 0
    result = []
    while offset < len(raw):
        tag, size = struct.unpack_from("<4sI", raw, offset)
        assert offset + 8 + size <= len(raw)
        result.append((tag[::-1].decode("ascii"), offset, raw[offset + 8:offset + 8 + size]))
        offset += size + 8
    assert offset == len(raw)
    return result


def export(member, raw, category):
    path = ROOT / "Audit" / category / member.replace("\\", "/")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    if raw[:4] in (b"BLP2", b"BLP1"):
        Image.open(BytesIO(raw)).convert("RGBA").save(path.with_suffix(".png"))
    return path


def audit():
    assert not (ROOT / "Audit/Models.json").exists(), "Preserve the original snapshot"
    character = query("SELECT name,map,zone,position_x,position_y,position_z,online "
                      "FROM acore_characters.characters WHERE name='Lina'")[0]
    save(ROOT / "Audit/Character_Position.json", character)
    x, y = float(character["position_x"]), float(character["position_y"])
    tile_x, tile_y = int(32 - y / (1600 / 3)), int(32 - x / (1600 / 3))
    placements = []
    for tx in range(tile_x - 1, tile_x + 2):
        for ty in range(tile_y - 1, tile_y + 2):
            member = f"World\\Maps\\Azeroth\\Azeroth_{tx}_{ty}.adt"
            try:
                raw, provider = delivery.effective(CLIENTS["chromie"], member)
            except FileNotFoundError:
                continue
            table = {tag: data for tag, _, data in chunks(raw)}
            if "MWMO" not in table or "MODF" not in table:
                continue
            names = table["MWMO"]
            ids = struct.unpack("<" + "I" * (len(table["MWID"]) // 4), table["MWID"])
            definitions = table["MODF"]
            assert len(definitions) % 64 == 0
            for offset in range(0, len(definitions), 64):
                row = struct.unpack_from("<II3f3f6f4H", definitions, offset)
                name_offset = ids[row[0]]
                name = names[name_offset:names.index(0, name_offset)].decode()
                if "bridge" not in name.lower():
                    continue
                wx, wy, wz = 17066.6666667 - row[4], 17066.6666667 - row[2], row[3]
                placements.append(dict(adt=member, provider=str(provider), model=name, uid=row[1],
                                       world_position=[wx, wy, wz], distance=math.hypot(wx - x, wy - y)))
    placements.sort(key=lambda row: row["distance"])
    save(ROOT / "Audit/Bridge_Placements.json", placements)
    for row in placements[:12]:
        print(json.dumps(row), flush=True)
    members = {row["model"] for row in placements}
    for region, folder, name in (("Elwynn", "FootBridge", "ElwynnFootbridge"),
                                 ("Elwynn", "WideBridge", "ElwynnWideBridge"),
                                 ("Redridge", "RedRidgeFootbridge", "RedRidgeFootbridge")):
        members.add("\\".join(("World", "wmo", "Azeroth", "Collidable Doodads", region, folder, name + ".wmo")))
    models, materials = [], set()
    for member in sorted(members):
        raw, provider = delivery.effective(CLIENTS["chromie"], member)
        sections = {tag: data for tag, _, data in chunks(raw)}
        names = [name.decode() for name in sections["MOTX"].split(b"\0") if name]
        path = export(member, raw, "Models")
        group_count = struct.unpack_from("<I", sections["MOHD"], 4)[0]
        groups = []
        for index in range(group_count):
            group_member = member[:-4] + f"_{index:03}.wmo"
            group_raw, group_provider = delivery.effective(CLIENTS["chromie"], group_member)
            group_path = export(group_member, group_raw, "Models")
            groups.append(dict(member=group_member, provider=str(group_provider), path=str(group_path),
                               sha256=digest(group_path)))
        models.append(dict(member=member, provider=str(provider), path=str(path), sha256=digest(path),
                           textures=names, groups=groups))
        materials.update(names)
        print(member, names, flush=True)
    save(ROOT / "Audit/Models.json", models)
    textures = []
    for member in sorted(materials):
        raw, provider = delivery.effective(CLIENTS["chromie"], member)
        path = export(member, raw, "Textures")
        textures.append(dict(member=member, provider=str(provider), path=str(path), sha256=digest(path)))
    save(ROOT / "Audit/Textures.json", textures)


def isolate(raw):
    sections = {tag: data for tag, _, data in chunks(raw)}
    strings = bytearray(sections["MOTX"])
    private_offsets = {}
    for member in REMAP.values():
        private_offsets[member] = len(strings)
        strings.extend(member.encode("ascii") + b"\0")
    while len(strings) % 4:
        strings.append(0)
    materials = bytearray(sections["MOMT"])
    assert len(materials) % 64 == 0
    referenced = set()
    for offset in range(0, len(materials), 64):
        shader, texture = struct.unpack_from("<I", materials, offset + 4)[0], struct.unpack_from(
            "<I", materials, offset + 12)[0]
        assert shader == 0, "This repair supports the audited single-texture materials only"
        name = sections["MOTX"][texture:sections["MOTX"].index(0, texture)].decode()
        target = REMAP[name.lower()]
        struct.pack_into("<I", materials, offset + 12, private_offsets[target])
        referenced.add(name.lower())
    assert referenced == set(REMAP)
    masked = bytearray(materials)
    for offset in range(0, len(materials), 64):
        masked[offset + 12:offset + 16] = sections["MOMT"][offset + 12:offset + 16]
    assert masked == sections["MOMT"], "A non-texture material property changed"
    result = []
    for tag, _, data in chunks(raw):
        payload = bytes(strings) if tag == "MOTX" else bytes(materials) if tag == "MOMT" else data
        result.append(tag[::-1].encode("ascii") + struct.pack("<I", len(payload)) + payload)
    output = b"".join(result)
    revised = {tag: data for tag, _, data in chunks(output)}
    assert all(revised[tag] == data for tag, data in sections.items() if tag not in ("MOTX", "MOMT"))
    assert revised["MOTX"].startswith(sections["MOTX"])
    return output


def prepare(posts_artwork, planks_artwork):
    assert not (ROOT / "Plan/Deployment.json").exists(), "A plan already exists"
    assets = []
    for member, artwork, name, size in ((POSTS, posts_artwork, "Private_Posts", (256, 1024)),
                                        (PLANKS, planks_artwork, "Private_Planks", (1024, 512))):
        row = delivery.encode_texture(member, Path(artwork), name, size)
        target = ROOT / "Payload/Client" / REMAP[member.lower()].replace("\\", "/")
        target.parent.mkdir(parents=True, exist_ok=True)
        Path(row["path"]).replace(target)
        row.update(member=REMAP[member.lower()], path=str(target), diffuse_source_member=member)
        assets.append(row)
    target_model = next(row for row in load("Audit/Models.json") if row["member"].lower() == MODEL.lower())
    brown = json.loads((BROWN / "Plan/Bridge.json").read_text(encoding="utf-8"))
    protected_names = {row["member"] for row in brown["textures"]} | {POSTS, PLANKS}
    protected_names.update(row["member"] for row in target_model["groups"])
    protected_names.update(row["member"] for row in load("Audit/Models.json")
                           if row["member"].lower() != MODEL.lower())
    archives = []
    for label, client in CLIENTS.items():
        archive_path = client / "Data/patch-ZB.mpq"
        protected = []
        for member in sorted(protected_names):
            raw, provider = delivery.effective(client, member)
            protected.append(dict(member=member, sha256=delivery.sha(raw), provider=str(provider)))
        before, provider = delivery.effective(client, MODEL)
        backup = ROOT / "Rollback/Client" / label / "WetlandsFootbridge01_effective.wmo"
        backup.parent.mkdir(parents=True, exist_ok=True)
        backup.write_bytes(before)
        rewritten = isolate(before)
        staged = ROOT / "Staged" / label / "WetlandsFootbridge01.wmo"
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(rewritten)
        members = [dict(member=MODEL, path=str(staged), sha256=digest(staged),
                        effective_backup=str(backup), before_provider=str(provider))] + [dict(row) for row in assets]
        with Archive(archive_path) as archive:
            for row in members:
                raw = archive.read(row["member"]) if archive.has(row["member"]) else None
                row["before_sha256"] = delivery.sha(raw) if raw is not None else None
                if raw is not None:
                    saved = backup.with_name(row["member"].split("\\")[-1] + ".patch-ZB_preimage")
                    saved.write_bytes(raw)
                    row["patch_ZB_backup"] = str(saved)
        for row in members[1:]:
            try:
                delivery.effective(client, row["member"])
            except FileNotFoundError:
                pass
            else:
                raise AssertionError("Private texture path already exists: " + row["member"])
        archives.append(dict(label=label, archive=str(archive_path), members=members, protected=protected,
                             stamp=stamp(archive_path)))
    save(ROOT / "Plan/Deployment.json", dict(archives=archives, private_textures=assets,
         model=MODEL, material_reference_only=True, geometry_UV_collision_unchanged=True,
         shared_textures_unchanged=True, map_placements_unchanged=True, built_in_imagegen=True))
    print("Prepared private textures and per-client material-reference patches; shared assets snapshotted", flush=True)


def require_idle():
    command = "@(Get-Process Wow,WarcraftXLHost -ErrorAction SilentlyContinue).Count"
    count = subprocess.check_output(["powershell.exe", "-NoProfile", "-Command", command], text=True)
    assert count.strip() == "0", "Close WoW before installing client assets"


def install():
    plan = load("Plan/Deployment.json")
    assert not (ROOT / "Reports/Installed.json").exists(), "Deployment already started"
    require_idle()
    receipts = []
    with ExitStack() as stack:
        for name in ("client-archive-write", "client-archive-write.lock"):
            stack.enter_context(delivery.lease(name))
        for row in plan["archives"]:
            path = Path(row["archive"])
            require_idle()
            delivery.exclusive(path)
            current_stamp = stamp(path)
            before = delivery.mpq_blocks.block_state(path)
            excluded = set()
            with Archive(path) as archive:
                for member in (*OWNED, "(listfile)", "(attributes)", "(signature)"):
                    identity = delivery.mpq_blocks.member_index(archive, member)
                    if identity:
                        excluded.add(identity["index"])
                for member in row["members"]:
                    assert digest(member["path"]) == member["sha256"]
                    raw = archive.read(member["member"]) if archive.has(member["member"]) else None
                    assert (delivery.sha(raw) if raw is not None else None) == member["before_sha256"]
            live = {r["index"] for r in before["blocks"] if r["flags"] & 0x80000000} - excluded
            delivery.structural_backup(path, row["label"])
            print("Checking original archive bytes:", row["label"], len(live), flush=True)
            hashes = delivery.fingerprints(path, before, live)
            save(ROOT / "Verification" / (row["label"] + "_Before.json"),
                 dict(stamp=current_stamp, compressed_block_hashes=hashes))
            require_idle()
            delivery.exclusive(path)
            assert stamp(path) == current_stamp, "Archive changed during verification"
            with delivery.Writer(path) as archive:
                for member in row["members"]:
                    archive.add(member["member"], Path(member["path"]))
            print("Verifying installed archive:", row["label"], flush=True)
            after = delivery.mpq_blocks.block_state(path)
            old_mappings = {tuple(h[:4]): h[4] for h in before["hashes"] if h[4] < 0xFFFFFFFE
                            and h[4] not in excluded}
            new_mappings = {tuple(h[:4]): h[4] for h in after["hashes"] if h[4] < 0xFFFFFFFE}
            assert all(new_mappings.get(key) == value for key, value in old_mappings.items())
            assert all(before["blocks"][i] == after["blocks"][i] for i in live)
            assert hashes == delivery.fingerprints(path, after, live), "Unrelated archive bytes changed"
            for member in row["members"]:
                raw, provider = delivery.effective(CLIENTS[row["label"]], member["member"])
                assert provider == path and delivery.sha(raw) == member["sha256"]
            receipts.append(dict(label=row["label"], archive=str(path), preserved_compressed_blocks=len(live),
                                 unrelated_compressed_bytes_exact=True, hash_mappings_exact=True,
                                 owned_members=[dict(member=m["member"], sha256=m["sha256"])
                                                for m in row["members"]]))
            save(ROOT / "Reports/Installed.json", dict(archives=receipts, complete=len(receipts) == len(CLIENTS)))
            print("Installed and verified:", row["label"], flush=True)


def verify():
    plan, installed = load("Plan/Deployment.json"), load("Reports/Installed.json")
    assert installed["complete"]
    preserved = []
    for row in plan["archives"]:
        client = CLIENTS[row["label"]]
        for member in row["members"]:
            raw, provider = delivery.effective(client, member["member"])
            assert provider == Path(row["archive"]) and delivery.sha(raw) == member["sha256"]
            if member["member"] == MODEL:
                assert raw == isolate(Path(member["effective_backup"]).read_bytes())
        for member in row["protected"]:
            raw, provider = delivery.effective(client, member["member"])
            assert delivery.sha(raw) == member["sha256"] and provider == Path(member["provider"])
        preserved.append(dict(label=row["label"], exact_protected_assets=len(row["protected"])))
    save(ROOT / "Reports/Final_Receipt.json", dict(deployed=True, model=MODEL,
         private_textures=plan["private_textures"], archives=installed["archives"],
         original_shared_textures_and_other_models_exact=preserved,
         only_material_reference_fields_changed=True, geometry_UV_collision_placement_unchanged=True,
         rollback=str(ROOT / "Rollback"), rendered_in_game_verified=False,
         remaining_check="Fresh WoW launch and inspect the Duskwood bridge toward Redridge."))
    print("PASS: private paths active in three clients; shared materials and other models exact", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("audit", "prepare", "install", "verify"))
    parser.add_argument("--posts-artwork")
    parser.add_argument("--planks-artwork")
    args = parser.parse_args()
    if args.command == "prepare":
        assert args.posts_artwork and args.planks_artwork
        prepare(args.posts_artwork, args.planks_artwork)
    else:
        {"audit": audit, "install": install, "verify": verify}[args.command]()
