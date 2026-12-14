"""Shared paths and existing transactional data/archive helpers for the Feral release."""
import importlib.util
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[2]
ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Druid_Bear_Wings_20261012")
TOOLS = Path(r"G:\WoW Stuff\Tools-master\SpellVisualAuthoring")
sys.path.insert(0, str(TOOLS))
from native_io import Archive, DBC, query, sha


def module(name, relative):
    path = REPO / relative
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


world = module("feral_world_common", "apps/world-discoveries/common.py")
fields = module("feral_dbc_fields", "apps/shaman-elemental/prepare.py")
delivery = module("feral_archive_delivery", "apps/world-discoveries/deploy.py")
effective = module("feral_effective", "apps/player-effect-bounds/prepare.py")
CLIENTS, SERVERS = world.CLIENTS, world.SERVERS
digest, save, load = world.digest, world.save, world.load
change, clone = fields.change, fields.clone
SQL = REPO / "data/sql/updates/pending_db_world/rev_20261012160000_druid_feral_zz_custom.sql"
ASSETS = Path(__file__).resolve().parent / "assets"
BIN = Path(r"C:\AzerothCore\Burning_Legacy_Bins\bin\Release")
EDITOR = Path(r"G:\WoW Stuff\WoW Spell Editor\WoW-Spell-Editor")
PRIMAL = (33851, 33852, 33957)
SWIPES = (779, 780, 769, 9754, 9908, 26997, 48561, 48562)
READY, DEBUFF, ABSORB, THRASH, ROAR = range(979630, 979635)
TABLES = ("Spell", "SkillLineAbility", "SpellVisual", "SpellVisualKit", "SpellVisualEffectName")
