"""Validate exact native geometry, alpha, private dependency closure and live race conventions."""
from pathlib import Path
import json
import struct
import sys
from audit import ROOT, save, sha
from build_art import native_mips
from build_models import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "icon-validation"))
from icon_contract import inspect as inspect_icon


def main():
    native = json.loads((ROOT / "Native_Audit/Inventory.json").read_text())
    textures = json.loads((ROOT / "Visuals/Texture_Contract.json").read_text())
    models = json.loads((ROOT / "Visuals/Model_Contract.json").read_text())
    rows = json.loads((ROOT / "DBCs/Owned_Rows.json").read_text())["ItemDisplayInfo"]
    icon_contract = ROOT / "Visuals/Spell_Icon_Contract.json"
    spell_icons = json.loads(icon_contract.read_text())["assets"] if icon_contract.exists() else []
    for icon in spell_icons:
        raw = Path(icon["path"]).read_bytes()
        assert sha(raw) == icon["sha256"]
        inspect_icon(raw)
    assets = textures["assets"] + models["assets"] + spell_icons
    index = {a["member"].lower(): a for a in assets}
    assert len(index) == len(assets) == 504 + len(spell_icons)
    total = 0
    for asset in assets:
        raw = Path(asset["path"]).read_bytes()
        assert sha(raw) == asset["sha256"], asset["member"]
        total += len(raw)
        if asset["member"].lower().endswith(".skin"):
            original = Path(asset["source"]["path"]).read_bytes()
            assert raw == original
    alpha_count = 0
    for asset in textures["assets"]:
        expected = native_mips(asset["source"]["path"])
        actual = native_mips(asset["path"])
        assert len(expected) == len(actual) == len(asset["alpha_mips"])
        for before, after in zip(expected, actual):
            assert before.size == after.size
            assert before.getchannel("A").tobytes() == after.getchannel("A").tobytes()
            alpha_count += 1
    aliases = []
    for source, target in [(f"item\\objectcomponents\\{f}\\armorreflect4.blp",
                            "item\\objectcomponents\\head\\armorreflect4.blp")
                           for f in ("collections", "shoulder", "waist")] + [(
            "item\\objectcomponents\\waist\\leather_raiddemonhuntermythic_r_01_scroll.blp",
            "item\\objectcomponents\\shoulder\\leather_raiddemonhuntermythic_r_01_scroll.blp")]:
        a, b = (native["sources"][key] for key in (source, target))
        assert Path(a["path"]).read_bytes() == Path(b["path"]).read_bytes(), (source, target)
        aliases.append(dict(source=source, target=target, sha256=a["sha256"]))
    dependencies = set()
    for model in models["models"]:
        source_key = model["source"]["member"].lower()
        assert "raiddeathknight_s_01" in source_key and "mythic" not in source_key
        info = native["models"][source_key]
        source = Path(model["source"]["path"]).read_bytes()
        raw = Path(model["path"]).read_bytes()
        assert raw == patch(source, info, textures["maps"][model["theme"]])[0]
        assert struct.unpack_from("<I", raw, 288)[0] == 0  # Ribbons.
        assert struct.unpack_from("<I", raw, 296)[0] == 0  # Particles.
        count, offset = struct.unpack_from("<II", raw, 80)
        for i in range(count):
            kind, _, length, at = struct.unpack_from("<4I", raw, offset + i*16)
            if kind == 0:
                member = raw[at:at+length].split(b"\0")[0].decode().lower()
                assert member in index, (model["member"], member)
                dependencies.add(member)
            else:
                assert kind == 2
        assert all(skin["member"].lower() in index for skin in model["skins"])
    for theme in ("Blood", "Frost", "Unholy"):
        subset = [m for m in models["models"] if m["theme"] == theme]
        heads = {m["suffix"] for m in subset if m["slot"] == "Head"}
        assert all(r+s in heads for r in ("hu", "or", "dw", "ni", "sc", "ta", "gn", "tr",
                                          "go", "be", "dr", "wo", "br") for s in ("m", "f"))
    for row in rows:
        if row["InventoryIcon[0]"]:
            assert ("interface\\icons\\"+row["InventoryIcon[0]"]+".blp").lower() in index
        for region, folder in enumerate(("ArmUpper", "ArmLower", "Hand", "TorsoUpper", "TorsoLower",
                                         "LegUpper", "LegLower", "Foot")):
            stem = row[f"Texture[{region}]"]
            if stem:
                for sex in ("m", "f"):
                    prefix = f"item\\texturecomponents\\{folder}texture\\{stem}_".lower()
                    assert prefix+sex+".blp" in index or prefix+"u.blp" in index
    report = dict(passed=True, models=len(models["models"]), assets=len(assets), bytes=total,
        textures=len(textures["assets"]), alpha_mips_exact=alpha_count,
        native_geometry_uvs_and_skins_exact=True, particles=0, ribbons=0,
        private_hardcoded_textures=len(dependencies), shared_aliases_exact=aliases,
        native_model_family="plate_raiddeathknight_s_01 (non-mythic)",
        collection_exclusions=[14,17], tuskarr_helm_hidden_by_existing_client=True,
        private_spell_icons=len(spell_icons), client_runtime_tested=False)
    save("Visuals/Validation_Proof.json", report)
    save("Delivery/Asset_Manifest.json", assets)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
