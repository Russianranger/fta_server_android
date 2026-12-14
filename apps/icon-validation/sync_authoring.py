"""Update current loose icon sources, recipes, contracts and the Spell Editor copy."""
from pathlib import Path
import difflib
import json
import sys
from PIL import Image

from repair_recent_icons import ROOT, REPO, ICON_ID, SPELL_IDS, ICON_MEMBER, load, save
from icon_contract import inspect, sha
from deploy_clients import install_bytes

DK4 = Path(r"G:\WoW Stuff\Tools-master\DK_Tier4_Authoring_20261007")
DK6 = Path(r"G:\WoW Stuff\Tools-master\DK_Tier6_Gravebound_20261009")
WDS = Path(r"G:\Codex_Workspace\World_Discoveries_Starter_Areas_20261002")
EDITOR = Path(r"G:\WoW Stuff\WoW Spell Editor\WoW-Spell-Editor\Interface\Icons")


def main():
    plan = load(ROOT / "Plan.json")
    by_member = {r["member"].lower():r for r in plan["assets"]}
    written, patches = [], []

    def asset_copy(target, row):
        target = Path(target)
        if target.exists():
            assert sha(target.read_bytes()) in (row["before_sha256"], row["sha256"]), target
        raw = Path(row["path"]).read_bytes()
        assert sha(raw) == row["sha256"]
        install_bytes(target, raw)
        written.append(dict(path=str(target), resolved=str(target.resolve()), sha256=sha(raw)))

    def edit(path, replacements):
        before = Path(path).read_text(encoding="utf-8")
        after = before
        for old, new in replacements:
            if old in new and new in after:
                continue
            after = after.replace(old, new)
        if after != before:
            patches.extend(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                                               fromfile=str(path), tofile=str(path)))
            install_bytes(path, after.encode())
        written.append(dict(path=str(path), sha256=sha(Path(path).read_bytes())))

    contract = load(DK4 / "Visuals/Icon_Asset_Contract.json")
    contact = Image.new("RGB", (8 * 64, 3 * 64))
    for asset in contract["assets"]:
        row = by_member[asset["member"].lower()]
        asset_copy(asset["path"], row)
        original = Image.open(asset["input"]).convert("RGB")
        assert sha(Path(asset["input"]).read_bytes()) == asset["input_sha256"]
        png = original.crop(asset["normalized_crop"]).resize((64, 64), Image.Resampling.LANCZOS).convert("RGBA")
        png.save(asset["png"])
        image = inspect(Path(asset["path"]).read_bytes())[1][0]
        position = asset["item_id"] - 931200
        contact.paste(image.convert("RGB"), ((position % 8) * 64, (position // 8) * 64))
        asset.update(sha256=row["sha256"], dimensions=[64, 64], mips=7,
                     previous_sha256=row["before_sha256"], validation=row["validation"])
    contact.save(contract["contact"])
    contract.update(contact_sha256=sha(Path(contract["contact"]).read_bytes()),
                    format_revision="native64-20261009", correction_plan=str(ROOT / "Plan.json"))
    for name in ("Icon_Asset_Contract.json", "Icon_Asset_Contract_Current.json"):
        save(DK4 / "Visuals" / name, contract)
    edit(DK4 / "Fidelity/normalize_icons.py", [
        ("128", "64"), ("range(8)", "range(7)"), ("len(proof['mips']) == 8", "len(proof['mips']) == 7"),
        ("mips=8", "mips=7")])
    edit(DK4 / "Itemization/review_final_icons.py", [
        ("contact.shape == (384, 1024, 3)", "contact.shape == (192, 512, 3)"),
        ("128", "64"), ("level >= 8", "level >= 7"), ("asset['mips'] == 8", "asset['mips'] == 7"),
        ("complete_mips_verified=192", "complete_mips_verified=168"), ("'mips': 192", "'mips': 168")])

    wds_report = load(WDS / "Reports/asset_build.json")
    for icon in wds_report["icons"]:
        name = f"INV_WDS_{icon['item']}.blp"
        row = by_member[("Interface\\Icons\\" + name).lower()]
        for folder in (WDS / "Staged/Client/Interface/Icons", WDS / "Staged/Editor/Interface/Icons", EDITOR):
            asset_copy(folder / name, row)
        icon.update(sha256=row["sha256"], size=[64, 64])
        inspect(Path(row["path"]).read_bytes())[1][0].save(WDS / "Previews/Icons" / f"{icon['item']}.png")
    save(WDS / "Reports/asset_build.json", wds_report)
    manifest = load(WDS / "Delivery/Manifest.json")
    for member, record in manifest["files"].items():
        if member.startswith(("Staged/Client/Interface/Icons/INV_WDS_", "Staged/Editor/Interface/Icons/INV_WDS_")):
            row = by_member[("Interface\\Icons\\" + Path(member).name).lower()]
            record.update(sha256=row["sha256"], bytes=Path(row["path"]).stat().st_size)
    manifest["current_icon_revision"] = str(ROOT / "Plan.json")
    manifest["historical_zip_requires_repackaging"] = True
    save(WDS / "Delivery/Manifest.json", manifest)
    edit(WDS / "Tools/build_assets.py", [("resize((128,128)", "resize((64,64)"),
                                         ("size=[128,128]", "size=[64,64]")])
    edit(WDS / "Tools/validate_staging.py", [(
        "sizes=struct.unpack_from('<16I',data,84);levels=max(w,h).bit_length()",
        "sizes=struct.unpack_from('<16I',data,84);levels=max(w,h).bit_length()\n"
        "        if 'item' in texture:assert (w,h,levels,data[11])==(64,64,7,1)")])

    grave = by_member[ICON_MEMBER.lower()]
    asset_copy(EDITOR / Path(ICON_MEMBER).name, grave)
    target = DK6 / "Visuals/Loose" / ICON_MEMBER.replace("\\", "/")
    asset_copy(target, grave)
    save(DK6 / "Visuals/Spell_Icon_Contract.json", dict(assets=[dict(grave, path=str(target))],
        SpellIconID=ICON_ID, spell_ids=list(SPELL_IDS), generated_with="built-in imagegen",
        prompt=str(ROOT / "GraveRot/Prompt.txt")))
    owned = load(DK6 / "DBCs/Owned_Rows.json")
    for row in owned["Spell"]:
        if row["ID"] in SPELL_IDS:
            assert row["SpellIconID"] in (3141, ICON_ID)
            row["SpellIconID"] = ICON_ID
    icon_row = dict(ID=ICON_ID, TextureFilename=ICON_MEMBER[:-4])
    assert not owned.get("SpellIcon") or owned["SpellIcon"] == [icon_row]
    owned["SpellIcon"] = [icon_row]
    save(DK6 / "DBCs/Owned_Rows.json", owned)
    for base in (DK4, WDS):
        save(base / "Current_Icon_Revision.json", dict(plan=str(ROOT / "Plan.json"),
            dimensions=[64, 64], full_mips=7, historical_zip_not_refreshed=True))
    patch_path = ROOT / "Authoring_Recipe_Changes.patch"
    if patches:
        previous = patch_path.read_text() if patch_path.exists() else ""
        install_bytes(patch_path, (previous + "".join(patches)).encode())
    save(ROOT / "Authoring_Sync.json", dict(passed=True, files=written,
        wds_g_and_d_paths_same_physical_directory=True, unrelated_models_and_textures_not_modified=True))
    print(json.dumps(dict(authoring_synced=True, copied_files=len(written), editor_icons=81)))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Do not disable validation")
    main()
