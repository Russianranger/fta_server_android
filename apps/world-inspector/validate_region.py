"""Reproducible bounded Badlands acceptance run; SELECT-only, no server/client mutations."""

import argparse
import datetime
import json
from pathlib import Path
import sys
import time

local_lib = Path(__file__).parent / "lib"
if local_lib.is_dir():
    sys.path.insert(0, str(local_lib))

from world_inspector.inspector import WorldInspector
from world_inspector.region import RegionInspector


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default=r"F:\Desktop\Dinklepack\Data")
    parser.add_argument("--config", default=r"F:\Desktop\Dinklepack\configs\worldserver.conf")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    if output == Path(args.data_dir).resolve() or Path(args.data_dir).resolve() in output.parents:
        raise ValueError("validation output must stay outside DataDir")
    output.mkdir(parents=True, exist_ok=True)
    point = WorldInspector(args.data_dir, args.config)
    calls = []
    reader = point.content.inspect
    def content(*arguments, **options):
        calls.append({"phase_mask": options["phase_mask"], "spawn_mask": options["spawn_mask"]})
        return reader(*arguments, **options)
    point.content.inspect = content
    query = dict(map_id=0, center_x=-6600, center_y=-3300, width=400, height=400,
                 actor_height=1.5, footprint=(20, 20), cache_dir=output / "cache", evidence_dir=output / "reports")
    rows, checks = {}, []
    for name in ("cold", "warm"):
        before, content_before = time.perf_counter(), len(calls)
        report = RegionInspector(point).inspect(**query, include_evidence=True)
        rows[name] = report
        print(f"{name}: {time.perf_counter() - before:.2f}s, {report['sampling']['total_unique_samples']} samples, "
              f"{report['sampling']['cached_samples_reused']} reused, "
              f"{len(report['footprints']['candidates'])} footprints", flush=True)
        checks.append({"name": name + " fresh DB queries", "passed": len(calls) > content_before})
        checks.append({"name": name + " source hashes stable", "passed": report["source_snapshot"]["stable"]})
        checks.append({"name": name + " budget", "passed": report["sampling"]["total_unique_samples"] <= 1200})
        checks.append({"name": name + " several footprints", "passed": len(report["footprints"]["candidates"]) >= 3})
        ids = {row["id"] for row in report["raw_evidence"]["samples"]}
        checks.append({"name": name + " complete footprint evidence", "passed": all(
            candidate["sampling"]["complete"] and candidate["sampling"]["observed_sample_count"] == 49 and
            set(candidate["sampling"]["sample_ids"]) <= ids for candidate in report["footprints"]["candidates"])})
        checks.append({"name": name + " rectangle density conservation", "passed": all(
            sum(cell["counts"][kind] for cell in report["occupancy"]["cells"]) ==
            report["occupancy"]["counts"][kind]["recorded_inside_region"] for kind in ("creatures", "gameobjects"))})
        checks.append({"name": name + " no reachability overclaim", "passed":
                       report["terrain"]["navigation_coverage"]["reachability"] == "unknown" and not
                       report["runtime_verification"]["native_paths_verified"]})
    checks.append({"name": "warm static reuse", "passed": rows["warm"]["sampling"]["cached_samples_reused"] ==
                   rows["cold"]["sampling"]["total_unique_samples"]})
    default_actor = RegionInspector(point).inspect(map_id=0, center_x=-6600, center_y=-3300,
                                                 width=100, height=100, max_samples=128, detail="coarse")
    codes = {reason["code"] for candidate in default_actor["footprints"]["rejected_candidates"]
             for reason in candidate["rejection_reasons"]}
    checks.append({"name": "2-yard actor baked height limit", "passed":
                   "navigation_actor_profile_exceeded" in codes and not default_actor["footprints"]["candidates"]})
    no_db = WorldInspector(args.data_dir, database=False)
    disabled = RegionInspector(no_db).inspect(map_id=0, min_x=-6625, max_x=-6575, min_y=-3325, max_y=-3275,
                                            max_samples=128, detail="coarse", actor_height=1.5)
    checks.append({"name": "disabled DB remains unknown", "passed":
                   disabled["occupancy"]["counts"]["creatures"]["exact_recorded_count"] is None})
    outcome = {"generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "checks": checks,
               "passed": sum(row["passed"] for row in checks), "total": len(checks),
               "cold_artifacts": rows["cold"]["evidence"]["artifacts"],
               "warm_artifacts": rows["warm"]["evidence"]["artifacts"],
               "in_game_compared": False, "native_paths_verified": False,
               "default_actor_rejection_codes": sorted(codes)}
    (output / "acceptance.json").write_text(json.dumps(outcome, indent=2) + "\n", encoding="utf-8")
    print(f"Acceptance: {outcome['passed']}/{outcome['total']} checks passed; in-game comparison pending.")
    return 0 if outcome["passed"] == outcome["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
