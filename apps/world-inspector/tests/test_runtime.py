"""Fresh native queue identity and conservative route/footprint aggregation."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from world_inspector.runtime import (
    MAX_JOB_PATHS, MAX_JOB_POINTS, MAX_REPLY_BYTES, PROTOCOL,
    RuntimeClient, validate_region_runtime, validate_reply,
)


BOUNDS = {"min_x": 0, "max_x": 200, "min_y": 0, "max_y": 200}


def payload(point_count=2, path_count=1):
    return {"map_id": 0, "instance_id": 0, "phase_mask": 1, "spawn_mask": 1, "bounds": BOUNDS,
            "actor": {"kind": "creature", "guid": 42}, "collision_height_yards": 2,
            "collision_radius_yards": 0.5,
            "points": [{"id": f"p-{index}", "x": 10 + index, "y": 10, "z": 10.5,
                        "expected_floor_z": 10} for index in range(point_count)],
            "paths": [{"id": f"path-{index}", "from_sample_id": "p-0", "to_sample_id": "p-1"}
                      for index in range(path_count)]}


def request():
    return {**payload(), "protocol": PROTOCOL, "request_id": "request-one", "boot_id": "boot-one",
            "created_at_epoch": 1000.0}


def native_reply(job, now=1000.1):
    return {**{name: job[name] for name in ("protocol", "request_id", "boot_id", "map_id", "instance_id",
                                           "phase_mask", "spawn_mask")},
            "read_only": True, "completed_at_epoch": now,
            "points": [{**deepcopy(row), "geometry_confirmed": True, "dynamic_blocked": False,
                        "static_headroom_blocked": False}
                       for row in job["points"]],
            "paths": [{**deepcopy(row), "native_detour_reachable": True, "runtime_reachable": True,
                       "actor_reachable": True, "dynamic_blocked": False} for row in job.get("paths", [])]}


class FakeNative:
    """Clock-driven native executor; all IO is inside a test temporary directory."""

    def __init__(self, root):
        self.directory, self.data_dir = Path(root) / "queue", Path(root) / "data"
        self.directory.mkdir()
        self.data_dir.mkdir()
        self.now, self.processed, self.jobs = 1000.0, set(), []
        self.transform, self.respond, self.restart = None, True, False
        self.status = {"protocol": PROTOCOL, "enabled": True, "boot_id": "boot-one",
                       "data_dir": str(self.data_dir), "generated_at_epoch": self.now}
        self.write_status()

    def write_status(self):
        (self.directory / "runtime.status.json").write_text(json.dumps(self.status), encoding="utf-8")

    def clock(self):
        return self.now

    def sleep(self, duration):
        self.now += duration
        self.status["generated_at_epoch"] = self.now
        if self.restart:
            self.status["boot_id"] = "boot-two"
        self.write_status()
        if not self.respond:
            return
        for path in self.directory.glob("*.request.json"):
            if path.name in self.processed:
                continue
            job = json.loads(path.read_text(encoding="utf-8"))
            value = native_reply(job, self.now)
            if self.transform:
                value = self.transform(job, value)
            reply = self.directory / (job["request_id"] + ".response.json")
            if isinstance(value, bytes):
                reply.write_bytes(value)
            else:
                reply.write_text(json.dumps(value, allow_nan=True), encoding="utf-8")
            self.jobs.append(job)
            self.processed.add(path.name)

    def client(self, **options):
        return RuntimeClient(self.directory, self.data_dir, clock=self.clock, sleep=self.sleep, **options)


class RuntimeQueueTest(unittest.TestCase):
    def test_success_is_fresh_bounded_and_atomically_published(self):
        with tempfile.TemporaryDirectory() as directory:
            native = FakeNative(directory)
            result = native.client().query(payload())
            self.assertEqual("available", result["status"])
            self.assertEqual(PROTOCOL, native.jobs[0]["protocol"])
            self.assertEqual("boot-one", native.jobs[0]["boot_id"])
            self.assertEqual(native.jobs[0]["request_id"], result["reply"]["request_id"])
            self.assertTrue(Path(result["request_path"]).is_file())
            self.assertEqual(hashlib.sha256(Path(result["response_path"]).read_bytes()).hexdigest(),
                             result["response_sha256"])
            self.assertEqual([], list(native.directory.glob(".client-*.tmp")))

    def test_identical_queries_never_reuse_previous_reply(self):
        with tempfile.TemporaryDirectory() as directory:
            native = FakeNative(directory)
            client = native.client()
            first, second = client.query(payload()), client.query(payload())
            self.assertNotEqual(first["request"]["request_id"], second["request"]["request_id"])
            self.assertEqual(2, len(native.jobs))

    def test_runtime_queue_must_be_outside_data_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory) / "data"
            for queue in (data_dir, data_dir / "queue"):
                with self.subTest(queue=queue), self.assertRaises(ValueError):
                    RuntimeClient(queue, data_dir)

    def test_timeout_and_ttl_are_finite_bounded_values(self):
        with tempfile.TemporaryDirectory() as directory:
            native = FakeNative(directory)
            for options in ({"timeout": 0}, {"timeout": 301}, {"timeout": True},
                            {"timeout": float("nan")}, {"maximum_age": 0}, {"maximum_age": 61}):
                with self.subTest(options=options), self.assertRaises(ValueError):
                    native.client(**options)

    def test_missing_heartbeat_is_unknown_and_does_not_queue_work(self):
        with tempfile.TemporaryDirectory() as directory:
            native = FakeNative(directory)
            (native.directory / "runtime.status.json").unlink()
            self.assertEqual("unknown", native.client().query(payload())["status"])
            self.assertEqual([], list(native.directory.glob("*.request.json")))

    def test_disabled_incompatible_stale_future_or_other_data_heartbeat_is_unknown(self):
        changes = ({"enabled": False}, {"enabled": 1}, {"protocol": "different-protocol"},
                   {"generated_at_epoch": 960}, {"generated_at_epoch": 1003}, {"boot_id": ""},
                   {"boot_id": None}, {"data_dir": "a-different-data-root"})
        for change in changes:
            with self.subTest(change=change), tempfile.TemporaryDirectory() as directory:
                native = FakeNative(directory)
                native.status.update(change)
                native.write_status()
                self.assertEqual("unknown", native.client().readiness()["status"])

    def test_heartbeat_shape_and_size_are_rejected_as_unknown(self):
        for value in ([], None, "heartbeat", b"x" * 65537):
            with self.subTest(value_type=type(value)), tempfile.TemporaryDirectory() as directory:
                native = FakeNative(directory)
                path = native.directory / "runtime.status.json"
                path.write_bytes(value if isinstance(value, bytes) else json.dumps(value).encode())
                self.assertEqual("unknown", native.client().readiness()["status"])

    def test_heartbeat_clock_skew_and_maximum_age_boundaries(self):
        with tempfile.TemporaryDirectory() as directory:
            native = FakeNative(directory)
            for stamp in (970, 1002):
                native.status["generated_at_epoch"] = stamp
                native.write_status()
                self.assertEqual("available", native.client().readiness()["status"])

    def test_queue_size_limits_and_endpoint_membership(self):
        with tempfile.TemporaryDirectory() as directory:
            native = FakeNative(directory)
            cases = [payload(0, 0), payload(MAX_JOB_POINTS + 1), payload(2, MAX_JOB_PATHS + 1)]
            duplicate = payload()
            duplicate["points"][1]["id"] = "p-0"
            foreign = payload()
            foreign["paths"][0]["to_sample_id"] = "outside-job"
            cases.extend((duplicate, foreign))
            for job in cases:
                with self.subTest(point_count=len(job["points"])), self.assertRaises(ValueError):
                    native.client().query(job)
            self.assertEqual([], list(native.directory.glob("*.request.json")))

    def test_request_larger_than_64_kib_and_nonfinite_coordinates_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            native = FakeNative(directory)
            oversized = payload()
            oversized["points"][0]["id"] = "x" * 65536
            bad_coordinate = payload()
            bad_coordinate["points"][0]["z"] = float("nan")
            for job in (oversized, bad_coordinate):
                with self.assertRaises(ValueError):
                    native.client().query(job)

    def test_invalid_json_and_oversized_native_reply_remain_unknown(self):
        for value in (b"{invalid", b" " * (MAX_REPLY_BYTES + 1)):
            with self.subTest(reply_size=len(value)), tempfile.TemporaryDirectory() as directory:
                native = FakeNative(directory)
                native.transform = lambda job, reply: value
                self.assertEqual("unknown", native.client().query(payload())["status"])

    def test_timeout_retains_request_evidence_and_never_returns_cached_success(self):
        with tempfile.TemporaryDirectory() as directory:
            native = FakeNative(directory)
            native.respond = False
            result = native.client(timeout=1).query(payload())
            self.assertEqual("unknown", result["status"])
            self.assertIn("timed out", result["reason"])
            self.assertEqual(1, len(list(native.directory.glob("*.request.json"))))
            self.assertEqual([], list(native.directory.glob(".client-*.tmp")))

    def test_other_server_boot_during_wait_cannot_be_accepted(self):
        with tempfile.TemporaryDirectory() as directory:
            native = FakeNative(directory)
            native.restart = True
            result = native.client().query(payload())
            self.assertEqual("unknown", result["status"])

    def test_reply_identity_tampering_becomes_unknown(self):
        for field in ("protocol", "request_id", "boot_id", "map_id", "instance_id", "phase_mask", "spawn_mask"):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as directory:
                native = FakeNative(directory)
                def change(job, value):
                    value[field] = "other-identity"
                    return value
                native.transform = change
                self.assertEqual("unknown", native.client().query(payload())["status"])


class NativeReplyTest(unittest.TestCase):
    def test_exact_native_snapshot_is_accepted(self):
        job = request()
        validate_reply(job, native_reply(job), 1000.2, 30)

    def test_nonobjects_and_readwrite_reply_are_rejected(self):
        job = request()
        for reply in ([], None, {}, dict(native_reply(job), read_only=False),
                      dict(native_reply(job), read_only=1)):
            with self.subTest(reply_type=type(reply)), self.assertRaises(ValueError):
                validate_reply(job, reply, 1000.2, 30)

    def test_boolean_identity_cannot_match_integer_map_instance_or_masks(self):
        job = request()
        for field in ("map_id", "instance_id", "phase_mask", "spawn_mask"):
            reply = native_reply(job)
            reply[field] = bool(job[field])
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_reply(job, reply, 1000.2, 30)

    def test_reply_cannot_predate_request_exceed_ttl_or_claim_future_completion(self):
        job = request()
        for completed, now in ((997, 1000.2), (1000.1, 1031), (1003, 1000.2), (True, 1000.2),
                               (float("nan"), 1000.2)):
            with self.subTest(completed=completed), self.assertRaises(ValueError):
                validate_reply(job, native_reply(job, completed), now, 30)

    def test_point_ids_cannot_be_missing_foreign_or_duplicated(self):
        job = request()
        reply = native_reply(job)
        cases = [reply["points"][:1], [reply["points"][0], reply["points"][0]], None,
                 [dict(reply["points"][0], id="foreign"), reply["points"][1]], [None, reply["points"][1]]]
        for points in cases:
            with self.subTest(points=points), self.assertRaises(ValueError):
                validate_reply(job, dict(reply, points=points), 1000.2, 30)

    def test_small_float_serialization_roundoff_is_tolerated_but_layer_change_is_not(self):
        job = request()
        for delta, accepted in ((0.001, True), (0.01, False), (10, False)):
            reply = native_reply(job)
            reply["points"][0]["z"] += delta
            if accepted:
                validate_reply(job, reply, 1000.2, 30)
            else:
                with self.assertRaises(ValueError):
                    validate_reply(job, reply, 1000.2, 30)

    def test_native_coordinates_and_flags_require_finite_numbers_and_literal_booleans(self):
        job = request()
        for field, value in (("x", True), ("y", float("inf")), ("z", "10.5"),
                             ("geometry_confirmed", 1), ("dynamic_blocked", "false")):
            reply = native_reply(job)
            reply["points"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_reply(job, reply, 1000.2, 30)

    def test_path_ids_and_endpoints_are_exact_and_flags_are_not_truthy_strings(self):
        job = request()
        for field, value in (("id", "unknown-path"), ("from_sample_id", "p-1"),
                             ("to_sample_id", "unknown-point"), ("runtime_reachable", 1),
                             ("actor_reachable", "yes"), ("native_detour_reachable", "true")):
            reply = native_reply(job)
            reply["paths"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_reply(job, reply, 1000.2, 30)

    def test_absent_unknown_native_flags_stay_valid_unknowns(self):
        job = request()
        reply = native_reply(job)
        for point in reply["points"]:
            point["geometry_confirmed"] = point["dynamic_blocked"] = None
        for path in reply["paths"]:
            for name in ("runtime_reachable", "actor_reachable", "dynamic_blocked", "native_detour_reachable"):
                path[name] = None
        validate_reply(job, reply, 1000.2, 30)


def region_fixture(count=3):
    samples = [{"id": f"p-{index}", "x": 10 + index, "y": 10, "z": 10} for index in range(count)]
    report = {"query": {"map_id": 0, "bounds": BOUNDS, "phase_mask": 1, "spawn_mask": 1,
                         "footprint_options": {"actor_height_yards": 2, "actor_radius_yards": 0.5}},
              "occupancy": {"access_anchors": []}, "footprints": {"candidates": [
                  {"id": "footprint-1", "bounds": dict(BOUNDS, max_x=40, max_y=40),
                   "center": {"x": 10, "y": 10, "z": 10},
                   "sampling": {"sample_ids": [row["id"] for row in samples]},
                   "assessment": {"geometrically_plausible": True, "mmap_supported": True}}]}}
    evidence = {"samples": samples, "sampling_cells": [
        {"id": "cell-1", "bounds": BOUNDS, "center_sample_id": samples[0]["id"]}]}
    return report, evidence


class ImmediateClient:
    def __init__(self, transform=None, available=True):
        self.transform, self.available, self.jobs = transform, available, []
        self.maximum_age = 30

    def clock(self):
        return 1000.2

    def readiness(self):
        return {"status": "available", "heartbeat": {"boot_id": "boot-one"}} if self.available else {
            "status": "unknown", "reason": "native adapter offline"}

    def query(self, payload):
        job = {**deepcopy(payload), "protocol": PROTOCOL, "request_id": f"job-{len(self.jobs)}",
               "boot_id": "boot-one", "created_at_epoch": 1000.0}
        reply = native_reply(job)
        if self.transform:
            self.transform(job, reply, len(self.jobs))
        self.jobs.append(job)
        return {"status": "available", "request": job, "reply": reply}


def validate_fixture(report, evidence, client=None, **options):
    return validate_region_runtime(report, evidence, client, actor={"kind": "creature", "guid": 42},
                                   anchor=(0, 0, 10.5), **options)


class RuntimeRegionTest(unittest.TestCase):
    def test_missing_actor_remains_unknown_despite_measured_site_blocker(self):
        report, evidence = region_fixture()
        def obstruct(job, reply, index):
            reply["points"][1]["dynamic_blocked"] = True
            reply["paths"][0]["actor_reachable"] = None
        result = validate_region_runtime(report, evidence, ImmediateClient(obstruct), actor=None,
                                         anchor=(0, 0, 10.5))
        self.assertIsNone(result["candidates"][0]["actor_reachable"])
        self.assertIs(result["candidates"][0]["dynamic_blocked"], True)

    def test_static_ceiling_hit_blocks_actor_without_becoming_dynamic_collision(self):
        report, evidence = region_fixture()
        def ceiling(job, reply, index):
            reply["points"][1]["static_headroom_blocked"] = True
        result = validate_fixture(report, evidence, ImmediateClient(ceiling))
        candidate = result["candidates"][0]
        self.assertIs(candidate["actor_reachable"], False)
        self.assertIs(candidate["static_headroom_blocked"], True)
        self.assertIs(candidate["dynamic_blocked"], False)

    def test_unknown_static_headroom_prevents_actor_footprint_acceptance(self):
        report, evidence = region_fixture()
        def ceiling(job, reply, index):
            reply["points"][1]["static_headroom_blocked"] = None
        result = validate_fixture(report, evidence, ImmediateClient(ceiling))
        self.assertIsNone(result["candidates"][0]["actor_reachable"])

    def test_complete_actor_footprint_preserves_exact_measured_ids_and_context(self):
        report, evidence = region_fixture()
        client = ImmediateClient()
        result = validate_fixture(report, evidence, client)
        candidate = result["candidates"][0]
        self.assertTrue(candidate["runtime_geometry_confirmed"])
        self.assertTrue(candidate["runtime_reachable"])
        self.assertTrue(candidate["actor_reachable"])
        self.assertFalse(candidate["dynamic_blocked"])
        self.assertTrue(candidate["complete_footprint_runtime_samples"])
        self.assertEqual(4, len(candidate["evidence_ids"]))
        self.assertEqual(42, candidate["context"]["actor"]["guid"])
        self.assertTrue(result["snapshot_only"])
        self.assertFalse(result["runtime_cached"])
        self.assertFalse(result["in_game_compared"])
        self.assertEqual(candidate, report["footprints"]["candidates"][0]["runtime_validation"])
        self.assertTrue(all(point["z"] == 10.5 for point in client.jobs[0]["points"]))

    def test_budgeted_partial_footprint_preserves_arrival_route_but_actor_is_unknown(self):
        report, evidence = region_fixture(20)
        result = validate_fixture(report, evidence, ImmediateClient(), max_points=16)
        candidate = result["candidates"][0]
        self.assertEqual(15, candidate["runtime_sample_count"])
        self.assertFalse(candidate["complete_footprint_runtime_samples"])
        self.assertIsNone(candidate["runtime_geometry_confirmed"])
        self.assertTrue(candidate["runtime_reachable"])
        self.assertIsNone(candidate["actor_reachable"])
        self.assertIsNone(candidate["dynamic_blocked"])

    def test_detour_polygon_route_alone_does_not_become_runtime_or_actor_access(self):
        report, evidence = region_fixture()
        def native_only(job, reply, index):
            for path in reply["paths"]:
                path["runtime_reachable"] = path["actor_reachable"] = None
        candidate = validate_fixture(report, evidence, ImmediateClient(native_only))["candidates"][0]
        self.assertIsNone(candidate["runtime_reachable"])
        self.assertIsNone(candidate["actor_reachable"])
        self.assertNotIn("runtime_reachable", candidate["classifications"])

    def test_dynamic_blocked_corner_and_clear_arrival_route_remain_distinct(self):
        report, evidence = region_fixture()
        def blocker(job, reply, index):
            next(row for row in reply["points"] if row["id"] == "p-2")["dynamic_blocked"] = True
        candidate = validate_fixture(report, evidence, ImmediateClient(blocker))["candidates"][0]
        self.assertTrue(candidate["dynamic_blocked"])
        self.assertTrue(candidate["arrival_route_reachable"])
        self.assertTrue(candidate["actor_route_reachable"])
        self.assertTrue(candidate["runtime_reachable"])
        self.assertFalse(candidate["actor_reachable"])
        self.assertIn("runtime_reachable", candidate["classifications"])
        self.assertIn("blocked_by_dynamic_collision", candidate["classifications"])

    def test_dynamic_blocked_path_is_unreachable_for_tested_actor(self):
        report, evidence = region_fixture()
        def blocker(job, reply, index):
            for path in reply["paths"]:
                path.update(dynamic_blocked=True, runtime_reachable=False, actor_reachable=False)
        candidate = validate_fixture(report, evidence, ImmediateClient(blocker))["candidates"][0]
        self.assertTrue(candidate["dynamic_blocked"])
        self.assertFalse(candidate["runtime_reachable"])
        self.assertFalse(candidate["actor_reachable"])

    def test_actor_negative_route_is_not_erased_by_unknown_footprint_point(self):
        report, evidence = region_fixture()
        def negative(job, reply, index):
            next(row for row in reply["points"] if row["id"] == "p-2")["geometry_confirmed"] = None
            for path in reply["paths"]:
                path["actor_reachable"] = False
        candidate = validate_fixture(report, evidence, ImmediateClient(negative))["candidates"][0]
        self.assertFalse(candidate["actor_route_reachable"])
        self.assertFalse(candidate["actor_reachable"])
        self.assertIsNone(candidate["runtime_geometry_confirmed"])

    def test_one_measured_geometry_failure_is_negative_even_when_remaining_samples_were_deferred(self):
        report, evidence = region_fixture(20)
        def mismatch(job, reply, index):
            next(row for row in reply["points"] if row["id"] == "p-2")["geometry_confirmed"] = False
        candidate = validate_fixture(report, evidence, ImmediateClient(mismatch), max_points=16)["candidates"][0]
        self.assertFalse(candidate["runtime_geometry_confirmed"])
        self.assertFalse(candidate["actor_reachable"])
        self.assertTrue(candidate["arrival_route_reachable"])

    def test_unknown_dynamic_collision_never_becomes_unblocked_actor_access(self):
        report, evidence = region_fixture()
        def unknown(job, reply, index):
            next(row for row in reply["points"] if row["id"] == "p-1")["dynamic_blocked"] = None
        candidate = validate_fixture(report, evidence, ImmediateClient(unknown))["candidates"][0]
        self.assertIsNone(candidate["dynamic_blocked"])
        self.assertIsNone(candidate["actor_reachable"])
        self.assertTrue(candidate["runtime_reachable"])

    def test_unconfigured_and_offline_adapters_leave_unknown_not_false_results(self):
        for client in (None, ImmediateClient(available=False)):
            report, evidence = region_fixture()
            result = validate_fixture(report, evidence, client)
            candidate = result["candidates"][0]
            self.assertEqual("unknown", result["status"])
            self.assertEqual([], result["jobs"])
            self.assertIsNone(candidate["runtime_geometry_confirmed"])
            self.assertIsNone(candidate["runtime_reachable"])
            self.assertIsNone(candidate["actor_reachable"])
            self.assertIsNone(candidate["dynamic_blocked"])
            self.assertEqual([], result["cells"][0]["evidence_ids"])

    def test_failed_native_job_does_not_turn_into_geometric_zero_or_success(self):
        report, evidence = region_fixture()
        class FailedClient(ImmediateClient):
            def query(self, payload):
                return {"status": "unknown", "reason": "grid unloaded"}
        candidate = validate_fixture(report, evidence, FailedClient())["candidates"][0]
        self.assertEqual(0, candidate["runtime_sample_count"])
        self.assertIsNone(candidate["runtime_geometry_confirmed"])
        self.assertIsNone(candidate["actor_reachable"])
        self.assertIn("grid unloaded", candidate["unknowns"])

    def test_server_restart_between_jobs_cannot_confirm_combined_footprint(self):
        report, evidence = region_fixture(130)
        def restart(job, reply, index):
            reply["boot_id"] = "boot-two" if index else "boot-one"
        client = ImmediateClient(restart)
        result = validate_fixture(report, evidence, client)
        self.assertEqual(2, len(result["jobs"]))
        candidate = result["candidates"][0]
        self.assertIsNone(candidate["runtime_geometry_confirmed"])
        self.assertIsNone(candidate["actor_reachable"])
        self.assertTrue(any("boot" in text.lower() or "restart" in text.lower()
                            for text in candidate["unknowns"]))

    def test_native_jobs_are_individually_bounded_and_keep_origin_for_cross_tile_paths(self):
        report, evidence = region_fixture(130)
        client = ImmediateClient()
        result = validate_fixture(report, evidence, client)
        self.assertEqual(2, len(client.jobs))
        for job in client.jobs:
            self.assertLessEqual(len(job["points"]), MAX_JOB_POINTS)
            self.assertLessEqual(len(job["paths"]), MAX_JOB_PATHS)
            ids = {row["id"] for row in job["points"]}
            self.assertIn("runtime-anchor", ids)
            self.assertTrue(all(path["from_sample_id"] in ids and path["to_sample_id"] in ids
                                for path in job["paths"]))
        self.assertTrue(result["candidates"][0]["complete_footprint_runtime_samples"])

    def test_anchor_and_runtime_budget_validation(self):
        report, evidence = region_fixture()
        for anchor in ((-1, 0, 10), (0, 0), (0, 0, True), (0, 0, float("nan"))):
            with self.subTest(anchor=anchor), self.assertRaises(ValueError):
                validate_region_runtime(report, evidence, anchor=anchor)
        for options in ({"max_points": 15}, {"max_points": 1025}, {"max_points": True},
                        {"instance_id": -1}, {"instance_id": True}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                validate_fixture(report, evidence, **options)

    def test_nonfinite_or_unknown_static_floors_are_not_native_point_queries(self):
        report, evidence = region_fixture()
        evidence["samples"][1]["z"] = None
        evidence["samples"][2]["z"] = float("nan")
        client = ImmediateClient()
        candidate = validate_fixture(report, evidence, client)["candidates"][0]
        self.assertFalse(candidate["complete_footprint_runtime_samples"])
        self.assertEqual({"runtime-anchor", "p-0"}, {row["id"] for row in client.jobs[0]["points"]})
        self.assertIsNone(candidate["actor_reachable"])


if __name__ == "__main__":
    unittest.main()
