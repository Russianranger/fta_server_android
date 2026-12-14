"""Exercise the installed native extractors in a one-map fixture; never touch live data."""
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess

from common import Archive, CLIENTS, DIRECTORY, MAP_ID, ROOT, SERVERS, save
from registration import parse

BIN = Path(r"C:\AzerothCore\Burning_Legacy_Bins\bin\Release")


def write_patch(path, members):
    path.parent.mkdir(parents=True, exist_ok=True)
    assert not path.exists(), path
    with Archive(path, create=True) as archive:
        for member, source in members.items():
            archive.add(member.replace("/", "\\"), source)
    with Archive(path) as archive:
        for member, source in members.items():
            assert archive.read(member.replace("/", "\\")) == source.read_bytes(), member


def execute(work_name="Native"):
    assert Path(work_name).name == work_name and work_name.startswith("Native")
    work = ROOT / work_name
    reports = ROOT / "Reports" if work_name == "Native" else ROOT / "Reports" / work_name
    reports.mkdir(parents=True, exist_ok=True)
    assert not work.exists(), "Keep completed native fixtures immutable"
    common, locale = work / "Fixture/common", work / "Fixture/enUS"
    common.mkdir(parents=True)
    locale.mkdir(parents=True)
    members = {p.relative_to(ROOT / "Payload/Assets").as_posix(): p
               for p in (ROOT / "Payload/Assets").rglob("*") if p.is_file()}

    def put(folder, member, raw):
        target = folder / member.replace("\\", "/")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        return target

    source = (ROOT / "Payload/DBC/server/dinklepack/Map.dbc").read_bytes()
    dbc = parse("Map", source)
    strings = source[20 + len(dbc.rows) * dbc.size:]
    projected = struct.pack("<4s4I", b"WDBC", 1, len(dbc.fields), dbc.size, len(strings)) \
        + dbc.records[MAP_ID] + strings
    members["DBFilesClient/Map.dbc"] = put(common, "DBFilesClient/Map.dbc", projected)
    with Archive(CLIENTS["chromie"] / "Data/enUS/locale-enUS.MPQ") as stock:
        component = stock.read("component.wow-enUS.txt")
    locale_members = {"component.wow-enUS.txt": put(locale, "component.wow-enUS.txt", component)}
    for name in ("LiquidType", "AreaTable", "WMOAreaTable"):
        path = ROOT / f"Payload/DBC/server/dinklepack/{name}.dbc"
        if not path.exists():
            path = SERVERS["dinklepack"] / f"Data/dbc/{name}.dbc"
        locale_members[f"DBFilesClient/{name}.dbc"] = put(locale, f"DBFilesClient/{name}.dbc", path.read_bytes())
    locale_members["DBFilesClient/Map.dbc"] = put(locale, "DBFilesClient/Map.dbc", projected)
    raw = (SERVERS["dinklepack"] / "Data/dbc/GameObjectDisplayInfo.dbc").read_bytes()
    _, _, fields, stride, string_size = struct.unpack_from("<4s4I", raw)
    zero = struct.pack("<4s4I", b"WDBC", 0, fields, stride, string_size) + raw[-string_size:]
    members["DBFilesClient/GameObjectDisplayInfo.dbc"] = put(common, "DBFilesClient/GameObjectDisplayInfo.dbc", zero)
    fixture = work / "Client"
    write_patch(fixture / "Data/common.MPQ", members)
    write_patch(fixture / "Data/enUS/locale-enUS.MPQ", locale_members)
    extract, data = work / "Extract", work / "ServerData"
    extract.mkdir()
    data.mkdir()
    commands = []
    config = work / "mmaps.yaml"
    config.write_text("""mmapsConfig:
  dataDir: "%s/"
  skipLiquid: false
  skipContinents: false
  skipJunkMaps: false
  skipBattlegrounds: false
  offmeshConnections: []
  debugOutput: false
  meshSettings:
    walkableSlopeAngle: 60
    walkableHeight: 9
    walkableClimb: 6
    walkableRadius: 2
    verticesPerMapEdge: 3040
    verticesPerTileEdge: 80
    maxSimplificationError: 1.0
    mapsOverrides: {}
""" % data.as_posix(), encoding="utf-8", newline="\n")
    sequence = (("Map_Extract", "map_extractor.exe", ["-i", str(fixture), "-o", str(data), "-e", "1"], data),
                ("VMAP_Extract", "vmap4_extractor.exe", ["-d", str(fixture / "Data")], extract),
                ("VMAP_Assemble", "vmap4_assembler.exe", [str(extract / "Buildings"), str(data / "vmaps")], extract),
                ("MMAP_Generate", "mmaps_generator.exe", [str(MAP_ID), "--threads", "2", "--config", str(config),
                                                        "--silent"], work))
    for label, exe, args, cwd in sequence:
        log = reports / (label + ".log")
        print("Running", label, flush=True)
        with log.open("w", encoding="utf-8") as stream:
            result = subprocess.run([str(BIN / exe), *args], cwd=cwd, stdout=stream, stderr=subprocess.STDOUT)
        commands.append(dict(label=label, command=[str(BIN / exe), *args], exit_code=result.returncode,
                             log=str(log)))
        save(reports / "Native_Commands.json", commands)
        assert result.returncode == 0, (label, result.returncode, str(log))
    finalize(work_name)


def finalize(work_name="Native"):
    reports = ROOT / "Reports" if work_name == "Native" else ROOT / "Reports" / work_name
    commands = json.loads((reports / "Native_Commands.json").read_text())
    assert len(commands) == 4 and all(row["exit_code"] == 0 for row in commands)
    data = ROOT / work_name / "ServerData"
    outputs = []
    for folder in ("maps", "vmaps", "mmaps"):
        for path in sorted((data / folder).iterdir()):
            if path.name == "GameObjectModels.dtree":
                continue
            assert folder == "vmaps" or path.name.startswith(f"{MAP_ID:03d}"), path
            target = ROOT / "Payload/Server/Data" / folder / path.name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
            outputs.append(dict(relative=target.relative_to(ROOT / "Payload/Server").as_posix(), path=str(target),
                                sha256=hashlib.sha256(target.read_bytes()).hexdigest(), bytes=target.stat().st_size))
    assert (data / f"vmaps/{MAP_ID:03d}.vmtree").is_file()
    assert (data / f"mmaps/{MAP_ID:03d}.mmap").is_file()
    assert len(list((data / "maps").glob(f"{MAP_ID:03d}*.map"))) == 6
    # Two bounding-box corner tiles contain chasm/empty space and produce no walkable polygons.
    assert len(list((data / "mmaps").glob(f"{MAP_ID:03d}*.mmtile"))) == 4
    save(reports / "Native_Outputs.json", outputs)
    print("Native extraction and navigation passed:", len(outputs), "server files", flush=True)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--finalize", action="store_true", help="Read back an already completed native chain")
    parser.add_argument("--work-name", default="Native", help="Separate fixture directory for a revised asset pass")
    args = parser.parse_args()
    finalize(args.work_name) if args.finalize else execute(args.work_name)
