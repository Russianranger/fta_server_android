"""Persistent local summaries, evidence drilldowns and validated derived models.

Historical reports are immutable archives, never fresh gameplay/runtime facts.
Derived reuse binds exact measured inputs to the existing static source cache.
Database inputs must be queried afresh before reusing a gameplay derivation.
"""

from copy import deepcopy
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile

from . import region_cache
from .region_cache import RegionCache, _canonical, _inventory, _DATABASE_KEYS


STORE_VERSION = 1
MAX_SNAPSHOT_BYTES = 128 * 1024 * 1024
MAX_RECORD_BYTES = 16 * 1024 * 1024
MAX_SUMMARY_BYTES = 256 * 1024
IDENTIFIER = re.compile(r"report-[0-9a-f]{64}\Z")
DERIVATIONS = {"terrain", "occupancy", "footprint_geometry"}
RUNTIME_FIELDS = {"runtime_validation", "runtime_verification", "runtime_points", "runtime_paths",
                  "runtime_reachable", "actor_reachable", "dynamic_blocked", "arrival_route_reachable",
                  "actor_route_reachable", "blocked_by_dynamic_collision", "readiness"}


def _hash(value):
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def _safe_root(data_dir, store_dir):
    lexical_data, lexical_store = Path(os.path.abspath(data_dir)), Path(os.path.abspath(store_dir))
    data, store = Path(data_dir).resolve(), Path(store_dir).resolve()
    if lexical_store == lexical_data or lexical_data in lexical_store.parents or store == data or data in store.parents:
        raise ValueError("evidence store must be outside the inspected DataDir")
    return data, store


def _atomic_bytes(path, encoded):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".evidence-", suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        temporary = None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _read_json(path, limit):
    with path.open("rb") as stream:
        encoded = stream.read(limit + 1)
    if len(encoded) > limit:
        raise ValueError("stored JSON exceeds its bounded read limit")
    return json.loads(encoded)


def concise_summary(report, unknown_limit=12):
    """Compact archive view: semantic IDs and measurements without raw point dumps."""
    query, terrain, occupancy = report.get("query") or {}, report.get("terrain") or {}, report.get("occupancy") or {}
    runtime, semantic = report.get("runtime_validation") or {}, report.get("semantic_interpretations") or {}
    unknowns = list(dict.fromkeys(report.get("unknowns") or []))
    common = {"generated_at": report.get("generated_at"), "section_ids": report.get("stored_section_ids") or [],
              "historical_snapshot": True, "fresh_runtime_validation_required": True,
              "fresh_database_queries_required": True, "safe_to_apply_automatically": False}
    if "x" in query or report.get("mode") in ("point", "inspection"):
        geometry, nav = report.get("geometry") or {}, report.get("navigation") or {}
        return {**common, "mode": "point", "query": deepcopy(query),
                "map_name": (report.get("map") or {}).get("name"),
                "selected_floor": deepcopy((report.get("placement") or {}).get("selected_surface")),
                "selection_reason": (report.get("placement") or {}).get("selection_reason"),
                "static_geometry_complete": (report.get("placement") or {}).get("static_geometry_complete"),
                "terrain_height": geometry.get("terrain_height"),
                "slope_degrees": geometry.get("terrain_slope_degrees"),
                "collision_floor_count": len(geometry.get("collision_surfaces") or []),
                "structure_count": len(geometry.get("nearby_structures") or []),
                "source_presence": deepcopy(geometry.get("source_status") or {}),
                "liquid": {name: (report.get("liquid") or {}).get(name) for name in
                           ("status", "height", "in_water", "underwater")},
                "mmap": {"status": nav.get("status"), "local_support": nav.get("walkable"),
                         "reason": nav.get("reason"), "surface_count": len(nav.get("surfaces") or [])},
                "content": {kind: {"status": row.get("status"), "returned": row.get("returned"),
                                   "truncated": row.get("truncated")}
                            for kind, row in (report.get("content") or {}).items()
                            if isinstance(row, dict) and "items" in row},
                "runtime_reachability": "unknown", "description": report.get("description"),
                "content_record_ids": (report.get("stored_content_ids") or [])[:12],
                "content_record_ids_omitted": max(0, len(report.get("stored_content_ids") or []) - 12),
                "source_ids": (report.get("stored_source_ids") or [])[:12],
                "unknowns": unknowns[:unknown_limit], "unknown_count": len(unknowns)}
    if report.get("mode") == "path" or report.get("method") == "offline_same_tile_internal_polygon_corridor":
        return {**common, "mode": "path", "query": deepcopy(query), "status_at_capture": report.get("status"),
                "method": report.get("method"), "reason": report.get("reason"),
                "offline_corridor_connected": report.get("connected"),
                "corridor_polygon_count": len(report.get("corridor") or []),
                "endpoint_mmap_support": {name: (report.get(name) or {}).get("walkable") for name in ("start", "end")},
                "native_path_verified": False, "runtime_reachability": "unknown",
                "unknowns": list(report.get("limitations") or [])[:unknown_limit]}
    candidates = []
    for row in (report.get("footprints") or {}).get("candidates") or []:
        candidates.append({"id": row.get("id"), "center": row.get("center"), "bounds": row.get("bounds"),
                           "status": row.get("status"), "confidence": row.get("confidence"),
                           "assessment": row.get("assessment"), "rank": row.get("rank")})
    return {"mode": report.get("mode", "region"), "generated_at": report.get("generated_at"),
            "map_id": query.get("map_id"),
            "point": {name: query.get(name) for name in ("x", "y", "reference_z")}
            if "x" in query else None,
            "section_ids": report.get("stored_section_ids") or [],
            "map_name": (report.get("map") or {}).get("name"), "bounds": deepcopy(query.get("bounds")),
            "geography": deepcopy(report.get("geography") or []), "sampling": {
                name: (report.get("sampling") or {}).get(name) for name in
                ("total_unique_samples", "survey_sample_count", "pending_refinements")},
            "elevation": {name: (terrain.get("statistics") or {}).get(name) for name in
                          ("elevation_min", "elevation_max", "elevation_range_yards")},
            "counts": {kind: {name: row.get(name) for name in
                              ("recorded_inside_region", "complete_recorded_query", "lower_bound")}
                       for kind, row in (occupancy.get("counts") or {}).items()},
            "candidate_ids": [row["id"] for row in candidates], "candidates": candidates,
            "semantic_features": [{name: row.get(name) for name in ("id", "classification", "bounds", "confidence")}
                                  for row in semantic.get("features") or []],
            "runtime": {"status_at_capture": runtime.get("status", "unknown"),
                        "native_reason_counts": [{key: row.get(key) for key in ("id", "reason", "record_count")}
                                                 for row in runtime.get("unknown_reason_counts", [])],
                        "context_consistent_at_capture": runtime.get("context_consistent"),
                        "in_game_compared": (report.get("runtime_verification") or {}).get("in_game_compared", False),
                        "fresh_runtime_validation_required": True},
            "source_snapshot_at_capture": deepcopy(report.get("source_snapshot") or {}),
            "gameplay_provenance": {"status": "historical_recorded_evidence",
                                    "fresh_database_queries_required": True,
                                    "query_ids": [row.get("id") for row in occupancy.get("queries") or []]},
            "unknowns": unknowns[:unknown_limit], "unknown_count": len(unknowns),
            "unknowns_omitted": max(0, len(unknowns) - unknown_limit), "historical_snapshot": True,
            "safe_to_apply_automatically": False, "full_zone_exploration_enabled": False}


def _records(report, evidence):
    """Index existing IDs, retaining variants when one cell has several measured views."""
    result, seen = {}, {}

    def add(identifier, path, row):
        if not isinstance(identifier, str) or not identifier or len(identifier) > 1024:
            return
        digest = _hash(row)
        if digest in seen.setdefault(identifier, set()):
            return
        seen[identifier].add(digest)
        result.setdefault(identifier, []).append({"source_path": path, "record": row})

    def visit(value, path):
        if isinstance(value, dict):
            for key in ("id", "evidence_id", "cell_id"):
                if key in value:
                    add(value[key], path, value)
            for key, child in value.items():
                visit(child, f"{path}.{key}")
        elif isinstance(value, list):
            for index, child in enumerate(value):
                visit(child, f"{path}[{index}]")

    visit(report, "report")
    visit(evidence, "evidence")
    for index, row in enumerate(evidence.get("raw_content_queries") or []):
        add(f"content_query:{index}", f"evidence.raw_content_queries[{index}]", row)
    for row in (report.get("occupancy") or {}).get("access_anchors") or []:
        for identifier in row.get("evidence_ids") or []:
            if identifier not in result:
                add(identifier, "report.occupancy.access_anchors", row)
    for index, row in enumerate((report.get("runtime_validation") or {}).get("jobs") or []):
        request_id = (row.get("reply") or {}).get("request_id") or (row.get("request") or {}).get("request_id")
        if request_id:
            add("runtime-job:" + request_id, f"report.runtime_validation.jobs[{index}]", row)
    return result


def _no_runtime(value):
    if isinstance(value, dict):
        if set(value) & RUNTIME_FIELDS:
            raise ValueError("runtime evidence must never enter a derived cache")
        for child in value.values():
            _no_runtime(child)
    elif isinstance(value, list):
        for child in value:
            _no_runtime(child)


def _no_gameplay(value):
    if isinstance(value, dict):
        if set(value) & (_DATABASE_KEYS | {"occupancy", "content_reports", "semantic_interpretations"}):
            raise ValueError("gameplay evidence requires a derivation bound to freshly queried content reports")
        for child in value.values():
            _no_gameplay(child)
    elif isinstance(value, list):
        for child in value:
            _no_gameplay(child)


class EvidenceStore:
    def __init__(self, data_dir, store_dir):
        self.data_dir, self.directory = _safe_root(data_dir, store_dir)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.index_path = (self.directory / "index.sqlite3").resolve()
        if self.directory not in self.index_path.parents:
            raise ValueError("evidence index path escaped its local directory")
        self._initial_inventory = _inventory(self.data_dir)
        self._initial_implementation_fingerprint = region_cache._implementation_fingerprint()
        self.cache_metadata = {"status": "not_loaded"}
        with self._connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS reports (
                    report_id TEXT PRIMARY KEY, region_id TEXT NOT NULL,
                    generated_at TEXT, summary TEXT NOT NULL, record_count INTEGER NOT NULL,
                    snapshot_sha256 TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS records (
                    report_id TEXT NOT NULL, evidence_id TEXT NOT NULL,
                    byte_offset INTEGER NOT NULL, byte_length INTEGER NOT NULL, sha256 TEXT NOT NULL,
                    PRIMARY KEY (report_id, evidence_id),
                    FOREIGN KEY (report_id) REFERENCES reports(report_id)
                );
                CREATE INDEX IF NOT EXISTS region_reports ON reports(region_id, generated_at);
            """)

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.index_path, timeout=10)
        try:
            db.execute("PRAGMA foreign_keys=ON")
            with db:
                yield db
        finally:
            db.close()

    def _path(self, report_id, filename):
        if not isinstance(report_id, str) or not IDENTIFIER.fullmatch(report_id):
            raise ValueError("report_id must be a stored content-addressed report identifier")
        path = (self.directory / "reports" / report_id / filename).resolve()
        if self.directory not in path.parents:
            raise ValueError("stored artifact path escaped its local evidence directory")
        return path

    def save(self, report, evidence):
        """Archive completed evidence and index IDs; no archived facts become current."""
        if not isinstance(report, dict) or not isinstance(evidence, dict):
            raise ValueError("report and evidence must be objects")
        archived = deepcopy(report)
        archived.pop("raw_evidence", None)
        archived.pop("evidence_store", None)
        snapshot = {"store_version": STORE_VERSION, "data_dir": str(self.data_dir),
                    "report": archived, "evidence": evidence}
        encoded = _canonical(snapshot).encode("utf-8")
        if len(encoded) > MAX_SNAPSHOT_BYTES:
            raise ValueError("region archive exceeds its 128 MiB limit")
        digest = hashlib.sha256(encoded).hexdigest()
        report_id = "report-" + digest
        region_id = "region-" + _hash({"data_dir": str(self.data_dir), "query": report.get("query")})
        summary = concise_summary(archived)
        summary.update(report_id=report_id, region_id=region_id)
        summary_json = _canonical(summary)
        if len(summary_json.encode("utf-8")) > MAX_SUMMARY_BYTES:
            raise ValueError("compact summary exceeds its 256 KiB limit")
        records = _records(archived, evidence)
        blob, offsets = bytearray(), []
        for identifier in sorted(records):
            record = _canonical({"evidence_id": identifier, "variants": records[identifier]}).encode("utf-8") + b"\n"
            if len(record) > MAX_RECORD_BYTES:
                raise ValueError(f"evidence record exceeds its 16 MiB limit: {identifier}")
            offsets.append((report_id, identifier, len(blob), len(record), hashlib.sha256(record).hexdigest()))
            blob.extend(record)
            if len(blob) > MAX_SNAPSHOT_BYTES * 2:
                raise ValueError("region evidence index exceeds its bounded size")
        _atomic_bytes(self._path(report_id, "snapshot.json"), encoded)
        _atomic_bytes(self._path(report_id, "records.jsonl"), bytes(blob))
        _atomic_bytes(self._path(report_id, "summary.json"), summary_json.encode("utf-8"))
        with self._connect() as db:
            db.execute("INSERT OR IGNORE INTO reports VALUES (?,?,?,?,?,?)", (
                report_id, region_id, report.get("generated_at"), summary_json, len(records), digest))
            db.executemany("INSERT OR IGNORE INTO records VALUES (?,?,?,?,?)", offsets)
        return {"status": "saved", "report_id": report_id, "region_id": region_id,
                "summary": summary, "record_count": len(records), "index_path": str(self.index_path),
                "snapshot_path": str(self._path(report_id, "snapshot.json")), "runtime_cached": False}

    def save_point(self, report):
        """Archive point/path results with stable section IDs for explicit drilldown."""
        if not isinstance(report, dict):
            raise ValueError("point/path report must be an object")
        archived = deepcopy(report)
        sections = [{"id": "section:" + name + ":" + _hash(value)[:16], "section": name, "measurement": value}
                    for name, value in sorted(report.items()) if name not in ("raw_evidence", "evidence_store")]
        archived["stored_section_ids"] = [row["id"] for row in sections]
        content = []
        map_id = (report.get("query") or {}).get("map_id")
        for kind, bucket in (report.get("content") or {}).items():
            if not isinstance(bucket, dict):
                continue
            for row in bucket.get("items") or []:
                if not isinstance(row, dict):
                    continue
                key = row.get("guid", row.get("id"))
                if kind == "patrols":
                    key = ":".join(str(row.get(name)) for name in ("owner_guid", "path_id", "point"))
                identifier = f"content:{kind}:{map_id}:{key}" if key is not None else "content:" + _hash(row)[:24]
                content.append({"id": identifier, "collection": kind, "measurement": row})
        sources = {}
        provenance = ((report.get("geometry") or {}).get("provenance") or []) + (
            (report.get("navigation") or {}).get("sources") or []) + (report.get("dbc_sources") or [])
        for row in provenance:
            if isinstance(row, dict) and isinstance(row.get("path"), str):
                identity = row["path"] + str(row.get("sha256", ""))
                identifier = "source-" + hashlib.sha256(identity.encode()).hexdigest()[:16]
                sources[identifier] = {"id": identifier, "measurement": row}
        archived["stored_content_ids"] = [row["id"] for row in content]
        archived["stored_source_ids"] = sorted(sources)
        result = self.save(archived, {"sections": sections, "content_records": content,
                                      "source_records": list(sources.values())})
        result["section_ids"] = archived["stored_section_ids"]
        result["content_ids"] = archived["stored_content_ids"]
        result["source_ids"] = archived["stored_source_ids"]
        return result

    def summary(self, report_id):
        path = self._path(report_id, "summary.json")
        with self._connect() as db:
            row = db.execute("SELECT summary FROM reports WHERE report_id=?", (report_id,)).fetchone()
        if row is None:
            return {"status": "unknown", "reason": "report identifier is not indexed", "report_id": report_id}
        try:
            value = _read_json(path, MAX_SUMMARY_BYTES)
            if not isinstance(value, dict) or value.get("report_id") != report_id or _canonical(value) != row[0]:
                raise ValueError("stored summary differs from its compact index")
            return {"status": "available", "summary": value, "historical_snapshot": True,
                    "fresh_runtime_validation_required": True, "fresh_database_queries_required": True}
        except (OSError, ValueError, TypeError) as error:
            return {"status": "unknown", "reason": "stored summary missing or corrupt", "error": str(error)}

    def list_summaries(self, limit=10, region_id=None):
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("summary limit must be an integer from 1 to 100")
        with self._connect() as db:
            if region_id is None:
                rows = db.execute("SELECT report_id FROM reports ORDER BY generated_at DESC, report_id LIMIT ?",
                                  (limit,)).fetchall()
            else:
                rows = db.execute("SELECT report_id FROM reports WHERE region_id=? "
                                  "ORDER BY generated_at DESC, report_id LIMIT ?", (region_id, limit)).fetchall()
        summaries = [self.summary(row[0]) for row in rows]
        valid = [row["summary"] for row in summaries if row["status"] == "available"]
        return {"status": "available", "summaries": valid,
                "corrupt_or_missing_summaries": sum(row["status"] != "available" for row in summaries),
                "historical_snapshot": True, "limit": limit}

    def drilldown(self, report_id, evidence_id):
        path = self._path(report_id, "records.jsonl")
        if not isinstance(evidence_id, str) or not evidence_id or len(evidence_id) > 1024:
            raise ValueError("evidence_id must be a nonempty bounded string")
        with self._connect() as db:
            row = db.execute("SELECT byte_offset,byte_length,sha256 FROM records WHERE report_id=? AND evidence_id=?",
                             (report_id, evidence_id)).fetchone()
        if row is None:
            return {"status": "unknown", "reason": "evidence identifier is not indexed", "evidence_id": evidence_id}
        try:
            offset, length, digest = row
            if (not isinstance(offset, int) or not 0 <= offset or not isinstance(length, int) or
                    not 0 < length <= MAX_RECORD_BYTES):
                raise ValueError("stored record bounds are invalid")
            with path.open("rb") as stream:
                stream.seek(offset)
                encoded = stream.read(length)
            if len(encoded) != length or hashlib.sha256(encoded).hexdigest() != digest:
                raise ValueError("stored evidence checksum differs")
            value = json.loads(encoded)
            if value.get("evidence_id") != evidence_id:
                raise ValueError("stored evidence identifier differs")
            return {"status": "available", "report_id": report_id, "evidence_id": evidence_id,
                    "variants": value["variants"], "historical_snapshot": True,
                    "fresh_runtime_validation_required": True, "fresh_database_queries_required": True}
        except (OSError, ValueError, TypeError, KeyError) as error:
            return {"status": "unknown", "reason": "stored evidence is missing or corrupt", "error": str(error)}

    def _derivation(self, kind, query, inputs):
        if kind not in DERIVATIONS or not isinstance(inputs, dict):
            raise ValueError("derived cache supports terrain, occupancy or footprint_geometry with explicit inputs")
        if kind == "occupancy" and not isinstance(inputs.get("content_reports"), list):
            raise ValueError("occupancy derivation requires freshly queried content_reports")
        _no_runtime(inputs)
        if kind != "occupancy":
            _no_gameplay(inputs)
        identity = deepcopy(query)
        identity["_derived_kind"] = kind
        identity["_derived_inputs_sha256"] = _hash(inputs)
        cache = RegionCache(self.data_dir, self.directory / "derived", identity)
        path = (self.directory / "derived" / ("model-" + cache.key + ".json")).resolve()
        if self.directory not in path.parents:
            raise ValueError("derived model path escaped its local evidence directory")
        return cache, path

    def load_derivation(self, kind, query, inputs):
        """Fresh inputs are mandatory; runtime results are always outside this cache."""
        if region_cache._implementation_fingerprint() != self._initial_implementation_fingerprint:
            self.cache_metadata = {"status": "miss", "reason": "implementation changed during analysis",
                                   "runtime_cached": False, "kind": kind}
            return None
        cache, path = self._derivation(kind, query, inputs)
        payload = cache.load()
        self.cache_metadata = dict(cache.metadata, kind=kind, runtime_cached=False,
                                   gameplay_requires_fresh_inputs=kind == "occupancy")
        if payload is None:
            return None
        try:
            document = _read_json(path, MAX_SNAPSHOT_BYTES)
            if (not isinstance(document, dict) or document.get("store_version") != STORE_VERSION or
                    document.get("cache_key") != cache.key or
                    document.get("static_payload_sha256") != _hash(payload) or
                    document.get("value_sha256") != _hash(document["value"])):
                raise ValueError("derived model identity or checksum differs")
            _no_runtime(document["value"])
            if kind != "occupancy":
                _no_gameplay(document["value"])
            self.cache_metadata.update(status="hit", reason="exact inputs and static dependencies verified")
            return document["value"]
        except (OSError, ValueError, TypeError, KeyError) as error:
            self.cache_metadata.update(status="miss", reason="derived model missing or corrupt", error=str(error))
            return None

    def save_derivation(self, kind, query, inputs, value, sources, observations, structures=None):
        """Save a pure derivation; fresh DB input identity is required for occupancy."""
        if region_cache._implementation_fingerprint() != self._initial_implementation_fingerprint:
            self.cache_metadata = {"status": "not_saved_implementation_changed",
                                   "reason": "implementation changed during analysis",
                                   "runtime_cached": False, "kind": kind}
            return deepcopy(self.cache_metadata)
        cache, path = self._derivation(kind, query, inputs)
        _no_runtime(value)
        if kind != "occupancy":
            _no_gameplay(value)
        if _inventory(self.data_dir) != self._initial_inventory:
            self.cache_metadata = {"status": "not_saved_sources_changed", "reason": "sources changed during analysis"}
            return deepcopy(self.cache_metadata)
        rows = observations if isinstance(observations, dict) else {row["id"]: row for row in observations}
        payload = {"observations": rows, "sources": sources, "structures": structures or []}
        metadata = cache.save(payload, sources)
        self.cache_metadata = dict(metadata, kind=kind, runtime_cached=False,
                                   gameplay_requires_fresh_inputs=kind == "occupancy")
        if metadata["status"] != "saved":
            return deepcopy(self.cache_metadata)
        document = {"store_version": STORE_VERSION, "cache_key": cache.key, "static_payload_sha256": _hash(payload),
                    "value": value, "value_sha256": _hash(value), "runtime_cached": False,
                    "gameplay_requires_fresh_inputs": kind == "occupancy"}
        encoded = _canonical(document).encode("utf-8")
        if len(encoded) > MAX_SNAPSHOT_BYTES:
            self.cache_metadata.update(status="not_saved", reason="derived model exceeds its bounded size")
            return deepcopy(self.cache_metadata)
        _atomic_bytes(path, encoded)
        return deepcopy(self.cache_metadata)

    def load_terrain(self, query, cells):
        return self.load_derivation("terrain", query, {"cells": cells})

    def save_terrain(self, query, cells, observations, terrain, sources, structures=None):
        return self.save_derivation("terrain", query, {"cells": cells}, terrain, sources, observations, structures)
