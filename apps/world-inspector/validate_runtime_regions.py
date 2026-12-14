"""Bounded Badlands native/static comparison; no grid loading or world edits."""

import argparse
import datetime
import json
from pathlib import Path

from world_inspector.cli import DEFAULT_CACHE, DEFAULT_CONFIG, DEFAULT_DATA, DEFAULT_STORE
from world_inspector.inspector import WorldInspector
from world_inspector.region import RegionInspector
from world_inspector.region_visual import render_static_preview


REGIONS = (("central-badlands", -6600, -3300), ("kargath", -6690, -2190), ("lethlor", -6900, -4300))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--data-dir", default=DEFAULT_DATA)
    parser.add_argument("--config", default=DEFAULT_CONFIG)
    parser.add_argument("--runtime-dir")
    parser.add_argument("--store-dir", default=DEFAULT_STORE)
    parser.add_argument("--cache-dir", default=DEFAULT_CACHE)
    parser.add_argument("--actor-kind", choices=("player", "creature"))
    parser.add_argument("--actor-guid", type=int)
    parser.add_argument("--actor-height", type=float, default=1.5)
    parser.add_argument("--actor-radius", type=float, default=0.5)
    args = parser.parse_args()
    output, data = Path(args.output).resolve(), Path(args.data_dir).resolve()
    if output == data or data in output.parents:
        raise ValueError("validation output must be outside DataDir")
    output.mkdir(parents=True, exist_ok=True)
    point = WorldInspector(args.data_dir, args.config)
    comparisons = []
    for name, x, y in REGIONS:
        destination = output / name
        destination.mkdir(exist_ok=True)
        report = RegionInspector(point).inspect(
            map_id=0, center_x=x, center_y=y, width=400, height=400, actor_height=args.actor_height,
            actor_radius=args.actor_radius, max_samples=800, runtime_dir=args.runtime_dir,
            runtime_actor_kind=args.actor_kind, runtime_actor_guid=args.actor_guid,
            cache_dir=args.cache_dir, store_dir=args.store_dir, include_evidence=True,
            visual=destination / "diagnostic.html")
        evidence = report.pop("raw_evidence")
        preview = render_static_preview(report, evidence, destination / "diagnostic.png")
        (destination / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n",
                                                 encoding="utf-8")
        runtime = report["runtime_validation"]
        counts = {key: {str(value): sum(row.get(key) is value for row in runtime["points"])
                       for value in (True, False, None)}
                  for key in ("grid_loaded", "geometry_confirmed", "dynamic_blocked")}
        comparison = {"name": name, "report_id": report["persistence"]["report_id"],
                      "bounds": report["query"]["bounds"], "runtime_status": runtime["status"],
                      "runtime_point_counts": counts, "runtime_context_consistent": runtime["context_consistent"],
                      "native_corridors": len(runtime["paths"]),
                      "candidate_count": len(report["footprints"]["candidates"]),
                      "semantic_labels": [{"id": row["id"], "label": row["classification"],
                                           "confidence": row["confidence"]}
                                          for row in report["semantic_interpretations"]["features"]],
                      "preview": preview, "diagnostic_html": str(destination / "diagnostic.html"),
                      "in_game_compared": False, "full_zone_exploration_enabled": False}
        comparisons.append(comparison)
        print(json.dumps({key: comparison[key] for key in ("name", "report_id", "runtime_status", "candidate_count")}),
              flush=True)
    result = {"read_only": True, "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "regions": comparisons, "in_game_compared": False,
              "remaining_gate": "Observe and traverse each rectangle in game; native acceptance alone is insufficient."}
    (output / "comparison.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
