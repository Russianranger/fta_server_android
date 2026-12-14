"""Isolate lighter Loch Modan pine artwork while preserving native DXT5 alpha and M2 geometry."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import shutil
import struct
import sys

from PIL import Image, ImageStat

sys.path.insert(0, str(Path(__file__).resolve().parent))
import redridge_bridge_private_20261017 as base
from common import Archive, CLIENTS, digest, save

ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\LochModan_Tree_Lightness_20261018")
WOOD = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Duskwood_Wetlands_Private_Wood_20261017")
SHARED = r"world\expansion06\doodads\araknashal\7an_treeleaves_03.blp"
PRIVATE = r"World\Custom\FromTheAshes\LochModanPines\Textures\Pine_Needles_Bark.blp"
MODELS = tuple(r"WORLD\KHAZMODAN\LOCHMODAN\PASSIVEDOODADS\TREES\LOCHMODANTREE" + f"{i:02}.M2"
               for i in (2, 7))
OWNED = (PRIVATE, *MODELS)
base.ROOT, base.OWNED, base.delivery.ROOT = ROOT, OWNED, ROOT


def load(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def patch_tree(raw):
    assert raw[:4] == b"MD20"
    count, offset = struct.unpack_from("<II", raw, 80)
    assert count == 1
    kind, flags, length, start = struct.unpack_from("<4I", raw, offset)
    assert kind == 0 and raw[start:start + length].rstrip(b"\0").decode().lower() == SHARED.lower()
    output = bytearray(raw)
    output.extend(b"\0" * (-len(output) % 16))
    name = PRIVATE.encode("ascii") + b"\0"
    struct.pack_into("<II", output, offset + 8, len(name), len(output))
    output.extend(name)
    masked = bytearray(output[:len(raw)])
    masked[offset + 8:offset + 16] = raw[offset + 8:offset + 16]
    assert masked == raw, "Only texture string length/offset and an appended private name may change"
    assert struct.unpack_from("<II", output, offset) == (kind, flags)
    return bytes(output)


def mip_image(raw, level):
    width, height = struct.unpack_from("<II", raw, 12)
    offset = struct.unpack_from("<I", raw, 20 + 4 * level)[0]
    size = struct.unpack_from("<I", raw, 84 + 4 * level)[0]
    assert offset and size
    header = bytearray(raw[:148])
    struct.pack_into("<II", header, 12, max(1, width >> level), max(1, height >> level))
    # Pillow reads the legacy palette even for DXT textures; pad this diagnostic wrapper for tiny mips.
    struct.pack_into("<16I", header, 20, 1172, *([0] * 15))
    struct.pack_into("<16I", header, 84, size, *([0] * 15))
    return Image.open(BytesIO(bytes(header) + bytes(1024) + raw[offset:offset + size])).convert("RGBA")


def alpha_checks(before, after):
    assert before[:148] == after[:148] and len(before) == len(after)
    checks = []
    for level in range(16):
        offset = struct.unpack_from("<I", before, 20 + 4 * level)[0]
        size = struct.unpack_from("<I", before, 84 + 4 * level)[0]
        if not size:
            continue
        assert size % 16 == 0
        old_alpha = b"".join(before[i:i + 8] for i in range(offset, offset + size, 16))
        new_alpha = b"".join(after[i:i + 8] for i in range(offset, offset + size, 16))
        assert old_alpha == new_alpha, "Compressed native alpha changed"
        old_image, new_image = mip_image(before, level), mip_image(after, level)
        assert old_image.getchannel("A").tobytes() == new_image.getchannel("A").tobytes()
        checks.append(dict(level=level, size=list(old_image.size), alpha_bytes_exact=True,
                           decoded_alpha_exact=True, alpha_sha256=base.delivery.sha(old_alpha)))
    return checks


def encode(artwork):
    row = next(row for row in load("Audit/Textures.json") if row["member"].lower() == SHARED.lower())
    original = Path(row["path"]).read_bytes()
    assert original[:4] == b"BLP2" and original[8:12] == bytes((2, 8, 7, 1))
    source = ROOT / "Sources/Pine_Light.png"
    source.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(artwork, source)
    # RGB is resized separately; every original compressed alpha block remains untouched.
    image = Image.open(source).convert("RGB")
    output = bytearray(original)
    for level in range(16):
        offset = struct.unpack_from("<I", original, 20 + 4 * level)[0]
        size = struct.unpack_from("<I", original, 84 + 4 * level)[0]
        if not size:
            continue
        target_size = mip_image(original, level).size
        rgb = image.resize(target_size, Image.Resampling.LANCZOS).convert("RGBA")
        dds = BytesIO()
        rgb.save(dds, format="DDS", pixel_format="DXT1")
        data = dds.getvalue()
        assert data[:4] == b"DDS " and data[84:88] == b"DXT1"
        color = data[128:]
        assert len(color) * 2 == size
        for block in range(size // 16):
            output[offset + 16 * block + 8:offset + 16 * block + 16] = color[8 * block:8 * block + 8]
    final = bytes(output)
    checks = alpha_checks(original, final)
    decoded = mip_image(final, 0)
    decoded.save(ROOT / "Sources/Pine_Light_Decoded.png")
    original_image = mip_image(original, 0)
    mask = original_image.getchannel("A").point(lambda value: 255 if value >= 128 else 0)
    means = {name: ImageStat.Stat(value.convert("RGB"), mask).mean
             for name, value in (("before", original_image), ("after", decoded))}
    save(ROOT / "Verification/Texture_Alpha_and_Palette.json", dict(
        header_and_layout_exact=True, all_native_alpha_exact=True, mips=checks, visible_RGB_means=means,
        original_shared_sha256=base.delivery.sha(original), private_sha256=base.delivery.sha(final)))
    path = ROOT / "Payload/Client" / PRIVATE.replace("\\", "/")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(final)
    return dict(member=PRIVATE, path=str(path), sha256=digest(path), source_artwork=str(source),
                source_sha256=digest(source), size=list(decoded.size), mips=len(checks),
                format="BLP2 DXT5; original compressed alpha/header/layout exact")


def prepare(artwork):
    assert not (ROOT / "Plan/Deployment.json").exists(), "Preserve the original plan"
    asset = encode(Path(artwork))
    models = load("Audit/Models.json")
    textures = load("Audit/Textures.json")
    wood = json.loads((WOOD / "Plan/Deployment.json").read_text(encoding="utf-8"))
    protected = {row["member"] for row in models if row["member"] not in MODELS}
    protected.update(skin["member"] for row in models for skin in row["skins"])
    protected.update(row["member"] for row in textures)
    protected.update(row["adt"] for row in load("Audit/Tree_Placements.json"))
    protected.update(row["member"] for archive in wood["archives"] for row in archive["protected"])
    protected.update(row["member"] for archive in wood["archives"] for row in archive["members"])
    archives = []
    for label, client in CLIENTS.items():
        snapshots = []
        for member in sorted(protected):
            raw, provider = base.delivery.effective(client, member)
            snapshots.append(dict(member=member, provider=str(provider), sha256=base.delivery.sha(raw)))
        try:
            base.delivery.effective(client, PRIVATE)
        except FileNotFoundError:
            pass
        else:
            raise AssertionError("New private atlas already exists")
        members = [dict(asset)]
        for member in MODELS:
            raw, provider = base.delivery.effective(client, member)
            backup = ROOT / "Rollback/Client" / label / (member.split("\\")[-1] + ".effective")
            backup.parent.mkdir(parents=True, exist_ok=True)
            backup.write_bytes(raw)
            path = ROOT / "Staged" / label / member.replace("\\", "/")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(patch_tree(raw))
            members.append(dict(member=member, path=str(path), sha256=digest(path),
                                effective_backup=str(backup), before_provider=str(provider)))
        target = client / "Data/patch-ZB.mpq"
        with Archive(target) as archive:
            for member in members:
                raw = archive.read(member["member"]) if archive.has(member["member"]) else None
                member["before_sha256"] = base.delivery.sha(raw) if raw is not None else None
                if raw is not None:
                    path = ROOT / "Rollback/Client" / label / member["member"].split("\\")[-1]
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(raw)
                    member["patch_ZB_backup"] = str(path)
        shared, _ = base.delivery.effective(client, SHARED)
        expected = next(row for row in textures if row["member"].lower() == SHARED.lower())["sha256"]
        assert base.delivery.sha(shared) == expected, "Native atlas differs between destinations"
        archives.append(dict(label=label, archive=str(target), members=members, protected=snapshots))
        print("Prepared private pine references and protected assets:", label, len(snapshots), flush=True)
    save(ROOT / "Plan/Deployment.json", dict(archives=archives, private_textures=[asset], models=list(MODELS),
         original_shared_atlas=SHARED, alpha_header_and_layout_exact=True,
         geometry_skins_UVs_collision_animation_materials_unchanged=True))
    shutil.copy2(Path(__file__).with_name("lochmodan_tree_lightness_20261018_prompt.json"),
                 ROOT / "Sources/Prompts.json")


def verify():
    plan, installed = load("Plan/Deployment.json"), load("Reports/Installed.json")
    assert installed["complete"]
    protected = []
    for row in plan["archives"]:
        client = CLIENTS[row["label"]]
        original, _ = base.delivery.effective(client, SHARED)
        for member in row["members"]:
            raw, provider = base.delivery.effective(client, member["member"])
            assert provider.resolve() == Path(row["archive"]).resolve()
            assert base.delivery.sha(raw) == member["sha256"]
            if member["member"] == PRIVATE:
                alpha_checks(original, raw)
            else:
                assert raw == patch_tree(Path(member["effective_backup"]).read_bytes())
        for member in row["protected"]:
            raw, provider = base.delivery.effective(client, member["member"])
            assert base.delivery.sha(raw) == member["sha256"]
            assert provider.resolve() == Path(member["provider"]).resolve()
        protected.append(dict(label=row["label"], exact_protected_assets=len(row["protected"])))
    save(ROOT / "Reports/Final_Receipt.json", dict(deployed=True, private_textures=plan["private_textures"],
         models=list(MODELS), archives=installed["archives"], original_shared_atlas=SHARED,
         unchanged_protected_assets=protected, original_DXT5_alpha_all_mips_exact=True,
         geometry_skins_UVs_collision_animation_materials_unchanged=True,
         rollback=str(ROOT / "Rollback"), rendered_in_game_verified=False,
         remaining_check="Fresh WoW launch: Loch Modan pine trees near Lina's saved location."))
    print("PASS: isolated lighter pines in three clients; native alpha and protected assets exact", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("prepare", "install", "verify"))
    parser.add_argument("--artwork")
    args = parser.parse_args()
    if args.command == "prepare":
        assert args.artwork
        prepare(args.artwork)
    elif args.command == "install":
        base.install()
    else:
        verify()
