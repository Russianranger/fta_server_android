"""CLI and JSON-lines interface; intentionally exposes no world mutations."""

import argparse
import json
import os
import re
import sys
from pathlib import Path

from .inspector import WorldInspector, validate_location
from .region import RegionInspector


DEFAULT_DATA = r"F:\Desktop\Dinklepack\Data"
DEFAULT_CONFIG = r"F:\Desktop\Dinklepack\configs\worldserver.conf"
DEFAULT_STORE = os.environ.get("WORLD_INSPECTOR_STORE", r"G:\WoW Stuff\Tools-master\World Inspector\local-store")
DEFAULT_CACHE = os.environ.get("WORLD_INSPECTOR_CACHE", r"G:\WoW Stuff\Tools-master\World Inspector\local-cache")


def parser():
    result = argparse.ArgumentParser(description="Read-only AzerothCore spatial inspection")
    result.add_argument("--data-dir", default=DEFAULT_DATA, help="Extracted server DataDir")
    result.add_argument("--config", default=DEFAULT_CONFIG, help="Config used only for read-only world DB access")
    result.add_argument("--no-db", action="store_true", help="Inspect geometry without database access")
    result.add_argument("--store-dir", default=DEFAULT_STORE, help="Local summary/evidence index outside DataDir")
    result.add_argument("--output-detail", choices=("summary", "full"), default="summary")
    sub = result.add_subparsers(dest="command", required=True)
    point = sub.add_parser("inspect", help="Inspect a coordinate and report surface alternatives")
    point.add_argument("--map", type=int, required=True, dest="map_id")
    point.add_argument("--x", type=float, required=True)
    point.add_argument("--y", type=float, required=True)
    point.add_argument("--z", type=float)
    point.add_argument("--radius", type=float, default=100)
    point.add_argument("--surface", choices=("auto", "highest", "terrain"), default="auto")
    point.add_argument("--phase-mask", type=int, default=1)
    point.add_argument("--spawn-mask", type=int, default=1)
    point.add_argument("--limit", type=int, default=100)
    point.add_argument("--collision-height", type=float, default=2)
    point.add_argument("--format", choices=("json", "text"), default="json")
    sub.add_parser("maps", help="Report per-map availability of extracted sources")
    sub.add_parser("jsonl", help="One read-only request/response JSON object per line")
    saved = sub.add_parser("saved", help="List concise historical region/point summaries")
    saved.add_argument("--limit", type=int, default=10)
    evidence = sub.add_parser("evidence", help="Retrieve one historical evidence record or report summary")
    evidence.add_argument("--report", required=True, dest="report_id")
    evidence.add_argument("--id", dest="evidence_id")
    route = sub.add_parser("path", help="Inspect bounded offline navigation corridor evidence")
    route.add_argument("--map", type=int, required=True, dest="map_id")
    route.add_argument("--start", type=float, nargs=3, required=True, metavar=("X", "Y", "Z"))
    route.add_argument("--end", type=float, nargs=3, required=True, metavar=("X", "Y", "Z"))
    route.add_argument("--max-tiles", type=int, default=16)
    region = sub.add_parser("region", help="Understand a bounded rectangle using adaptive point observations")
    region.add_argument("--map", type=int, required=True, dest="map_id")
    for name in ("center-x", "center-y", "width", "height", "min-x", "max-x", "min-y", "max-y", "z"):
        region.add_argument("--" + name, type=float)
    region.add_argument("--units", choices=("yards", "meters"), default="yards",
                        help="Dimension units only; absolute X/Y/Z and min/max coordinates remain yards")
    region.add_argument("--detail", choices=("coarse", "standard", "fine"), default="standard")
    region.add_argument("--phase-mask", type=int, default=1)
    region.add_argument("--spawn-mask", type=int, default=1)
    region.add_argument("--actor-radius", type=float, default=0.5)
    region.add_argument("--actor-height", type=float, default=2)
    region.add_argument("--footprint", type=float, nargs=2, default=(20, 20), metavar=("WIDTH", "HEIGHT"))
    region.add_argument("--max-slope", type=float, default=10)
    region.add_argument("--max-roughness", type=float, default=1)
    region.add_argument("--footprint-spacing", type=float, default=5)
    region.add_argument("--max-samples", type=int)
    region.add_argument("--candidate-limit", type=int, default=5)
    region.add_argument("--include-evidence", action="store_true")
    region.add_argument("--evidence-dir")
    region.add_argument("--cache-dir", default=DEFAULT_CACHE)
    region.add_argument("--visual", help="Save a self-contained diagnostic HTML overlay")
    region.add_argument("--runtime-dir", help="Enabled native adapter's external queue directory")
    region.add_argument("--runtime-actor-kind", choices=("player", "creature"))
    region.add_argument("--runtime-actor-guid", type=int)
    region.add_argument("--runtime-anchor", type=float, nargs=3, metavar=("X", "Y", "Z"))
    region.add_argument("--runtime-instance-id", type=int, default=0)
    region.add_argument("--runtime-max-points", type=int, default=512)
    region.add_argument("--runtime-timeout", type=float, default=120)
    region.add_argument("--format", choices=("json", "text"), default="json")
    return result


def inventory(inspector):
    sources = {}
    for directory, extension in (("maps", ".map"), ("vmaps", ".vmtile"), ("mmaps", ".mmtile")):
        for path in (inspector.data_dir / directory).glob("*" + extension):
            name = path.stem
            tiled = re.fullmatch(r"(\d{3,})_\d{2}_\d{2}", name) if directory == "vmaps" else None
            if tiled or name.isdigit() and len(name) >= 7:
                map_id = int(tiled.group(1)) if tiled else int(name[:-4])
                sources.setdefault(map_id, {}).setdefault(directory, 0)
                sources[map_id][directory] += 1
    for path in (inspector.data_dir / "vmaps").glob("*.vmtree"):
        if path.stem.isdigit():
            sources.setdefault(int(path.stem), {})["vmap_tree"] = True
    for path in (inspector.data_dir / "mmaps").glob("*.mmap"):
        if path.stem.isdigit():
            sources.setdefault(int(path.stem), {})["mmap_parameters"] = True
    rows = []
    for map_id in sorted(set(inspector.dbc.maps) | set(sources)):
        rows.append(dict(inspector.dbc.maps.get(map_id, {"id": map_id, "name": None}),
                         available_files=sources.get(map_id, {})))
    return {"read_only": True, "data_dir": str(inspector.data_dir), "maps": rows,
            "note": "File presence is coverage evidence, not successful format/runtime validation.",
            "dbc_errors": inspector.dbc.errors}


def request(inspector, payload, store_dir=DEFAULT_STORE, output_detail="summary"):
    if not isinstance(payload, dict):
        raise ValueError("request must be a JSON object")
    payload = dict(payload)
    output_detail = payload.pop("output_detail", output_detail)
    if output_detail not in ("summary", "full"):
        raise ValueError("output_detail must be summary or full")
    operation = payload.get("op", "inspect")
    if operation in ("evidence", "saved"):
        from .evidence_store import EvidenceStore, IDENTIFIER
        allowed = {"op", "report_id", "evidence_id"} if operation == "evidence" else {"op", "limit"}
        if set(payload) - allowed:
            raise ValueError("unexpected archive arguments")
        if operation == "saved":
            limit = payload.get("limit", 10)
            if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
                raise ValueError("saved limit must be an integer from 1 to 100")
        elif (not isinstance(payload.get("report_id"), str) or
              not IDENTIFIER.fullmatch(payload["report_id"])):
            raise ValueError("evidence requires a stored report_id")
        if "evidence_id" in payload and (not isinstance(payload["evidence_id"], str) or
                                         not 1 <= len(payload["evidence_id"]) <= 1024):
            raise ValueError("evidence_id must be a bounded nonempty string")
        store = EvidenceStore(inspector.data_dir, store_dir)
        if operation == "saved":
            return store.list_summaries(payload.get("limit", 10))
        return (store.drilldown(payload["report_id"], payload["evidence_id"]) if payload.get("evidence_id") else
                store.summary(payload["report_id"]))
    if operation == "region":
        payload.setdefault("cache_dir", DEFAULT_CACHE)
        payload.setdefault("store_dir", store_dir)
    result = _request_full(inspector, payload)
    return output_view(inspector, result, output_detail, store_dir, operation)


def _request_full(inspector, payload):
    if not isinstance(payload, dict):
        raise ValueError("request must be a JSON object")
    operation = payload.get("op", "inspect")
    if operation == "inspect":
        allowed = {"op", "map_id", "x", "y", "z", "radius", "surface_policy", "phase_mask", "spawn_mask",
                   "limit", "collision_height"}
        if set(payload) - allowed:
            raise ValueError("unexpected inspection arguments")
        if not {"map_id", "x", "y"} <= set(payload):
            raise ValueError("inspect requires map_id, x and y")
        return inspector.inspect(**{key: value for key, value in payload.items() if key != "op"})
    if operation == "maps" and set(payload) == {"op"}:
        return inventory(inspector)
    if operation == "path":
        if set(payload) - {"op", "map_id", "start", "end", "max_tiles"}:
            raise ValueError("unexpected path arguments")
        return path_query(inspector, payload["map_id"], payload["start"], payload["end"], payload.get("max_tiles", 16))
    if operation == "region":
        allowed = {"op", "map_id", "center_x", "center_y", "width", "height", "min_x", "max_x", "min_y", "max_y",
                   "z", "units", "detail", "phase_mask", "spawn_mask", "actor_radius", "actor_height", "footprint",
                   "max_slope", "max_roughness", "footprint_spacing", "max_samples", "candidate_limit",
                   "include_evidence", "evidence_dir", "cache_dir", "visual", "runtime_dir",
                   "runtime_actor_kind", "runtime_actor_guid", "runtime_anchor", "runtime_instance_id",
                   "runtime_max_points", "runtime_timeout", "store_dir"}
        if set(payload) - allowed:
            raise ValueError("unexpected region arguments")
        return RegionInspector(inspector).inspect(**{key: value for key, value in payload.items() if key != "op"})
    raise ValueError("supported operations are inspect, maps, path, region, saved and evidence; no mutations")


def output_view(inspector, value, detail, store_dir, operation):
    from .evidence_store import EvidenceStore
    if operation == "maps":
        if detail == "full":
            return value
        return {"read_only": True, "map_count": len(value["maps"]),
                "maps": [{"id": row["id"], "name": row.get("name"), "available_files": row["available_files"]}
                         for row in value["maps"]], "note": value["note"]}
    archive = value.get("persistence")
    if archive is None:
        archive = EvidenceStore(inspector.data_dir, store_dir).save_point(dict(value, mode=operation))
    if detail == "full":
        return dict(value, persistence=archive)
    summary = dict(archive["summary"], report_id=archive["report_id"], region_id=archive["region_id"],
                   evidence_record_count=archive["record_count"], output_detail="summary")
    summary["retrieval"] = {"op": "evidence", "report_id": archive["report_id"],
                            "evidence_id": "choose a candidate, semantic feature, sample or section ID",
                            "store_dir": str(Path(store_dir).resolve())}
    if value.get("visual_diagnostics"):
        summary["visual_diagnostics"] = value["visual_diagnostics"]
    summary["cache"] = value.get("cache", {})
    summary["derived_cache"] = value.get("derived_cache", {})
    return summary


def path_query(inspector, map_id, start, end, max_tiles):
    if len(start) != 3 or len(end) != 3:
        raise ValueError("path endpoints require X, Y and Z")
    validate_location(map_id, *start)
    validate_location(map_id, *end)
    if isinstance(max_tiles, bool) or not isinstance(max_tiles, int) or not 1 <= max_tiles <= 64:
        raise ValueError("max_tiles must be between 1 and 64")
    result = inspector.navigation.path(map_id, start, end, max_tiles=max_tiles)
    return dict(result, query={"map_id": map_id, "start": list(start), "end": list(end),
                               "max_tiles": max_tiles, "coordinate_units": "yards"})


def emit(value):
    print(json.dumps(value, ensure_ascii=False, allow_nan=False, default=json_default), flush=True)


def json_default(value):
    if isinstance(value, Path):
        return str(value)
    if hasattr(value, "item"):
        return value.item()
    raise TypeError(f"unsupported output type: {type(value).__name__}")


def main(argv=None):
    args = parser().parse_args(argv)
    inspector = WorldInspector(args.data_dir, args.config, database=not args.no_db)
    if args.command == "jsonl":
        for line in sys.stdin:
            if not line.strip():
                continue
            try:
                if len(line) > 65536:
                    raise ValueError("request exceeds 64 KiB")
                emit({"ok": True, "result": request(inspector, json.loads(line), args.store_dir, args.output_detail)})
            except (ValueError, TypeError, KeyError, OverflowError):
                emit({"ok": False, "error": "invalid request; use the documented read-only schema"})
            except Exception:
                # Never serialize arbitrary exception text: DB errors may contain connection details.
                emit({"ok": False, "error": "inspection failed; a source may be unavailable or unsupported"})
        return 0
    try:
        if args.command in ("saved", "evidence"):
            payload = {"op": args.command}
            if args.command == "saved":
                payload["limit"] = args.limit
            else:
                payload["report_id"] = args.report_id
                if args.evidence_id:
                    payload["evidence_id"] = args.evidence_id
            emit(request(inspector, payload, args.store_dir))
            return 0
        if args.command == "inspect":
            value = inspector.inspect(args.map_id, args.x, args.y, args.z, args.radius, args.surface,
                                      args.phase_mask, args.spawn_mask, args.limit, args.collision_height)
            if args.format == "text":
                saved = output_view(inspector, value, "summary", args.store_dir, args.command)
                print(value["description"])
                print("Report: " + saved["report_id"])
                for limitation in value["unknowns"]:
                    print("- " + limitation)
                return 0
        elif args.command == "maps":
            value = inventory(inspector)
        elif args.command == "region":
            options = {key: value for key, value in vars(args).items() if key not in
                       ("data_dir", "config", "no_db", "command", "format", "output_detail")}
            value = RegionInspector(inspector).inspect(**options)
            if args.format == "text":
                print(value["description"])
                print("Report: " + value["persistence"]["report_id"])
                for limitation in value["unknowns"]:
                    print("- " + limitation)
                if value["evidence"].get("artifacts"):
                    print("Evidence: " + value["evidence"]["artifacts"]["summary.json"]["path"])
                return 0
        else:
            value = path_query(inspector, args.map_id, args.start, args.end, args.max_tiles)
        value = output_view(inspector, value, args.output_detail, args.store_dir, args.command)
        print(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False, default=json_default))
        return 0
    except (ValueError, TypeError, KeyError, OverflowError) as error:
        print(f"Invalid request: {error}", file=sys.stderr)
        return 2
    except Exception:
        print("Inspection failed: a source may be unavailable or unsupported.", file=sys.stderr)
        return 1
