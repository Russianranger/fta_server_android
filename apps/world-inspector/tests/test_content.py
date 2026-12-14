"""Checks the content reader's safety boundary and spatial result semantics."""

import json
from pathlib import Path
import tempfile
import unittest

from world_inspector.content import Content


class Cursor:
    def __init__(self, connection):
        self.connection = connection
        self.rows = []

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def execute(self, sql, params=()):
        self.connection.queries.append((sql, params))
        self.rows = self.connection.results(sql, params)

    def fetchall(self):
        return self.rows


class Connection:
    def __init__(self, results):
        self.results = results
        self.queries = []
        self.rolled_back = False
        self.closed = False

    def cursor(self):
        return Cursor(self)

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


def schema_rows():
    tables = {
        "creature": "guid id map position_x position_y position_z phaseMask spawnMask npcflag",
        "creature_template": "entry name npcflag",
        "gameobject": "guid id map position_x position_y position_z phaseMask spawnMask",
        "gameobject_template": "entry name type",
        "creature_queststarter": "id quest", "creature_questender": "id quest",
        "gameobject_queststarter": "id quest", "gameobject_questender": "id quest",
        "quest_template": "ID RequiredNpcOrGo1 RequiredNpcOrGo2",
        "game_graveyard": "ID Map x y z", "graveyard_zone": "ID GhostZone Faction",
    }
    return [{"table_name": table, "column_name": column}
            for table, columns in tables.items() for column in columns.split()]


def creature(guid, x=5, y=0, z=100):
    return {"guid": guid, "entry": 42, "map_id": 0, "x": x, "y": y, "z": z,
            "phase_mask": 1, "spawn_mask": 1, "name": "Inspector NPC", "npc_flags": 0x2082,
            "distance_squared": x * x + y * y}


def gameobject():
    return {"guid": 8, "entry": 55, "map_id": 0, "x": 6, "y": 8, "z": 150,
            "phase_mask": 1, "spawn_mask": 1, "name": "Quest cache", "type": 3, "distance_squared": 100}


class ContentTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.config = Path(self.directory.name) / "worldserver.conf"
        self.config.write_text('WorldDatabaseInfo = "127.0.0.1;3306;private_user;secret_value;acore_world"\n',
                               encoding="utf-8")

    def tearDown(self):
        self.directory.cleanup()

    def factory(self, results):
        connection = Connection(results)
        kwargs_seen = {}

        def connect(**kwargs):
            kwargs_seen.update(kwargs)
            return connection

        return Content(self.config, connection_factory=connect), connection, kwargs_seen

    @staticmethod
    def default_results(sql, params):
        if "information_schema.columns" in sql:
            return schema_rows()
        if "FROM creature s" in sql:
            return [creature(1)]
        if "FROM gameobject s" in sql:
            return [gameobject()]
        if "FROM creature_queststarter" in sql:
            return [{"id": 42, "quest": 99}]
        if "FROM quest_template" in sql:
            return [{"quest_id": 77, "requirednpcorgo1": 42, "requirednpcorgo2": -55}]
        return []

    def test_read_only_transaction_masks_and_parameterized_geometry(self):
        reader, connection, kwargs = self.factory(self.default_results)
        result = reader.inspect(0, 0.0, 0.0, z=120, radius=100, phase_mask=3, spawn_mask=5)
        self.assertEqual("available", result["status"])
        self.assertFalse(kwargs["autocommit"])
        self.assertTrue(connection.rolled_back)
        self.assertTrue(connection.closed)
        statements = [sql for sql, _ in connection.queries]
        self.assertEqual("SET SESSION TRANSACTION READ ONLY", statements[0])
        self.assertEqual("START TRANSACTION READ ONLY", statements[2])
        self.assertTrue(all(sql.startswith(("SELECT ", "SET SESSION ", "START TRANSACTION READ ONLY"))
                            for sql in statements))
        sql, params = next((sql, params) for sql, params in connection.queries if "FROM creature s" in sql)
        self.assertIn("(s.phaseMask & %s)<>0", sql)
        self.assertIn("(s.spawnMask & %s)<>0", sql)
        self.assertIn("HAVING distance_squared <= %s", sql)
        self.assertEqual((3, 5, 10000, 101), params[-4:])
        row = result["creatures"]["items"][0]
        self.assertEqual(["questgiver", "vendor", "flight_master"], row["roles"])
        self.assertEqual(-20, row["delta_z_yards"])
        self.assertEqual(5, row["distance_xy_yards"])
        self.assertEqual([99], row["quests_started"])
        self.assertEqual([77], row["quest_objectives"])
        self.assertEqual([77], result["gameobjects"]["items"][0]["quest_objectives"])
        self.assertEqual(1, result["quest_hubs"]["returned"])
        output = json.dumps(result)
        self.assertNotIn("secret_value", output)
        self.assertNotIn("private_user", output)

    def test_limit_reports_unknown_total_and_retains_other_layers(self):
        def results(sql, params):
            if "FROM creature s" in sql:
                return [creature(1, z=-300), creature(2, x=6, z=900)]
            return self.default_results(sql, params)

        reader, _, _ = self.factory(results)
        result = reader.inspect(0, 0, 0, z=20, limit=1)
        bucket = result["creatures"]
        self.assertTrue(bucket["truncated"])
        self.assertIsNone(bucket["total"])
        self.assertEqual(2, bucket["matched_at_least"])
        self.assertEqual(-300, bucket["items"][0]["z"])
        self.assertTrue(result["quest_hubs"]["possibly_incomplete"])

    def test_unavailable_database_is_unknown_not_empty(self):
        result = Content().inspect(0, 0, 0)
        self.assertEqual("unknown", result["status"])
        self.assertIsNone(result["creatures"]["items"])
        self.assertIsNone(result["creatures"]["total"])

    def test_connection_error_does_not_echo_credentials(self):
        def failing(**kwargs):
            raise RuntimeError("private_user secret_value SQL connection failed")

        result = Content(self.config, connection_factory=failing).inspect(0, 0, 0)
        self.assertEqual("unknown", result["status"])
        self.assertNotIn("secret_value", json.dumps(result))
        self.assertNotIn("private_user", json.dumps(result))

    def test_query_error_rolls_back_and_sanitizes_partial_results(self):
        def results(sql, params):
            if "FROM gameobject s" in sql:
                raise RuntimeError("secret_value")
            return self.default_results(sql, params)

        reader, connection, _ = self.factory(results)
        result = reader.inspect(0, 0, 0)
        self.assertEqual("unknown", result["status"])
        self.assertIsNone(result["creatures"]["items"])
        self.assertTrue(connection.rolled_back)
        self.assertTrue(connection.closed)
        self.assertNotIn("secret_value", json.dumps(result))

    def test_invalid_coordinates_limits_and_masks_rejected_before_connection(self):
        def failing(**kwargs):
            self.fail("invalid requests must not connect")

        reader = Content(self.config, connection_factory=failing)
        for kwargs in ({"x": float("nan")}, {"radius": 2001}, {"radius": 0}, {"phase_mask": 0},
                       {"spawn_mask": -1}, {"limit": 501}, {"map_id": "0"}, {"z": float("inf")}):
            args = {"map_id": 0, "x": 0, "y": 0, **kwargs}
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                reader.inspect(**args)

    def test_missing_schema_reports_partial_and_unknown_absence(self):
        def results(sql, params):
            if "information_schema.columns" in sql:
                return [row for row in schema_rows() if row["table_name"] != "creature"]
            return self.default_results(sql, params)

        reader, _, _ = self.factory(results)
        result = reader.inspect(0, 0, 0)
        self.assertEqual("partial", result["status"])
        self.assertEqual("unknown", result["creatures"]["status"])
        self.assertEqual("unknown", result["quest_hubs"]["status"])
        self.assertIsNone(result["quest_hubs"]["items"])

    def test_select_gate_rejects_mutation(self):
        with self.assertRaises(ValueError):
            Content._select(None, "DELETE FROM creature")

    def test_route_crossing_area_includes_owner_outside_spawn_radius(self):
        def results(sql, params):
            if "information_schema.columns" in sql:
                rows = schema_rows()
                for table, columns in {
                    "waypoint_data": "id point position_x position_y position_z",
                    "creature_addon": "guid path_id", "creature_template_addon": "entry path_id",
                }.items():
                    rows.extend({"table_name": table, "column_name": column} for column in columns.split())
                return rows
            if "FROM waypoint_data w JOIN creature_addon" in sql:
                return [{"owner_guid": 9999, "owner_entry": 777, "path_id": 888, "point": 4,
                         "x": 3, "y": 4, "z": 20, "distance_squared": 25}]
            return self.default_results(sql, params)

        reader, connection, _ = self.factory(results)
        result = reader.inspect(0, 0, 0, radius=100)
        self.assertEqual("available", result["patrols"]["status"])
        self.assertEqual(9999, result["patrols"]["items"][0]["owner_guid"])
        self.assertEqual(5, result["patrols"]["items"][0]["distance_xy_yards"])
        fallback = next(sql for sql, _ in connection.queries
                        if "FROM waypoint_data w JOIN creature_template_addon" in sql)
        self.assertIn("NOT EXISTS(SELECT 1 FROM creature_addon", fallback)

    def test_kill_credit_proxy_is_included_in_quest_objective_query(self):
        def results(sql, params):
            if "FROM creature s" in sql:
                return [{**creature(1), "kill_credit1": 43}]
            if "FROM quest_template" in sql and 43 in params:
                return [{"quest_id": 44, "requirednpcorgo1": 43, "requirednpcorgo2": 0}]
            return self.default_results(sql, params)

        reader, _, _ = self.factory(results)
        result = reader.inspect(0, 0, 0)
        self.assertEqual([44], result["creatures"]["items"][0]["quest_objectives"])


if __name__ == "__main__":
    unittest.main()
