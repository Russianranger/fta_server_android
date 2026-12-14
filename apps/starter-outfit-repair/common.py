"""Native outfit data and externally stored asset authoring inputs."""
from pathlib import Path
import hashlib
import importlib.util
import io
import json
import struct

from PIL import Image

REPO = Path(__file__).resolve().parents[2]
ROOT = Path(r"G:\WoW Stuff\Tools-master\Starter_Outfit_Repair_20261014")
EVIDENCE = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Starter_Outfit_Repair_20261014")
CLIENT = Path(r"G:\WoW Stuff\ChromieCraft_3.3.5a")
SERVER = Path(r"F:\Desktop\Dinklepack")
spec = importlib.util.spec_from_file_location("outfit_data", Path(
    r"G:\WoW Stuff\Tools-master\SpellVisualAuthoring\native_io.py"))
data = importlib.util.module_from_spec(spec)
spec.loader.exec_module(data)
REGIONS = {
    "ArmUpper": (0, 0, 512, 256), "ArmLower": (0, 256, 512, 256),
    "Hand": (0, 512, 512, 128), "TorsoUpper": (512, 0, 512, 256),
    "TorsoLower": (512, 256, 512, 128), "LegUpper": (512, 384, 512, 256),
    "LegLower": (512, 640, 512, 256), "Foot": (512, 896, 512, 128),
}


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8", newline="\n")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def decode(raw):
    image = Image.open(io.BytesIO(raw)).convert("RGBA")
    if raw[:4] == b"BLP2" and raw[8:10] == bytes((1, 8)):
        offset = struct.unpack_from("<I", raw, 20)[0]
        count = image.width * image.height
        image.putalpha(Image.frombytes("L", image.size, raw[offset + count:offset + 2 * count]))
    return image


class Assets:
    def __init__(self):
        paths = sorted((CLIENT / "Data").glob("*.mpq"), key=lambda p: p.name.lower(), reverse=True)
        self.archives = [(path, data.Archive(path)) for path in paths]
        self.sources = {}

    def fetch(self, member):
        for path, archive in self.archives:
            if archive.has(member):
                raw = archive.read(member)
                target = ROOT / "Native" / member.replace("\\", "/")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(raw)
                self.sources[member] = dict(archive=str(path), sha256=sha(raw), path=str(target))
                return raw
        raise FileNotFoundError(member)

    def component(self, stem, region, sex):
        for suffix in (("M", "U", "F") if sex == 0 else ("F", "U", "M")):
            member = f"Item\\TextureComponents\\{region}Texture\\{stem}_{suffix}.blp"
            if any(archive.has(member) for _, archive in self.archives):
                return member, decode(self.fetch(member))
        raise FileNotFoundError(stem)

    def close(self):
        for _, archive in self.archives:
            archive.close()


def table(name):
    return data.DBC(name, (SERVER / "Data/dbc" / (name + ".dbc")).read_bytes())
