"""Private non-mythic models: native geometry/UVs/skins and spec-local texture bindings."""
from pathlib import Path
import copy
import json
import struct
import sys
from audit import ROOT, save, sha

sys.path.insert(0, r"G:\WoW Stuff\Tools-master\DK_Tier4_Authoring_20261007\Visuals")
from verify_static_helm_tracks import inspect_model


def arr(raw, at):
    return struct.unpack_from("<II", raw, at)


def patch(raw, info, mapping):
    output = bytearray(raw)
    allowed = set()
    _, offset = arr(raw,80)
    changes = []
    for texture in info["textures"]:
        if texture["type"] != 0:
            assert texture["type"] == 2
            continue
        name = texture["filename"].lower()
        if not name:
            # The same-family 0,2,0 layout is evidenced by gnf/hum/wof native files.
            assert [t["type"] for t in info["textures"]] == [0,2,0]
            name = "item\\objectcomponents\\head\\" + (
                "helm_plate_raiddeathknightmythic_s_01_blue.blp" if texture["index"] == 0 else "armorreflect4.blp")
        target = mapping[name]
        encoded = target.encode("ascii") + b"\0"
        at = offset + texture["index"]*16+8
        struct.pack_into("<II", output, at, len(encoded), len(output))
        allowed.update(range(at,at+8))
        output.extend(encoded)
        changes.append(dict(index=texture["index"], before=texture["filename"], after=target))
    controller = None
    if arr(raw,28) == (1,304) and arr(raw,36)[0] == 0 and info["sequences"][0]["id"] == 2:
        tracks = inspect_model(raw)
        while len(output)%4:
            output.append(0)
        seq = bytearray(raw[304:368])
        struct.pack_into("<HHI", seq, 0, 0,0,16667)
        seq_offset = len(output)
        output.extend(seq)
        lookup_offset = len(output)
        output.extend(struct.pack("<2H",0,65535))
        struct.pack_into("<II",output,28,1,seq_offset)
        struct.pack_into("<II",output,36,2,lookup_offset)
        allowed.update(range(28,44))
        controller = dict(static_tracks_verified=len(tracks), stand_duration=16667,
                          provenance="same-family native shoulder Stand duration")
    assert all(a == b or i in allowed for i,(a,b) in enumerate(zip(raw,output)))
    n,v = arr(raw,60)
    assert output[v:v+48*n] == raw[v:v+48*n]
    return bytes(output), dict(bindings=changes, controller=controller,
                              original_bytes_unchanged_outside_declared_fields=True, geometry_uv_exact=True)


def main():
    native = json.loads((ROOT / "Native_Audit/Inventory.json").read_text())
    textures = json.loads((ROOT / "Visuals/Texture_Contract.json").read_text())
    models, assets = [], []
    for theme in ("Blood", "Frost", "Unholy"):
        for key, info in native["models"].items():
            old = Path(key.replace("\\","/"))
            if old.name.startswith("boot_") or old.stem.endswith(("_blue", "_violet")):
                continue
            if "\\head\\" in key:
                suffix = old.stem.rsplit("_",1)[1]
                stem = f"DKT6_{theme}_Helm_{suffix}"
                slot = "Head"
            elif "\\collections\\" in key:
                suffix = old.stem.split("_s_01_",1)[1]
                stem = f"collections_dkt6_{theme}_{suffix}"
                slot = "Collections"
            elif "\\shoulder\\" in key:
                suffix = None
                stem = f"DKT6_{theme}_" + ("LShoulder" if old.stem.endswith("_l") else "RShoulder")
                slot = "Shoulder"
            else:
                suffix = None
                stem = f"DKT6_{theme}_Buckle"
                slot = "Waist"
            member = f"Item\\ObjectComponents\\{slot}\\{stem}.m2"
            source = info["source"]
            raw = Path(source["path"]).read_bytes()
            assert sha(raw) == source["sha256"]
            output, proof = patch(raw, info, textures["maps"][theme])
            dest = ROOT / "Visuals/Loose" / member.replace("\\", "/")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(output)
            skins = []
            for i in range(info["skin_profiles"]):
                src = native["sources"][key[:-3] + f"{i:02d}.skin"]
                skin_member = member[:-3] + f"{i:02d}.skin"
                skin_dest = ROOT / "Visuals/Loose" / skin_member.replace("\\","/")
                skin_raw = Path(src["path"]).read_bytes()
                assert sha(skin_raw) == src["sha256"]
                skin_dest.write_bytes(skin_raw)
                skin_record = dict(member=skin_member, path=str(skin_dest), sha256=sha(skin_raw), source=src)
                skins.append(skin_record)
                assets.append(skin_record)
            record = dict(member=member, path=str(dest), sha256=sha(output), source=source, theme=theme,
                          suffix=suffix, slot=slot, proof=proof, skins=skins)
            models.append(record)
            assets.append(record)
        # Broken uses its explicit client race suffix; native Draenei is the closest same-family donor.
        for sex in ("m", "f"):
            donor = next(m for m in models if m["theme"] == theme and m["slot"] == "Head" and m["suffix"] == "dr"+sex)
            record = copy.deepcopy(donor)
            for row in [record] + record["skins"]:
                row["member"] = row["member"].replace("_dr"+sex, "_br"+sex)
                dest = ROOT / "Visuals/Loose" / row["member"].replace("\\","/")
                dest.write_bytes(Path(row["path"]).read_bytes())
                row["path"] = str(dest)
                assets.append(row)
            record.update(suffix="br"+sex, fallback_donor="dr"+sex)
            models.append(record)
    save("Visuals/Model_Contract.json", dict(models=models, assets=assets,
        native_geometry_uvs_unchanged=True, native_skins_unchanged=True, particles=0, ribbons=0))
    print(json.dumps(dict(models=len(models), assets=len(assets), native_geometry_uvs_unchanged=True)))


if __name__ == "__main__":
    main()
