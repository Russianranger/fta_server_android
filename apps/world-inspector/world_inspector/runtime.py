"""Fresh, read-only native evidence through the opt-in world-thread file bridge.

This client never issues console commands, relocates an actor, loads server grids,
or treats historical runtime replies as current validation.
"""

import hashlib
import json
import math
import os
from pathlib import Path
import tempfile
import time
import uuid
from collections import Counter


PROTOCOL = "world-inspector-runtime/v1"
MAX_REPLY_BYTES = 8 * 1024 * 1024
MAX_JOB_POINTS = 128
MAX_JOB_PATHS = 32


def _finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _inside(point, bounds):
    return bounds["min_x"] <= point["x"] <= bounds["max_x"] and bounds["min_y"] <= point["y"] <= bounds["max_y"]


def _read_json(path, limit=MAX_REPLY_BYTES):
    with Path(path).open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("native JSON exceeds its size limit")
    return json.loads(data)


class RuntimeClient:
    def __init__(self, directory, data_dir, timeout=120, maximum_age=30, clock=time.time, sleep=time.sleep):
        self.directory, self.data_dir = Path(directory).resolve(), Path(data_dir).resolve()
        if self.directory == self.data_dir or self.data_dir in self.directory.parents:
            raise ValueError("runtime queue must be outside DataDir")
        if not _finite(timeout) or not 1 <= timeout <= 300:
            raise ValueError("runtime timeout must be 1–300 seconds")
        if not _finite(maximum_age) or not 1 <= maximum_age <= 60:
            raise ValueError("runtime maximum age must be 1–60 seconds")
        self.timeout, self.maximum_age, self.clock, self.sleep = timeout, maximum_age, clock, sleep

    def readiness(self):
        try:
            status = _read_json(self.directory / "runtime.status.json", 65536)
            if not isinstance(status, dict):
                raise ValueError("native heartbeat must be an object")
            if status.get("protocol") != PROTOCOL or status.get("enabled") is not True:
                raise ValueError("native adapter is disabled or incompatible")
            if status.get("status", "ready") != "ready":
                raise ValueError("native adapter is not running")
            stamp = status.get("generated_at_epoch")
            if not _finite(stamp) or not -2 <= self.clock() - stamp <= self.maximum_age:
                raise ValueError("native adapter heartbeat is stale")
            if not isinstance(status.get("boot_id"), str) or not status["boot_id"]:
                raise ValueError("native adapter has no server boot identity")
            runtime_data = os.path.normcase(str(Path(status.get("data_dir", "")).resolve()))
            if runtime_data != os.path.normcase(str(self.data_dir)):
                raise ValueError("native adapter DataDir differs from the inspected data")
            return {"status": "available", "heartbeat": status}
        except (OSError, ValueError, TypeError, KeyError):
            return {"status": "unknown", "reason": "native adapter missing, disabled, stale or using another DataDir"}

    def query(self, payload):
        ready = self.readiness()
        if ready["status"] != "available":
            return ready
        request = dict(payload, protocol=PROTOCOL, request_id=uuid.uuid4().hex, created_at_epoch=self.clock(),
                       boot_id=ready["heartbeat"]["boot_id"])
        if not 1 <= len(request["points"]) <= MAX_JOB_POINTS or len(request.get("paths", [])) > MAX_JOB_PATHS:
            raise ValueError("native jobs permit at most 128 points and 32 paths")
        ids = {row["id"] for row in request["points"]}
        if len(ids) != len(request["points"]):
            raise ValueError("native point IDs must be unique")
        if any(row["from_sample_id"] not in ids or row["to_sample_id"] not in ids for row in request.get("paths", [])):
            raise ValueError("native path endpoints must belong to the same bounded job")
        encoded = json.dumps(request, separators=(",", ":"), allow_nan=False).encode("utf-8")
        if len(encoded) > 65536:
            raise ValueError("native request exceeds 64 KiB")
        destination = self.directory / (request["request_id"] + ".request.json")
        reply = self.directory / (request["request_id"] + ".response.json")
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=self.directory, prefix=".client-", suffix=".tmp",
                                             delete=False) as file:
                temporary = Path(file.name)
                file.write(encoded)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary, destination)
            temporary = None
            deadline = self.clock() + self.timeout
            while self.clock() <= deadline:
                if reply.is_file():
                    value = _read_json(reply)
                    validate_reply(request, value, self.clock(), self.maximum_age)
                    current = self.readiness()
                    if current["status"] != "available" or current["heartbeat"]["boot_id"] != request["boot_id"]:
                        raise ValueError("native server restarted or became unavailable during the query")
                    return {"status": "available", "request": request, "reply": value,
                            "request_path": str(destination), "response_path": str(reply),
                            "response_sha256": hashlib.sha256(reply.read_bytes()).hexdigest()}
                self.sleep(0.1)
            return {"status": "unknown", "reason": "native adapter response timed out",
                    "request_id": request["request_id"]}
        except (OSError, ValueError, TypeError, KeyError):
            return {"status": "unknown", "reason": "native reply is unreadable, stale or does not match this query",
                    "request_id": request["request_id"]}
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)


def validate_reply(request, reply, now, maximum_age):
    if not isinstance(reply, dict) or reply.get("read_only") is not True:
        raise ValueError("native reply must be a read-only object")
    for key in ("protocol", "request_id", "boot_id", "map_id", "instance_id", "phase_mask", "spawn_mask"):
        if type(reply.get(key)) is not type(request.get(key)) or reply.get(key) != request.get(key):
            raise ValueError("native reply identity differs")
    completed = reply.get("completed_at_epoch")
    if (not _finite(completed) or not request["created_at_epoch"] - 2 <= completed <= now + 2 or
            now - completed > maximum_age):
        raise ValueError("native reply is stale or predates the request")
    expected = {row["id"]: row for row in request["points"]}
    rows = reply.get("points")
    if not isinstance(rows, list) or {row.get("id") for row in rows if isinstance(row, dict)} != set(expected):
        raise ValueError("native point IDs differ")
    if len(rows) != len(expected):
        raise ValueError("native point IDs duplicated")
    for row in rows:
        for axis in ("x", "y", "z"):
            if not _finite(row.get(axis)) or abs(row[axis] - expected[row["id"]][axis]) > 0.002:
                raise ValueError("native point coordinates differ")
        for flag in ("geometry_confirmed", "dynamic_blocked"):
            if row.get(flag) is not None and not isinstance(row[flag], bool):
                raise ValueError("native physical result must be boolean or unknown")
    paths = reply.get("paths")
    desired = {row["id"]: row for row in request.get("paths", [])}
    if not isinstance(paths, list) or len(paths) != len(desired) or {
            row.get("id") for row in paths if isinstance(row, dict)} != set(desired):
        raise ValueError("native path IDs differ")
    for row in paths:
        original = desired[row["id"]]
        if any(row.get(key) != original[key] for key in ("from_sample_id", "to_sample_id")):
            raise ValueError("native path endpoints differ")
        for flag in ("runtime_reachable", "actor_reachable", "dynamic_blocked", "native_detour_reachable"):
            if row.get(flag) is not None and not isinstance(row[flag], bool):
                raise ValueError("native path result must be boolean or unknown")


def _all_known(rows, field):
    values = [row.get(field) for row in rows]
    if any(value is False for value in values):
        return False
    return True if values and all(value is True for value in values) else None


def validate_region_runtime(report, evidence, client=None, actor=None, anchor=None, instance_id=0, max_points=512):
    """Prioritize complete candidate lattices, then survey centers. Runtime evidence is never cached."""
    if isinstance(instance_id, bool) or not isinstance(instance_id, int) or not 0 <= instance_id <= 0xFFFFFFFF:
        raise ValueError("runtime instance must be uint32")
    if isinstance(max_points, bool) or not isinstance(max_points, int) or not 16 <= max_points <= 1024:
        raise ValueError("runtime max_points must be 16–1024")
    query, bounds = report["query"], report["query"]["bounds"]
    samples = {row["id"]: row for row in evidence["samples"]}
    candidates = report["footprints"]["candidates"]
    options = query["footprint_options"]
    prepared = {}
    for identifier, row in samples.items():
        if _finite(row.get("z")):
            prepared[identifier] = {"id": identifier, "x": row["x"], "y": row["y"], "z": row["z"] + 0.5,
                                    "expected_floor_z": row["z"]}
    if anchor is not None:
        if not isinstance(anchor, (list, tuple)) or len(anchor) != 3 or not all(_finite(v) for v in anchor):
            raise ValueError("runtime anchor requires finite server-yard X,Y,Z")
        origin = {"id": "runtime-anchor", "x": anchor[0], "y": anchor[1], "z": anchor[2]}
        if not _inside(origin, bounds):
            raise ValueError("runtime anchor must lie within the bounded rectangle")
    else:
        origins = []
        for row in report["occupancy"]["access_anchors"]:
            position = row.get("position")
            if isinstance(position, (list, tuple)) and len(position) >= 3:
                value = {"id": "runtime-anchor", "x": position[0], "y": position[1], "z": position[2]}
                if all(_finite(value[key]) for key in ("x", "y", "z")) and _inside(value, bounds):
                    origins.append(value)
        center_x, center_y = (bounds["min_x"] + bounds["max_x"]) / 2, (bounds["min_y"] + bounds["max_y"]) / 2
        origin = min(origins or list(prepared.values()), key=lambda row:
                     math.hypot(row["x"] - center_x, row["y"] - center_y), default=None)
    requested = []
    for candidate in candidates:
        requested.extend(identifier for identifier in candidate["sampling"]["sample_ids"] if identifier in prepared)
    requested.extend(cell["center_sample_id"] for cell in evidence["sampling_cells"]
                     if cell["center_sample_id"] in prepared)
    requested = list(dict.fromkeys(requested))[:max_points - (1 if origin else 0)]
    path_requests = []
    if origin:
        for candidate in candidates:
            ids = [key for key in candidate["sampling"]["sample_ids"] if key in prepared]
            destination = min(ids, key=lambda key: math.hypot(prepared[key]["x"] - candidate["center"]["x"],
                                                             prepared[key]["y"] - candidate["center"]["y"]),
                              default=None)
            if destination and destination in requested and destination != origin["id"]:
                path_requests.append({"id": "route-" + candidate["id"], "from_sample_id": origin["id"],
                                      "to_sample_id": destination, "candidate_id": candidate["id"]})
    jobs, point_results, path_results = [], {}, []
    unknowns = ["Runtime checks are snapshots of loaded grids; unloaded or changed contexts remain unknown.",
                "Finite collision rays do not simulate a continuous swept actor capsule.",
                "Actor paths use the live profile from the requested anchor; "
                "access from its current position is untested.",
                "A blocked tested route does not rule out every alternate route to the site.",
                "Native path acceptance does not prove a player physically walked the path or footprint."]
    if client is None:
        ready = {"status": "unknown", "reason": "native runtime adapter was not configured"}
    else:
        ready = client.readiness()
    if ready["status"] == "available":
        # Include the origin in every job so each requested route stays self-contained.
        capacity = MAX_JOB_POINTS - (1 if origin else 0)
        for offset in range(0, len(requested), capacity):
            ids = requested[offset:offset + capacity]
            points = [prepared[key] for key in ids]
            if origin and origin["id"] not in ids:
                points.insert(0, origin)
            available_ids = {row["id"] for row in points}
            routes = [row for row in path_requests if row["to_sample_id"] in available_ids]
            native_actor = None if actor is None else {"kind": actor["kind"], "guid": actor["guid"],
                "collision_height_yards": options["actor_height_yards"],
                "collision_radius_yards": options["actor_radius_yards"]}
            payload = {"map_id": query["map_id"], "instance_id": instance_id,
                       "phase_mask": query["phase_mask"], "spawn_mask": query["spawn_mask"], "bounds": bounds,
                       "actor": native_actor, "collision_height_yards": options["actor_height_yards"],
                       "collision_radius_yards": options["actor_radius_yards"], "points": points,
                       "paths": routes[:MAX_JOB_PATHS]}
            job = client.query(payload)
            jobs.append(job)
            if job["status"] != "available":
                unknowns.append(job["reason"])
                continue
            reply = job["reply"]
            for row in reply["points"]:
                point_results[row["id"]] = dict(row, evidence_id=f"runtime:{reply['request_id']}:{row['id']}")
            for row in reply["paths"]:
                path_results.append(dict(row, evidence_id=f"runtime:{reply['request_id']}:{row['id']}"))
    else:
        unknowns.append(ready["reason"])
    boots = {job["reply"]["boot_id"] for job in jobs if job.get("status") == "available"}
    context_consistent = len(boots) <= 1
    if client is not None and jobs:
        for job in jobs:
            if (job.get("status") == "available" and
                    client.clock() - job["reply"]["completed_at_epoch"] > client.maximum_age):
                context_consistent = False
                unknowns.append("An earlier runtime job aged out before aggregation; rerun its bounded validation.")
    if not context_consistent:
        unknowns.append("Runtime jobs do not share a fresh boot context; combined validation is unknown.")
        for row in point_results.values():
            row["validation_usable"] = False
        for row in path_results:
            row["validation_usable"] = False
    summaries = []
    native_reasons = Counter(reason for row in list(point_results.values()) + path_results
                             for reason in row.get("unknowns", []) if isinstance(reason, str))
    reason_records = [{"id": "runtime-reason-" + hashlib.sha256(reason.encode()).hexdigest()[:16],
                       "reason": reason, "record_count": count,
                       "evidence_ids": [row["evidence_id"] for row in list(point_results.values()) + path_results
                                        if reason in row.get("unknowns", [])]}
                      for reason, count in native_reasons.items()]
    unknowns.extend(f"Native measurement: {reason} ({count} records)." for reason, count in native_reasons.items())
    for candidate in candidates:
        sample_ids = candidate["sampling"]["sample_ids"]
        points = [point_results[key] for key in sample_ids if key in point_results]
        route = next((row for row in path_results if row["id"] == "route-" + candidate["id"]), {})
        complete = len(points) == len(sample_ids)
        known_physical = _all_known(points, "geometry_confirmed")
        physical = known_physical if complete or known_physical is False else None
        blocked = any(row.get("dynamic_blocked") is True for row in points) or route.get("dynamic_blocked") is True
        dynamic = True if blocked else False if complete and all(
            row.get("dynamic_blocked") is False for row in points) and route.get("dynamic_blocked") is False else None
        runtime = route.get("runtime_reachable")
        actor_reachable = route.get("actor_reachable")
        arrival, actor_route = runtime, actor_reachable
        static_blocked = True if any(row.get("static_headroom_blocked") is True for row in points) else (
            False if complete and all(row.get("static_headroom_blocked") is False for row in points) else None)
        if physical is False:
            runtime = False
        if (blocked or static_blocked or physical is False) and actor_reachable is not None:
            actor_reachable = False
        elif ((physical is not True or dynamic is not False or static_blocked is not False) and
              actor_reachable is not False):
            # Reaching a center does not validate the full requested footprint.
            actor_reachable = None
        if not context_consistent:
            physical = runtime = actor_reachable = dynamic = None
            arrival = actor_route = None
            static_blocked = None
        state = candidate.get("assessment", {})
        state.update(runtime_geometry_confirmed=physical, runtime_reachable=runtime,
                     actor_reachable=actor_reachable, blocked_by_dynamic_collision=dynamic,
                     blocked_by_static_collision=static_blocked)
        labels = [key for key in ("geometrically_plausible", "mmap_supported", "runtime_reachable", "actor_reachable")
                  if state.get(key) is True]
        if dynamic is True:
            labels.append("blocked_by_dynamic_collision")
        ids = [row["evidence_id"] for row in points] + ([route["evidence_id"]] if route else [])
        item = {"candidate_id": candidate["id"], "bounds": candidate["bounds"], "classifications": labels,
                "runtime_geometry_confirmed": physical, "runtime_reachable": runtime,
                "actor_reachable": actor_reachable, "dynamic_blocked": dynamic,
                "static_headroom_blocked": static_blocked,
                "arrival_route_reachable": arrival, "actor_route_reachable": actor_route,
                "dynamic_blocker_scope": "tested footprint samples and requested route; alternatives untested",
                "complete_footprint_runtime_samples": complete, "runtime_sample_count": len(points),
                "expected_sample_count": len(sample_ids), "evidence_ids": ids,
                "context": {"instance_id": instance_id, "phase_mask": query["phase_mask"], "actor": actor,
                            "anchor": origin}, "unknowns": list(unknowns)}
        candidate["assessment"] = state
        candidate["runtime_validation"] = item
        summaries.append(item)
    coverage = [{"cell_id": cell["id"], "bounds": cell["bounds"],
                 "sample_id": cell["center_sample_id"],
                 "runtime_point": point_results.get(cell["center_sample_id"]),
                 "evidence_ids": [point_results[cell["center_sample_id"]]["evidence_id"]]
                 if cell["center_sample_id"] in point_results else []} for cell in evidence["sampling_cells"]]
    return {"status": "available" if point_results else "unknown", "protocol": PROTOCOL,
            "snapshot_only": True, "runtime_cached": False, "readiness": ready,
            "context_consistent": context_consistent, "region_snapshot_atomic": False,
            "points": list(point_results.values()), "paths": path_results, "cells": coverage,
            "candidates": summaries, "requested_point_count": len(requested), "maximum_points": max_points,
            "jobs": jobs, "unknown_reason_counts": reason_records,
            "unknowns": list(dict.fromkeys(unknowns)), "in_game_compared": False}
