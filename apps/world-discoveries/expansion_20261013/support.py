"""Shared paths and narrow readers for the second low-level discovery collection."""
from pathlib import Path
import hashlib
import importlib.util
import json
import sys

REPO = Path(__file__).resolve().parents[3]
APP = Path(__file__).resolve().parent
ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\World_Discoveries_Expansion_20261013")
EXPORT = Path(r"D:\wowexport")
PREFIX = "World/Custom/WorldDiscoveries/Level1_20/Expansion20261013/"
MIGRATION = "rev_20261013220000_world_discoveries_expansion_60_zz_custom.sql"
FIRST, LAST = 996100, 996159
FIRST_DISPLAY, FIRST_SPELL, FIRST_FDID = 796100, 906100, 1991130000
PYTHON = Path(r"C:\Users\Randall\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe")
NODE = Path(r"C:\Users\Randall\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe")

sys.path.insert(0, str(REPO / "apps/hunter-cobra-range"))
import cobra

DBC, Effective, CLIENTS, SERVERS = cobra.DBC, cobra.Effective, cobra.CLIENTS, cobra.SERVERS
connect, lease, publisher = cobra.connect, cobra.lease, cobra.publisher


def module(name, source):
    spec = importlib.util.spec_from_file_location(name, source)
    result = importlib.util.module_from_spec(spec)
    sys.modules[name] = result
    spec.loader.exec_module(result)
    return result


legacy = module("discovery_collection_common", APP.parent / "common.py")
Archive, LIB, insert, blank = legacy.Archive, legacy.LIB, legacy.insert, legacy.blank
sys.path.insert(0, str(APP))


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        while raw := stream.read(16 * 1024 * 1024):
            result.update(raw)
    return result.hexdigest()


def query(sql, parameters=None):
    with connect() as db, db.cursor() as cursor:
        cursor.execute(sql, parameters)
        return list(cursor.fetchall())
