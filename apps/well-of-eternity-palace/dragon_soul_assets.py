"""Privately downport the actual Cata Dragon Soul, preserving its artwork, UVs and alpha."""
from contextlib import ExitStack
from pathlib import Path
import struct
import subprocess
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "apps/hunter-cobra-range"))
import cobra as common
from native_io import Archive

ROOT = Path(r"G:\WoW Stuff\Tools-master\Well_Of_Eternity_Soak_Soul_20261010")
WXL = Path(r"F:\Desktop\Dinklepack\Source\WarcraftXL")
CATA = Path(r"D:\Cata\Data")
PREFIX = "Creature\\FTAWellOfEternity\\DragonSoul\\"
SOURCE = "World\\Dungeon\\WellOfEternity\\woe_demonsoul_01"


def build():
    folder = ROOT / "Soul"
    native = folder / "Native"
    native.mkdir(parents=True, exist_ok=True)
    assets, provenance = {}, []
    with ExitStack() as stack:
        archives = [(p, stack.enter_context(Archive(CATA / p))) for p in ("expansion3.MPQ", "art.MPQ")]

        def extract(member):
            for name, archive in archives:
                if archive.has(member):
                    raw = archive.read(member)
                    path = folder / "Cata" / member
                    common.publisher.install_bytes(path, raw)
                    provenance.append(dict(member=member, archive=str(CATA / name), sha256=common.sha(raw)))
                    return raw
            raise FileNotFoundError(member)

        source = extract(SOURCE + ".m2")
        skin = extract(SOURCE + "00.skin")
        body = bytearray(source)
        assert body[:4] == b"MD20" and struct.unpack_from("<I", body, 4)[0] == 272
        count, offset = struct.unpack_from("<II", body, 80)
        assert count == 11
        for index in range(count):
            record = offset + 16 * index
            kind, flags, size, start = struct.unpack_from("<4I", body, record)
            assert kind == 0 and body[start + size - 1] == 0
            name = body[start:start + size - 1].decode("ascii")
            raw = extract(name)
            assert raw[:4] == b"BLP2"
            member = PREFIX + Path(name).name
            path = native / member
            common.publisher.install_bytes(path, raw)
            assert member not in assets
            assets[member] = str(path)
            replacement = member.encode("ascii") + b"\0"
            struct.pack_into("<II", body, record + 8, len(replacement), len(body))
            body.extend(replacement)
    # Keep the source name clear of the native shader-combiner descriptor at +0x130.
    count, offset = struct.unpack_from("<II", body, 8)
    name = bytes(body[offset:offset + count])
    struct.pack_into("<II", body, 8, count, len(body))
    body.extend(name)
    common.publisher.install_bytes(folder / "Prepared.m2", body)
    common.publisher.install_bytes(folder / "Prepared00.skin", skin)
    template = Path(__file__).with_name("portal_native.cpp.in").read_text()
    template = template.replace("Spells/FTAWell/FelPortal.m2", "Creature/FTAWellOfEternity/DragonSoul/DragonSoul.m2")
    start = template.index("        // Source data starts immediately after the short header.")
    end = template.index("        bake(0x130, header->textureCombinerCombos, 2);", start)
    note = "        // Source clocks and relocated name do not overlap the descriptor.\n"
    template = template[:start] + note + template[end:]
    (folder / "port.cpp").write_text(template)
    shared = WXL / "scripts/wxl-modern-assets/shared/models/m2"
    sources = [shared / (s + ".cpp") for s in ("Downport", "Animations", "Cameras", "Particles", "Ribbons", "Textures")]
    sources += [WXL / "scripts/wxl-modern-assets/src" / s for s in
                ("models/m2/Skin.cpp", "common/BoneBudget.cpp", "common/OwnedArrays.cpp")]
    cmake = ('cmake_minimum_required(VERSION 3.25)\nproject(DragonSoul LANGUAGES CXX)\n'
             'set(CMAKE_CXX_STANDARD 20)\nadd_executable(port port.cpp\n' +
             "\n".join('"' + p.as_posix() + '"' for p in sources) + ')\n' +
             'target_include_directories(port PRIVATE ' + " ".join('"' + (WXL / d).as_posix() + '"'
                 for d in ("src", "scripts", "include")) + ')\n' +
             'target_compile_definitions(port PRIVATE WXL_HOST=1 NOMINMAX WIN32_LEAN_AND_MEAN)\n')
    (folder / "CMakeLists.txt").write_text(cmake)
    model = native / (PREFIX + "DragonSoul.m2")
    output_skin = native / (PREFIX + "DragonSoul00.skin")
    for label, args in (
        ("configure", ["cmake", "-S", folder, "-B", folder / "build", "-G", "Visual Studio 18 2026", "-A", "Win32"]),
        ("build", ["cmake", "--build", folder / "build", "--config", "Debug", "--parallel", "2", "--", "/nr:false"]),
        ("port", [folder / "build/Debug/port.exe", folder / "Prepared.m2", folder / "Prepared00.skin",
                  model, output_skin]),
    ):
        result = subprocess.run(list(map(str, args)), capture_output=True)
        (folder / (label + ".log")).write_bytes(result.stdout + result.stderr)
        assert result.returncode == 0, (label, result.stdout[-3000:], result.stderr[-3000:])
    assets[PREFIX + "DragonSoul.m2"] = str(model)
    assets[PREFIX + "DragonSoul00.skin"] = str(output_skin)
    sys.path.insert(0, r"G:\WoW Stuff\Tools-master\SpellVisualIntelligence")
    from native.inspector import inspect_model, model_summary
    from native_contract import model_contract, texture_contract
    metadata = inspect_model(model)
    contract = model_contract({"path": str(model), "skin": str(output_skin)}, authored=False)
    common.save(folder / "Model.json", metadata)
    common.save(folder / "Contract.json", contract)
    assert contract["passed"], contract
    assert not metadata["warnings"], metadata["warnings"]
    assert len(metadata["particles"]) == 5 and metadata["geometry"]["vertices"] == 963
    final = model.read_bytes()
    count, start = struct.unpack_from("<II", source, 60)
    assert final[start:start + count * 48] == source[start:start + count * 48]
    textures = []
    for member, path in assets.items():
        if member.lower().endswith(".blp"):
            result = texture_contract(path)
            assert result["passed"], result
            textures.append(result)
    proof = dict(assets=assets, provenance=provenance, model=model_summary(metadata), contract=contract,
                 textures=textures, original_vertices_uvs_exact=True, texture_bytes_alpha_exact=True,
                 conversion_sources={str(p): common.digest(p) for p in sources}, gameplay_verified=False)
    common.save(folder / "Proof.json", proof)
    print("Actual Cata Dragon Soul: native model, skin, five emitters and eleven alpha-preserved textures", flush=True)


if __name__ == "__main__":
    build()
