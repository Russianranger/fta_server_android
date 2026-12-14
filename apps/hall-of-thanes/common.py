"""Hall of Thanes authoring constants and isolated evidence paths."""
import json
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[2]
ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Hall_Of_Thanes_20261019")
EXPORT = Path(r"D:\wowexport")
CONVERTER = Path(r"G:\WoW Stuff\Tools-master\Retroport Workbench\app")
sys.path[:0] = [str(CONVERTER), r"G:\WoW Stuff\Tools-master\SpellVisualAuthoring"]
from native_io import Archive, DBC, LIB, query

MAP_ID = 903
DIRECTORY = "FtaHallOfThanes"
TITLE = "Hall of Thanes"
AREA_ID = 51930
ENTRY_TRIGGER, EXIT_TRIGGER = 60090, 60091
SECOND_ENTRY_TRIGGER = 60092
DIFFICULTY_ID, LFG_ID, ACCESS_ID = 941, 1002, 203
DUNGEON_MAP_ID, DUNGEON_CHUNK_BASE = 9030, 61200
LOADING_SCREEN_ID = 9030
# The supplied parchment is stylized; these bounds fit its entrance and main room landmarks.
MAP_BOUNDS = (446.0, -428.5, 445.5, -137.5)
TARGET_LEVEL, MIN_LEVEL, MAX_QUEUE_LEVEL = 13, 10, 18
OUTSIDE = (-4822.64, -932.07, 399.04)
SECOND_OUTSIDE = (-4772.54, -965.09, 399.04)
ENTRANCES = ((ENTRY_TRIGGER, OUTSIDE), (SECOND_ENTRY_TRIGGER, SECOND_OUTSIDE))
RETURN = (-4822.47, -937.22, 399.14, 4.712389)
INSIDE = (-100.0, 0.0, 11.045, 0.0)
EXIT = (-110.0, 0.0, 11.045)
WMO_MEMBER = "World/Custom/HallOfThanes/HallOfThanes.wmo"
PREFIX = "World/Custom/HallOfThanes/"
MIGRATION = "rev_20261019090000_hall_of_thanes_zz_custom.sql"
FIX_MIGRATION = "rev_20261019110000_hall_of_thanes_entrances_zz_custom.sql"
PORTAL_MIGRATION = "rev_20261019130000_hall_of_thanes_portal_placement_zz_custom.sql"
LEVEL_MIGRATION = "rev_20261019150000_hall_of_thanes_levels_zz_custom.sql"
CLIENTS = {
    "chromie": Path(r"G:\WoW Stuff\ChromieCraft_3.3.5a"),
    "client": Path(r"G:\From_The_Ashes_Client"),
    "client_updates": Path(r"G:\From_The_Ashes_Client_Updates"),
}
SERVERS = {
    "dinklepack": Path(r"F:\Desktop\Dinklepack"),
    "repack": Path(r"G:\From_The_Ashes_Repack"),
    "repack_updates": Path(r"G:\From_The_Ashes_Repack_Updates"),
}


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8", newline="\n")


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))
