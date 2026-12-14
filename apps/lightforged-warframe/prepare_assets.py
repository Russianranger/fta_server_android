"""Extract the 26972 Warframe and its own VFX/sounds; never overwrite stock asset paths."""
import csv
from hashlib import sha256
import importlib.util
from io import BytesIO
import json
from pathlib import Path
import struct
import subprocess
import sys

from PIL import Image

APP = Path(__file__).resolve().parent
REPO = APP.parents[1]
ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Lightforged_Warframe_20261012")
TABLES = ROOT / "Legion/Tables"
ASSETS = APP / "assets"
CONVERTER = ROOT / "Tools/Converter-build/Release/warframe_converter.exe"
sys.path.insert(0, str(REPO / "apps/icon-validation"))
from icon_contract import inspect, normalize


def rows(name):
    with (TABLES / (name + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8", newline="\n")


def put(member, raw):
    target = ASSETS / member.replace("\\", "/")
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        if target.read_bytes() != raw:
            manifest = json.loads((ROOT / "Assets.json").read_text())
            owned = next((model for model in manifest["models"] if model["member"] == member), None)
            if not owned:
                for model in manifest["models"]:
                    owned = next((skin for index, skin in enumerate(model["skins"])
                                  if model["member"][:-3] + f"{index:02d}.skin" == member), None)
                    if owned:
                        break
            assert owned and owned["sha256"] == sha256(target.read_bytes()).hexdigest(), member
            target.write_bytes(raw)
    else:
        target.write_bytes(raw)
    return target


def chunks(raw):
    if raw[:4] == b"MD20":
        return {b"MD21": raw}
    result, at = {}, 0
    while at < len(raw):
        tag, size = struct.unpack_from("<4sI", raw, at)
        assert at + 8 + size <= len(raw)
        result[tag] = raw[at + 8:at + 8 + size]
        at += size + 8
    assert at == len(raw)
    return result


def icon(raw):
    data = bytearray(raw)
    data[11] &= 1  # Legion's 0x10 flag is not part of the Wrath mip flag.
    if not data[11]:
        assert struct.unpack_from("<II", data, 12) == (64, 64) and data[10] == 7
        image = Image.open(BytesIO(data)).convert("RGBA")
        start, length = struct.unpack_from("<I", data, 20)[0], struct.unpack_from("<I", data, 84)[0]
        output = bytearray(data[:148])
        offsets, lengths = [148], [length]
        output.extend(data[start:start + length])
        for level in range(1, 7):
            view = image.resize((64 >> level, 64 >> level), Image.Resampling.LANCZOS)
            buffer = BytesIO()
            view.save(buffer, format="DDS", pixel_format="DXT5")
            encoded = buffer.getvalue()[128:]
            offsets.append(len(output))
            lengths.append(len(encoded))
            output.extend(encoded)
        output[11] = 1
        struct.pack_into("<16I", output, 20, *(offsets + [0] * 9))
        struct.pack_into("<16I", output, 84, *(lengths + [0] * 9))
        proof, images = inspect(output)
        return bytes(output), dict(generated_lower_mips=True, original_top_mip_exact=True, after=proof), images[0]
    return normalize(bytes(data))


class Assets:
    def __init__(self, storage):
        self.storage = storage
        self.textures = {}
        self.models = []
        self.sources = []

    def read(self, identifier):
        raw = self.storage.read(identifier)
        self.sources.append(dict(source=identifier, bytes=len(raw), sha256=sha256(raw).hexdigest()))
        return raw

    def texture(self, path):
        key = path.replace("/", "\\").lower()
        if key not in self.textures:
            raw = self.read(path)
            assert raw[:4] == b"BLP2"
            width, height = struct.unpack_from("<II", raw, 12)
            assert width <= 2048 and height <= 2048 and width > 0 and height > 0
            member = "Spells\\Custom\\LightforgedWarframe\\Textures\\" + sha256(raw).hexdigest()[:12] + ".blp"
            put(member, raw)
            self.textures[key] = member
        return self.textures[key]

    def model(self, identifier, member):
        raw = self.read(identifier)
        blocks = chunks(raw)
        assert b"SKID" not in blocks, "A skeleton must be merged explicitly"
        data = bytearray(blocks[b"MD21"])
        assert data[:4] == b"MD20"
        count, offset = struct.unpack_from("<II", data, 80)
        assert b"TXID" not in blocks, "Do not silently lose texture FDIDs"
        for index in range(count):
            at = offset + index * 16
            kind, flags, length, start = struct.unpack_from("<4I", data, at)
            if kind or not length:
                continue
            source = data[start:start + length].rstrip(b"\0").decode("utf-8")
            renamed = self.texture(source).encode() + b"\0"
            struct.pack_into("<II", data, at + 8, len(renamed), len(data))
            data.extend(renamed)
        # Legion external animation offsets remain relative to the raw AFM2 payload.
        if b"AFID" in blocks:
            assert len(blocks[b"AFID"]) % 8 == 0
            for animation, variation, fdid in struct.iter_unpack("<HHI", blocks[b"AFID"]):
                external = self.read(fdid)
                if external[:4] == b"AFM2":
                    animation_blocks = chunks(external)
                    assert b"AFM2" in animation_blocks
                    external = animation_blocks[b"AFM2"]
                put(member[:-3] + f"{animation:04d}-{variation:02d}.anim", external)
        profiles = struct.unpack_from("<I", data, 68)[0]
        skin_ids = struct.unpack("<" + "I" * (len(blocks[b"SFID"]) // 4), blocks[b"SFID"])
        assert len(skin_ids) >= profiles
        skins = []
        for index, fdid in enumerate(skin_ids[:profiles]):
            skin = self.read(fdid)
            assert skin[:4] == b"SKIN"
            baseline = ROOT / "Prepared/RawSkins" / (str(fdid) + ".skin")
            baseline.parent.mkdir(parents=True, exist_ok=True)
            if baseline.exists():
                assert baseline.read_bytes() == skin
            else:
                baseline.write_bytes(skin)
            put(member[:-3] + f"{index:02d}.skin", skin)
            skins.append(dict(fdid=fdid, sha256=sha256(skin).hexdigest()))
        source = ROOT / "Prepared/RawModels" / (str(identifier) + ".m2")
        output = ROOT / "Prepared/ConvertedModels" / (str(identifier) + ".m2")
        source.parent.mkdir(parents=True, exist_ok=True)
        output.parent.mkdir(parents=True, exist_ok=True)
        source.write_bytes(data)
        subprocess.run([str(CONVERTER), str(source), str(output)], check=True, capture_output=True)
        converted = output.read_bytes()
        assert converted[:8] in (b"MD20\x08\x01\0\0", b"MD20\x08\x01\0\x40")
        assert struct.unpack_from("<I", converted, 296)[0] == struct.unpack_from("<I", data, 296)[0]
        put(member, converted)
        self.models.append(dict(source=identifier, member=member, skins=skins,
            vertices=struct.unpack_from("<I", converted, 60)[0],
            particles=struct.unpack_from("<I", converted, 296)[0],
            sequences=struct.unpack_from("<I", converted, 28)[0], sha256=sha256(converted).hexdigest()))


def main():
    spec = importlib.util.spec_from_file_location("warframe_casc", ROOT / "Tools/extract.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    storage = module.Casc()
    assets = Assets(storage)
    try:
        assets.model(1582829, "Creature\\Custom\\LightforgedWarframe\\LightforgedWarframe.m2")
        graph = json.loads((ROOT / "Visual_Graph.json").read_text())
        shield = json.loads((ROOT / "Shield_Graph.json").read_text())
        graph["effect_names"] += shield["effect_names"]
        effect_ids = {"31272", "31273", "18654", "30784", "29474", "31271", "131", "13186", "30344"}
        effects = []
        for effect in graph["effect_names"]:
            if effect["ID"] not in effect_ids:
                continue
            member = "Spells\\Custom\\LightforgedWarframe\\Effect_" + effect["ID"] + ".m2"
            assets.model(int(effect["ModelFileDataID"]), member)
            effects.append(dict(effect, member=member))
        assert len(effects) == len(effect_ids)
        sound_kits = json.loads((ROOT / "SoundKit_Selected.json").read_text())
        sound_entries = json.loads((ROOT / "SoundKitEntry_Selected.json").read_text())
        sound_kits += [row for row in rows("SoundKit") if row["ID"] == "89017"]
        sound_entries += [row for row in rows("SoundKitEntry") if row["SoundKitID"] == "89017"]
        sound_files = {}
        for entry in sound_entries:
            fdid = int(entry["FileDataID"])
            member = "Sound\\Custom\\LightforgedWarframe\\" + str(fdid) + ".ogg"
            if fdid not in sound_files:
                raw = assets.read(fdid)
                assert raw[:4] == b"OggS"
                put(member, raw)
                sound_files[fdid] = member
        icons = []
        for name, fdid in (("Summon", 1717021), ("JudgmentBlast", 135972),
                           ("PurifyingFlame", 461859), ("CrusaderLeap", 463836), ("Vindication", 253400)):
            raw, proof, preview = icon(assets.read(fdid))
            member = "Interface\\Icons\\Custom\\LightforgedWarframe\\" + name + ".blp"
            put(member, raw)
            icons.append(dict(name=name, fdid=fdid, member=member, proof=proof))
        save(APP / "reference.json", dict(build="7.3.5.26972", model_source=1582829,
            effects=effects, sound_kits=sound_kits, sound_entries=sound_entries,
            model_data=next(r for r in rows("CreatureModelData") if r["ID"] == "10003"),
            creature_sound=next(r for r in rows("CreatureSoundData") if r["ID"] == "5735"),
            footsteps=[r for r in rows("FootstepTerrainLookup") if r["CreatureFootstepID"] == "302"],
            object_effects=[r for r in rows("ObjectEffect") if r["ObjectEffectGroupID"] in
                {"1675", "1684", "1677", "1683", "1685", "1681", "1676", "1686", "1690"}],
            object_packages=[r for r in rows("ObjectEffectPackageElem") if r["ObjectEffectPackageID"] == "1030"],
            icons=icons))
        save(ROOT / "Assets.json", dict(models=assets.models, textures=assets.textures, sources=assets.sources,
            original_rgb_alpha_and_geometry_preserved=True, converter_sha256=sha256(CONVERTER.read_bytes()).hexdigest(),
            original_sound_files=len(sound_files), icons=5, passed=True, rendered=False, listening=False))
        from refine_assets import main as refine
        refine()
        print(json.dumps(dict(models=len(assets.models), textures=len(assets.textures),
            sound_files=len(sound_files), passed=True)))
    finally:
        storage.close()


if __name__ == "__main__":
    main()
