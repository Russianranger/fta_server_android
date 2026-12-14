"""Scoped paths, checked I/O and shared writer leases for the template-size release."""
from contextlib import contextmanager
import hashlib
import importlib.util
import json
import msvcrt
from pathlib import Path
import subprocess
import sys

REPO = Path(__file__).resolve().parents[2]
ROOT = Path("D:/Codex_Workspace/DeploymentArtifacts/WXL_GameObject_Template_Scale_20261019")
WXL = Path("F:/Desktop/Dinklepack/Source/WarcraftXL")
MIGRATION = "rev_20261019160000_wxl_gameobject_template_scale_zz_custom.sql"
MODULE = Path("modules/mod-warcraftxl-gameobject-editor")
SERVERS = dict(dinklepack=Path("F:/Desktop/Dinklepack"), repack=Path("G:/From_The_Ashes_Repack"),
               repack_updates=Path("G:/From_The_Ashes_Repack_Updates"))
CLIENTS = dict(chromie=Path("G:/WoW Stuff/ChromieCraft_3.3.5a"), client=Path("G:/From_The_Ashes_Client"),
               client_updates=Path("G:/From_The_Ashes_Client_Updates"),
               native=Path("G:/WoW Stuff/Tools-master/Waystone_Source_20261015/NativeVulkan/Client"))
CORE = [Path(path) for path in (
    "src/server/game/Globals/ObjectMgr.cpp", "src/server/game/Globals/ObjectMgr.h",
    "src/server/database/Database/Implementation/WorldDatabase.cpp",
    "src/server/database/Database/Implementation/WorldDatabase.h")]
sys.path.append("G:/WoW Stuff/Tools-master/SpellVisualAuthoring")
from native_io import query


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def save(name, data):
    path = ROOT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")


@contextmanager
def lease(name):
    path = Path("G:/Codex_AtomicDeployment") / name
    with path.open("a+b") as stream:
        if path.stat().st_size == 0:
            stream.write(b"0")
            stream.flush()
        stream.seek(0)
        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            yield
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def server_tools():
    path = REPO / "apps/glyph-death-strike/deploy_server.py"
    spec = importlib.util.spec_from_file_location("scale_server_tools", path)
    tools = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tools)
    tools.ROOT = ROOT
    tools.powershell = lambda code: subprocess.check_output(
        ["powershell.exe", "-NoProfile", "-Command", code], text=True, stdin=subprocess.DEVNULL,
        stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW).strip()
    (ROOT / "Reports").mkdir(exist_ok=True)
    return tools
