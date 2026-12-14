"""Rebuild the offline dungeon gallery from already saved measurements and captures."""

import argparse
import json
from pathlib import Path
import sys

from world_authoring.dungeon_bundle import package_dungeon


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest",
                        default=r"G:\WoW Stuff\Tools-master\World Authoring\dungeon-lab\bundle-input.json")
    args = parser.parse_args(argv)
    try:
        manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
        render = json.loads(Path(manifest["render_receipt"]).read_text(encoding="utf-8"))
        result = package_dungeon(manifest["lab"], manifest["artifacts"], manifest["summary"], render["captures"])
        print(json.dumps({"id": result["id"], "status": result["status"],
                          "artifact_count": len(result["artifacts"]), "validation": result["validation"],
                          "gallery": str(Path(manifest["lab"]) / "Cindervein-Foundry.html")}))
        return 0
    except (ValueError, KeyError, OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "error", "reason": str(exc)}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
