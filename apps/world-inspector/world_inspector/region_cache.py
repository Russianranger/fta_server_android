"""Persistent static observations with explicit source and implementation checks.

Create the cache before the survey so directory changes during sampling can be
detected. Database content is deliberately outside this cache's payload schema.
"""

import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile


MAX_CACHE_BYTES = 64 * 1024 * 1024
CACHE_VERSION = 1
STATIC_DIRECTORIES = ("maps", "vmaps", "mmaps", "dbc")
_DATABASE_KEYS = frozenset(("content", "creatures", "gameobjects", "patrols", "quests", "quest_objectives",
                            "quest_hints", "hubs", "database"))


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def _sha256(value):
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value.lower())


def _digest_file(path):
    before = path.stat()
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while True:
            chunk = stream.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError(f"source changed during hashing: {path}")
    return {"path": str(path), "size": after.st_size, "mtime_ns": after.st_mtime_ns,
            "sha256": digest.hexdigest()}


def _implementation_fingerprint():
    directory = Path(__file__).resolve().parent
    sources = [{"path": str(path.relative_to(directory)), "sha256": _digest_file(path)["sha256"]}
               for path in sorted(directory.rglob("*.py"))]
    return hashlib.sha256(_canonical(sources).encode("utf-8")).hexdigest()


def _inventory(data_dir):
    result = {}
    for name in STATIC_DIRECTORIES:
        directory = data_dir / name
        if not directory.exists():
            result[name] = {"status": "missing", "entries": []}
            continue
        if not directory.is_dir():
            raise ValueError(f"static source directory is not a directory: {directory}")
        before = directory.stat().st_mtime_ns
        entries = []
        for path in sorted(directory.rglob("*")):
            stat = path.stat()
            entries.append({"path": path.relative_to(directory).as_posix(),
                            "kind": "directory" if path.is_dir() else "file",
                            "size": stat.st_size if path.is_file() else None, "mtime_ns": stat.st_mtime_ns})
        after = directory.stat().st_mtime_ns
        if before != after:
            raise ValueError(f"static source directory changed during inventory: {directory}")
        result[name] = {"status": "present", "mtime_ns": after, "entries": entries}
    return result


def _validate_payload(payload):
    if not isinstance(payload, dict) or not payload or set(payload) - {"observations", "structures", "sources"}:
        raise ValueError("static cache payload supports only observations, structures and source provenance")
    if any(not isinstance(value, (dict, list)) for value in payload.values()):
        raise ValueError("cached static payload values must be dictionaries or lists")
    sources = payload.get("sources", [])
    if not isinstance(sources, list) or any(not isinstance(row, dict) or
                                          not isinstance(row.get("id"), str) or
                                          not isinstance(row.get("path"), str) or
                                          not _sha256(row.get("sha256")) for row in sources):
        raise ValueError("cached source provenance must have valid id, path and sha256 fields")
    source_ids = {row["id"] for row in sources}
    if len(source_ids) != len(sources):
        raise ValueError("cached source provenance contains duplicate ids")
    observations = payload.get("observations", {})
    if not isinstance(observations, dict):
        raise ValueError("cached observations must be a dictionary keyed by sample id")
    for identifier, row in observations.items():
        if not isinstance(row, dict) or row.get("id") != identifier:
            raise ValueError("cached observation rows must be dictionaries with id matching their key")
        if any(isinstance(row.get(axis), bool) or not isinstance(row.get(axis), (int, float)) or
               not math.isfinite(row[axis]) for axis in ("x", "y")):
            raise ValueError("cached observation coordinates must be finite numbers")
        if not isinstance(row.get("point_evidence"), dict) or not isinstance(row.get("nav_agent_settings"), dict):
            raise ValueError("cached observation point evidence and navigation settings must be dictionaries")
        ids = row.get("source_ids")
        if not isinstance(ids, list) or any(not isinstance(sid, str) or sid not in source_ids for sid in ids):
            raise ValueError("cached observation source ids must resolve to source provenance")
    structures = payload.get("structures", [])
    structure_rows = structures.values() if isinstance(structures, dict) else structures
    if any(not isinstance(row, dict) or "spawn_id" not in row for row in structure_rows):
        raise ValueError("cached structure rows must be dictionaries with spawn_id")

    def visit(value):
        if isinstance(value, dict):
            if any(key in _DATABASE_KEYS for key in value):
                raise ValueError("database content must be queried fresh and cannot enter the static cache")
            for child in value.values():
                visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    visit(payload)


class RegionCache:
    def __init__(self, data_dir, cache_dir, query):
        lexical_data = Path(os.path.abspath(data_dir))
        lexical_cache = Path(os.path.abspath(cache_dir))
        self.data_dir = Path(data_dir).resolve()
        self.cache_dir = Path(cache_dir).resolve()
        if (lexical_cache == lexical_data or lexical_data in lexical_cache.parents or
                self.cache_dir == self.data_dir or self.data_dir in self.cache_dir.parents):
            raise ValueError("region cache directory must be outside the inspected DataDir")
        # JSON round-trip freezes the exact normalized query, preventing a
        # caller's later dictionary mutation from changing the cache identity.
        self.query = json.loads(_canonical(query))
        self.code_fingerprint = _implementation_fingerprint()
        identity = {"cache_version": CACHE_VERSION, "data_dir": str(self.data_dir),
                    "query": self.query, "implementation_sha256": self.code_fingerprint}
        self.key = hashlib.sha256(_canonical(identity).encode("utf-8")).hexdigest()
        self.path = self.cache_dir / f"region-static-{self.key}.json"
        self._initial_inventory = None
        self._initial_inventory_error = None
        try:
            self._initial_inventory = _inventory(self.data_dir)
        except (OSError, ValueError) as error:
            self._initial_inventory_error = str(error)
        self.metadata = self._metadata("not_loaded", "cache has not been read")

    def _metadata(self, status, reason, **fields):
        if status in ("hit", "miss"):
            self._load_status, self._load_reason = status, reason
        result = {"status": status, "reason": reason, "key": self.key, "path": str(self.path),
                  "cache_version": CACHE_VERSION, "implementation_sha256": self.code_fingerprint,
                  "database_cached": False}
        if hasattr(self, "_load_status"):
            result.update(load_status=self._load_status, load_reason=self._load_reason)
        result.update(fields)
        self.metadata = result
        return dict(result)

    def _source_path(self, value):
        if not isinstance(value, str) or not value:
            raise ValueError("static source path must be a nonempty string")
        path = Path(value)
        path = (path if path.is_absolute() else self.data_dir / path).resolve()
        roots = [(self.data_dir / name).resolve() for name in STATIC_DIRECTORIES]
        if not any(root in path.parents for root in roots):
            raise ValueError("static source path must be inside DataDir/maps, vmaps, mmaps or dbc")
        return path

    def load(self):
        """Return valid static evidence or a cache miss with an explicit reason."""
        if self._initial_inventory_error:
            self._metadata("miss", "source inventory could not be validated", error=self._initial_inventory_error)
            return None
        try:
            if _implementation_fingerprint() != self.code_fingerprint:
                self._metadata("miss", "implementation changed since cache initialization")
                return None
            if not self.path.is_file():
                self._metadata("miss", "no matching static cache")
                return None
            if self.path.stat().st_size > MAX_CACHE_BYTES:
                self._metadata("miss", "cache exceeds the 64 MiB limit")
                return None
            # Limit the read too, so growth after stat cannot bypass the cap.
            with self.path.open("rb") as stream:
                encoded = stream.read(MAX_CACHE_BYTES + 1)
            if len(encoded) > MAX_CACHE_BYTES:
                self._metadata("miss", "cache exceeds the 64 MiB limit")
                return None
            cached = json.loads(encoded)
            if not isinstance(cached, dict) or cached.get("cache_version") != CACHE_VERSION or (
                    cached.get("key") != self.key or cached.get("query") != self.query or
                    cached.get("data_dir") != str(self.data_dir) or
                    cached.get("implementation_sha256") != self.code_fingerprint):
                self._metadata("miss", "cache identity or schema differs")
                return None
            if cached.get("inventory") != _inventory(self.data_dir):
                self._metadata("miss", "static source inventory changed; added, deleted or modified files")
                return None
            records = cached.get("sources")
            if not isinstance(records, list) or any(not isinstance(record, dict) or
                                                   set(record) != {"path", "size", "mtime_ns", "sha256"} or
                                                   not isinstance(record.get("path"), str) or
                                                   not _sha256(record.get("sha256")) or
                                                   any(isinstance(record.get(key), bool) or
                                                       not isinstance(record.get(key), int) or record[key] < 0
                                                       for key in ("size", "mtime_ns")) for record in records):
                self._metadata("miss", "cache source manifest is invalid")
                return None
            for record in records:
                path = self._source_path(record["path"])
                current = _digest_file(path)
                if current != record:
                    self._metadata("miss", "static source fingerprint changed", source=str(path))
                    return None
            payload = cached["payload"]
            _validate_payload(payload)
            validated = {record["path"]: record["sha256"] for record in records}
            for source in payload.get("sources", []):
                path = self._source_path(source["path"])
                if validated.get(str(path)) != source["sha256"].lower():
                    self._metadata("miss", "cached payload source provenance does not match verified manifest")
                    return None
            if cached.get("payload_sha256") != hashlib.sha256(_canonical(payload).encode("utf-8")).hexdigest():
                self._metadata("miss", "cached observation payload checksum differs")
                return None
            self._metadata("hit", "source hashes, directory inventory, query and implementation verified",
                           generated_at=cached.get("generated_at"), sources_verified=len(records),
                           warnings=cached.get("warnings", []))
            return payload
        except (OSError, ValueError, TypeError, KeyError, RecursionError) as error:
            self._metadata("miss", "cache is corrupt, unreadable or sources cannot be verified", error=str(error))
            return None

    def save(self, payload, sources):
        """Atomically save static evidence only if surveyed sources still agree."""
        temporary_path = None
        try:
            _validate_payload(payload)
            if self._initial_inventory_error:
                return self._metadata("not_saved", "initial source inventory was unavailable",
                                      error=self._initial_inventory_error)
            inventory = _inventory(self.data_dir)
            if inventory != self._initial_inventory:
                return self._metadata("not_saved_sources_changed", "static source inventory changed during survey")
            if _implementation_fingerprint() != self.code_fingerprint:
                return self._metadata("not_saved_sources_changed", "implementation changed during survey")
            if not isinstance(sources, list):
                raise ValueError("source provenance must be a list of path records")
            records = {}
            unhashed = []
            for source in sources:
                if not isinstance(source, dict) or not isinstance(source.get("path"), str):
                    raise ValueError("each source requires a path")
                path = self._source_path(source["path"])
                record = _digest_file(path)
                supplied_hash = source.get("sha256")
                if supplied_hash is not None:
                    if not isinstance(supplied_hash, str) or supplied_hash.lower() != record["sha256"]:
                        return self._metadata("not_saved_sources_changed",
                                              "survey source hash differs from current file",
                                              source=str(path))
                else:
                    unhashed.append(str(path))
                for field in ("size", "mtime_ns"):
                    if field in source and source[field] != record[field]:
                        return self._metadata("not_saved_sources_changed",
                                              "survey source metadata differs from current file",
                                              source=str(path))
                records[str(path)] = record
            for source in payload.get("sources", []):
                path = self._source_path(source["path"])
                if records.get(str(path), {}).get("sha256") != source["sha256"].lower():
                    return self._metadata("not_saved_sources_changed",
                                          "payload source provenance differs from surveyed file manifest",
                                          source=str(path))
            # Detect additions or ordinary edits while hashing the manifest.
            if _inventory(self.data_dir) != inventory:
                return self._metadata("not_saved_sources_changed", "static source inventory changed during cache save")
            warnings = (["Some sources lacked hashes captured during observation; "
                         "preserved-timestamp changes before cache save cannot be excluded."] if unhashed else [])
            if not records:
                warnings.append("No observation source manifest was supplied; only directory inventory is validated.")
            document = {"cache_version": CACHE_VERSION, "key": self.key, "query": self.query,
                        "data_dir": str(self.data_dir), "implementation_sha256": self.code_fingerprint,
                        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                        "inventory": inventory, "sources": [records[key] for key in sorted(records)],
                        "payload": payload, "payload_sha256": hashlib.sha256(
                            _canonical(payload).encode("utf-8")).hexdigest(), "warnings": warnings}
            encoded = _canonical(document).encode("utf-8")
            if len(encoded) > MAX_CACHE_BYTES:
                return self._metadata("not_saved", "cache exceeds the 64 MiB limit", size_bytes=len(encoded))
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(mode="wb", prefix=".region-static-", suffix=".tmp",
                                             dir=self.cache_dir, delete=False) as stream:
                temporary_path = Path(stream.name)
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary_path, self.path)
            temporary_path = None
            return self._metadata("saved", "static evidence cached with current source fingerprints",
                                  generated_at=document["generated_at"], sources_verified=len(records),
                                  size_bytes=len(encoded), warnings=warnings)
        except (OSError, ValueError, TypeError, RecursionError) as error:
            return self._metadata("not_saved", "static cache could not be safely written", error=str(error))
        finally:
            if temporary_path is not None:
                try:
                    temporary_path.unlink()
                except OSError:
                    pass
