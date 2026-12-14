"""Correct private bridge hues and isolate darker Wetlands log-fence textures."""
import argparse
from pathlib import Path
import json
import shutil
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import redridge_bridge_private_20261017 as base
from common import Archive, CLIENTS, digest, save

ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Duskwood_Wetlands_Private_Wood_20261017")
BRIDGE_PHASE = base.ROOT
FENCE_SHARED = r"World\KhazModan\LochModan\PassiveDoodads\Fences\LochModanStone_256.blp"
FENCE_PRIVATE = r"World\Custom\FromTheAshes\WetlandsLogFences\Textures\Dark_Log_Wood.blp"
FENCE_MODELS = tuple(r"WORLD\KHAZMODAN\LOCHMODAN\PASSIVEDOODADS\FENCES\LOCHMODANWOODFENCE"
                     + f"{index:02}.M2" for index in range(1, 5))
BRIDGE_TEXTURES = tuple(base.REMAP.values())
OWNED = (*BRIDGE_TEXTURES, FENCE_PRIVATE, *FENCE_MODELS)
base.ROOT, base.OWNED, base.delivery.ROOT = ROOT, OWNED, ROOT


def load(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def patch_fence(raw):
    assert raw[:4] == b"MD20"
    count, offset = struct.unpack_from("<II", raw, 80)
    assert count == 1, "The audited fence family uses one shared atlas"
    kind, flags, length, start = struct.unpack_from("<4I", raw, offset)
    assert kind == 0 and length and raw[start:start + length].rstrip(b"\0").decode().lower() == FENCE_SHARED.lower()
    output = bytearray(raw)
    output.extend(b"\0" * (-len(output) % 16))
    texture_offset = len(output)
    name = FENCE_PRIVATE.encode("ascii") + b"\0"
    output.extend(name)
    struct.pack_into("<II", output, offset + 8, len(name), texture_offset)
    masked = bytearray(output[:len(raw)])
    masked[offset + 8:offset + 16] = raw[offset + 8:offset + 16]
    assert masked == raw, "Only the texture string length and offset may change"
    assert struct.unpack_from("<II", output, offset) == (kind, flags)
    return bytes(output)


def prepare(posts, planks, fence):
    assert not (ROOT / "Plan/Deployment.json").exists(), "Preserve the original plan"
    assets = []
    for member, artwork, name, size in ((BRIDGE_TEXTURES[0], posts, "Bridge_Posts_Neutral", (256, 1024)),
                                        (BRIDGE_TEXTURES[1], planks, "Bridge_Planks_Neutral", (1024, 512)),
                                        (FENCE_SHARED, fence, "Log_Fence_Dark", (1024, 1024))):
        row = base.delivery.encode_texture(member, Path(artwork), name, size)
        if member == FENCE_SHARED:
            target = ROOT / "Payload/Client" / FENCE_PRIVATE.replace("\\", "/")
            target.parent.mkdir(parents=True, exist_ok=True)
            Path(row["path"]).replace(target)
            row.update(member=FENCE_PRIVATE, path=str(target), original_shared_atlas=FENCE_SHARED)
        assets.append(row)
    old_plan = json.loads((BRIDGE_PHASE / "Plan/Deployment.json").read_text(encoding="utf-8"))
    fence_sources = load("Audit/Fence_Models.json")
    archives = []
    for label, client in CLIENTS.items():
        old = next(row for row in old_plan["archives"] if row["label"] == label)
        protected_names = {row["member"] for row in old["protected"]} | {base.MODEL, FENCE_SHARED}
        protected_names.update(row["skin_member"] for row in fence_sources)
        protected = []
        for member in sorted(protected_names):
            raw, provider = base.delivery.effective(client, member)
            protected.append(dict(member=member, sha256=base.delivery.sha(raw), provider=str(provider)))
        members = [dict(row) for row in assets]
        for member in FENCE_MODELS:
            raw, provider = base.delivery.effective(client, member)
            backup = ROOT / "Rollback/Client" / label / (member.split("\\")[-1] + ".effective")
            backup.parent.mkdir(parents=True, exist_ok=True)
            backup.write_bytes(raw)
            staged = ROOT / "Staged" / label / member.replace("\\", "/")
            staged.parent.mkdir(parents=True, exist_ok=True)
            staged.write_bytes(patch_fence(raw))
            members.append(dict(member=member, path=str(staged), sha256=digest(staged),
                                effective_backup=str(backup), before_provider=str(provider)))
        target = client / "Data/patch-ZB.mpq"
        with Archive(target) as archive:
            for row in members:
                before = archive.read(row["member"]) if archive.has(row["member"]) else None
                row["before_sha256"] = base.delivery.sha(before) if before is not None else None
                if before is not None:
                    backup = ROOT / "Rollback/Client" / label / row["member"].split("\\")[-1]
                    backup.parent.mkdir(parents=True, exist_ok=True)
                    backup.write_bytes(before)
                    row["patch_ZB_backup"] = str(backup)
        try:
            base.delivery.effective(client, FENCE_PRIVATE)
        except FileNotFoundError:
            pass
        else:
            raise AssertionError("The new private fence path already exists")
        archives.append(dict(label=label, archive=str(target), members=members, protected=protected,
                             stamp=base.stamp(target)))
    save(ROOT / "Plan/Deployment.json", dict(archives=archives, private_textures=assets,
         preview_source_root=str(BRIDGE_PHASE), preview_model_path=old_plan["archives"][0]["members"][0]["path"],
         bridge_palette_only=True, bridge_material_flags_colors_and_geometry_unchanged=True,
         fence_texture_reference_only=True, fence_models=list(FENCE_MODELS),
         model_geometry_skin_UV_collision_unchanged=True, shared_atlas_unchanged=True))
    prompts = Path(__file__).with_name("private_wood_correction_20261017_prompt.json")
    shutil.copy2(prompts, ROOT / "Sources/Prompts.json")
    print("Prepared bridge palette correction and four isolated log-fence variants in three clients", flush=True)


def verify():
    base.verify()
    plan = load("Plan/Deployment.json")
    for row in plan["archives"]:
        for member in row["members"]:
            if member["member"] in FENCE_MODELS:
                actual, _ = base.delivery.effective(CLIENTS[row["label"]], member["member"])
                assert actual == patch_fence(Path(member["effective_backup"]).read_bytes())
    receipt = load("Reports/Final_Receipt.json")
    receipt.pop("only_material_reference_fields_changed", None)
    receipt["bridge_model"] = receipt.pop("model")
    receipt.update(bridge_private_palette_only=True, bridge_material_and_geometry_unchanged=True,
                   fence_models=list(FENCE_MODELS), fence_texture_reference_only=True,
                   fence_private_texture=FENCE_PRIVATE, fence_shared_atlas_unchanged=True,
                   fence_geometry_skins_UVs_unchanged=True,
                   remaining_check="Fresh WoW launch: Duskwood bridge color and Wetlands log-fence family.")
    save(ROOT / "Reports/Final_Receipt.json", receipt)
    print("PASS: private bridge colors; four log fences isolated; shared atlas, geometry, skins and UVs exact",
          flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("prepare", "install", "verify"))
    parser.add_argument("--posts")
    parser.add_argument("--planks")
    parser.add_argument("--fence")
    args = parser.parse_args()
    if args.command == "prepare":
        assert args.posts and args.planks and args.fence
        prepare(args.posts, args.planks, args.fence)
    elif args.command == "install":
        base.install()
    else:
        verify()
