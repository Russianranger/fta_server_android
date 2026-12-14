"""Reproduce installed-data inspection checks; write reports only to --output.

This does not compare live runtime GetHeight/Detour queries or modify the world.
Spawn coordinates supply an independent approximate Z reference, not proof.
"""

import argparse
import datetime
import hashlib
import json
from pathlib import Path

import inspect_world  # Add the installed tool's isolated optional dependency directory.
from world_inspector.cli import DEFAULT_CONFIG, DEFAULT_DATA, inventory, json_default
from world_inspector.inspector import WorldInspector


SAMPLES = (
    ("badlands", 0, -6600, -3300, 243),
    ("badlands_steep", 0, -6734.86, -3108.33, 267.53),
    ("goldshire_inn", 0, -9462.66, 16.1915, 57.0459),
    ("fargodeep_cave", 0, -9822.41, 82.0952, 3.03206),
    ("elwynn_water", 0, -9917.74, -847.071, 19.9035),
    ("stormwind_xy", 0, -8867, 673, None),
    ("stormwind_upper", 0, -8867, 673, 99),
    ("orgrimmar", 1, 1633, -4439, 17),
    ("shattrath", 530, -1800, 5400, -12),
    ("dalaran", 571, 5804.7, 633.228, 647.63),
    ("deadmines", 36, -50.2651, -401.198, 55.6811),
    ("stockades_global", 34, 94.5810546875, 0.7451171875, None),
    ("missing_map", 999, 0, 0, None),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", default=DEFAULT_DATA)
    parser.add_argument("--config", default=DEFAULT_CONFIG)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    inspector = WorldInspector(args.data_dir, args.config)
    target = Path(args.output).resolve()
    # Reports belong outside deployments and geometry sources, even if a path is entered accidentally.
    data = Path(args.data_dir).resolve()
    if target == data or data in target.parents:
        raise ValueError("report output must be outside the server DataDir")
    target.mkdir(parents=True, exist_ok=True)
    results = {}
    receipts = []
    for name, map_id, x, y, z in SAMPLES:
        result = inspector.inspect(map_id, x, y, z, radius=50, limit=20)
        results[name] = result
        output = target / (name + ".json")
        encoded = (json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False,
                              default=json_default) + "\n").encode()
        output.write_bytes(encoded)
        receipts.append({"sample": name, "path": str(output), "sha256": hashlib.sha256(encoded).hexdigest(),
                         "description": result["description"]})
        print(name + ": " + result["description"], flush=True)
    checks = {
        "badlands_matches_stored_spawn_within_0_15_yards": abs(
            results["badlands_steep"]["geometry"]["terrain_height"] - 267.53) < 0.15,
        "steep_slope_is_not_automatically_usable": (
            results["badlands_steep"]["geometry"]["terrain_slope_degrees"] > 50 and
            results["badlands_steep"]["placement"]["selected_surface"] is None),
        "inn_uses_wmo_floor_at_terrain_hole": results["goldshire_inn"]["geometry"]["terrain_hole"] and
            results["goldshire_inn"]["placement"]["selected_surface"]["source"] == "VMAP",
        "cave_uses_lower_surface": results["fargodeep_cave"]["placement"]["selected_surface"]["z"] < 4 and
            results["fargodeep_cave"]["geometry"]["terrain_height"] > 30,
        "water_detected_at_reference": results["elwynn_water"]["liquid"]["in_water"] is True,
        "xy_stacked_floors_are_ambiguous": results["stormwind_xy"]["placement"]["selected_surface"] is None,
        "upper_surface_uses_reference_z": 97 < results["stormwind_upper"]["placement"]["selected_surface"]["z"] < 99,
        "dalaran_uses_elevated_collision": results["dalaran"]["placement"]["selected_surface"]["z"] > 640 and
            results["dalaran"]["geometry"]["terrain_height"] < 200,
        "instance_cave_uses_lower_floor": results["deadmines"]["placement"]["selected_surface"]["z"] < 60,
        "global_untiled_wmo_supported": results["stockades_global"]["geometry"]["source_status"]["VMAP_tiled"] is False,
        "missing_map_height_water_navigation_unknown": (
            results["missing_map"]["geometry"]["terrain_height"] is None and
            results["missing_map"]["liquid"]["underwater"] is None and
            results["missing_map"]["navigation"]["walkable"] is None),
        "all_known_sample_geometry_parse_without_errors": all(
            not value["geometry"]["errors"] for key, value in results.items() if key != "missing_map"),
        "database_available_for_samples": all(value["content"]["status"] == "available" for value in results.values()),
        "no_automatic_world_edits": all(value["placement"]["safe_to_apply_automatically"] is False
                                       for value in results.values()),
    }
    map_inventory = inventory(inspector)
    (target / "map_inventory.json").write_text(json.dumps(map_inventory, indent=2) + "\n", encoding="utf-8")
    summary = {"generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "checks": checks,
               "passed": all(checks.values()), "receipts": receipts,
               "validation_level": "static extracted data plus read-only recorded-spawn comparison",
               "runtime_height_verified": False, "native_path_verified": False, "in_game_verified": False}
    (target / "validation.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": summary["passed"], "checks": checks}, indent=2))
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
