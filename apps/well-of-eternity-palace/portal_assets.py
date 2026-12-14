"""Build a private native portal from the supplied export, using production WXL conversion code."""
from pathlib import Path
import json
import struct
import subprocess
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "apps/hunter-cobra-range"))
import cobra as common

ROOT = Path(r"G:\WoW Stuff\Tools-master\Well_Of_Eternity_Mechanics_20261010\Allies")
SOURCE = Path(r"D:\wowexport\spells")
WXL = Path(r"F:\Desktop\Dinklepack\Source\WarcraftXL")
PREFIX = "Spells\\FTAWell\\FelPortal\\"


def build():
    folder = ROOT / "Portal"
    folder.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((SOURCE / "7fx_felportal.manifest.json").read_text())
    source = (SOURCE / "7fx_felportal.m2").read_bytes()
    chunks, offset = {}, 0
    while offset < len(source):
        tag, size = struct.unpack_from("<4sI", source, offset)
        assert tag not in chunks and offset + 8 + size <= len(source)
        chunks[tag] = source[offset + 8:offset + 8 + size]
        offset += 8 + size
    assert set(chunks) == {b"MD21", b"TXAC", b"EXP2", b"SFID", b"TXID"}
    assert struct.unpack("<I", chunks[b"SFID"])[0] == manifest["skins"][0]["fileDataID"]
    body = bytearray(chunks[b"MD21"])
    assert body[:4] == b"MD20" and struct.unpack_from("<I", body, 4)[0] == 274
    texture_count, texture_offset = struct.unpack_from("<II", body, 80)
    ids = struct.unpack("<" + "I" * texture_count, chunks[b"TXID"])
    assert list(ids) == [r["fileDataID"] for r in manifest["textures"]]
    assets, inputs = {}, {}
    for index, row in enumerate(manifest["textures"]):
        path = SOURCE / row["file"]
        assert path.parent.resolve() == SOURCE.resolve()
        raw = path.read_bytes()
        assert raw[:4] == b"BLP2"
        # Keep the exact compressed color and alpha payload; no re-encoding or palette conversion.
        destination = folder / "Native" / path.name
        common.publisher.install_bytes(destination, raw)
        assets[PREFIX + path.name] = destination
        inputs[path.name] = common.sha(raw)
        record = texture_offset + index * 16
        assert struct.unpack_from("<I", body, record)[0] == 0
        name = (PREFIX + path.name).encode("ascii") + b"\0"
        start = len(body)
        body.extend(name)
        struct.pack_into("<II", body, record + 8, len(name), start)
    raw_skin = (SOURCE / "7fx_felportal00.skin").read_bytes()
    common.publisher.install_bytes(folder / "Prepared.m2", body)
    common.publisher.install_bytes(folder / "Prepared00.skin", raw_skin)
    common.publisher.install_bytes(folder / "port.cpp", Path(__file__).with_name("portal_native.cpp.in").read_bytes())
    shared = WXL / "scripts/wxl-modern-assets/shared/models/m2"
    sources = [shared / (x + ".cpp") for x in ("Downport", "Animations", "Cameras", "Particles", "Ribbons", "Textures")]
    sources += [WXL / "scripts/wxl-modern-assets/src" / x for x in
                ("models/m2/Skin.cpp", "common/BoneBudget.cpp", "common/OwnedArrays.cpp")]
    cmake = ('cmake_minimum_required(VERSION 3.25)\nproject(FelPortal LANGUAGES CXX)\n'
             'set(CMAKE_CXX_STANDARD 20)\nadd_executable(port port.cpp\n' +
             "\n".join('"' + p.as_posix() + '"' for p in sources) + ')\n' +
             'target_include_directories(port PRIVATE ' + " ".join('"' + (WXL / d).as_posix() + '"'
                 for d in ("src", "scripts", "include")) + ')\n' +
             'target_compile_definitions(port PRIVATE WXL_HOST=1 NOMINMAX WIN32_LEAN_AND_MEAN)\n')
    (folder / "CMakeLists.txt").write_text(cmake)
    for label, args in (
        ("configure", ["cmake", "-S", folder, "-B", folder / "build", "-G", "Visual Studio 18 2026", "-A", "Win32"]),
        ("build", ["cmake", "--build", folder / "build", "--config", "Debug", "--parallel", "2", "--", "/nr:false"]),
        ("port", [folder / "build/Debug/port.exe", folder / "Prepared.m2", folder / "Prepared00.skin",
                  folder / "Native/FelPortal.m2", folder / "Native/FelPortal00.skin"]),
    ):
        result = subprocess.run(args, capture_output=True, text=True)
        (folder / (label + ".log")).write_text(result.stdout + result.stderr)
        assert result.returncode == 0, (label, result.returncode, result.stdout[-3000:], result.stderr[-3000:])
    assets[PREFIX + "FelPortal.m2"] = folder / "Native/FelPortal.m2"
    assets[PREFIX + "FelPortal00.skin"] = folder / "Native/FelPortal00.skin"
    sys.path.insert(0, r"G:\WoW Stuff\Tools-master\SpellVisualIntelligence")
    from native.inspector import inspect_model, model_summary
    from native_contract import model_contract
    model = inspect_model(assets[PREFIX + "FelPortal.m2"])
    contract = model_contract({"path": str(assets[PREFIX + "FelPortal.m2"]),
                               "skin": str(assets[PREFIX + "FelPortal00.skin"])}, authored=False)
    common.save(folder / "Contract.json", contract)
    common.save(folder / "Model.json", model)
    assert contract["passed"], contract
    assert not model["warnings"], model["warnings"]
    final = assets[PREFIX + "FelPortal.m2"].read_bytes()
    count, start = struct.unpack_from("<II", body, 60)
    assert final[start:start + count * 48] == body[start:start + count * 48]
    assert model["geometry"]["vertices"] == 1058 and len(model["particles"]) == 2
    result = dict(assets={k: str(v) for k, v in assets.items()}, model=model_summary(model), contract=contract,
                  texture_bytes_and_alpha_exact=True, original_vertices_uvs_exact=True,
                  inputs=dict(inputs, model=common.sha(source), skin=common.sha(raw_skin)),
                  conversion_sources={str(p): common.digest(p) for p in sources}, gameplay_verified=False)
    common.save(folder / "Proof.json", result)
    print("Prepared 10 native portal members; original BLP alpha and model UVs preserved", flush=True)
    return result


if __name__ == "__main__":
    build()
