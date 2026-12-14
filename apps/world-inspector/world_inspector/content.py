"""Bounded, SELECT-only inspection of AzerothCore's static world content.

The database records spawn origins, not current server objects. Event, pool,
phase and movement metadata help identify uncertainty; they do not prove that
a spawn is currently active or that a scripted region is unused.
"""

from collections import defaultdict
from decimal import Decimal
import math
from pathlib import Path
import re


TABLES = (
    "creature", "creature_template", "gameobject", "gameobject_template",
    "creature_addon", "creature_template_addon", "waypoint_data", "script_waypoint",
    "creature_queststarter", "creature_questender", "gameobject_queststarter", "gameobject_questender",
    "quest_template", "spawn_group", "spawn_group_template", "game_event_creature", "game_event_gameobject",
    "pool_creature", "pool_gameobject", "game_graveyard", "graveyard_zone", "smart_scripts", "creature_multispawn",
)

ROLE_FLAGS = (
    (0x00000002, "questgiver"), (0x00000070, "trainer"), (0x00000F80, "vendor"), (0x00001000, "repair"),
    (0x00002000, "flight_master"), (0x00004000, "spirit_healer"), (0x00010000, "innkeeper"),
    (0x00020000, "banker"), (0x00080000, "tabard_designer"), (0x00200000, "auctioneer"),
)

GO_TYPES = {
    0: "door", 1: "button", 2: "questgiver", 3: "chest_or_resource",
    5: "generic", 6: "trap", 8: "spell_focus", 10: "goober", 11: "transport",
    15: "map_object_transport", 17: "fishing_node", 22: "spellcaster", 25: "fishing_hole",
}


def _json_value(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return value


def _bucket(items=None, limit=None, status="available"):
    items = list(items or [])
    found = len(items)
    truncated = limit is not None and found > limit
    if limit is not None:
        items = items[:limit]
    return {
        "status": status,
        "items": items if status == "available" else None,
        "returned": len(items) if status == "available" else None,
        "truncated": truncated if status == "available" else None,
        "matched_at_least": found if status == "available" else None,
        "total": found if status == "available" and not truncated else None,
    }


class Content:
    """Inspect a configured world database without copying its credentials.

    A custom connection_factory is useful for testing and can be supplied by a
    caller with a separately provisioned read-only account. It accepts the same
    keyword arguments as pymysql.connect and returns a DB-API connection whose
    cursor yields dictionaries. The factory never receives query coordinates.
    """

    def __init__(self, config_path=None, *, connection_factory=None, timeout=3):
        self.config_path = Path(config_path) if config_path else None
        self.connection_factory = connection_factory
        self.timeout = max(1, min(10, int(timeout)))

    def _connect(self):
        if self.config_path is None:
            return None, "worldserver configuration not supplied"
        try:
            text = self.config_path.read_text(encoding="utf-8-sig")
            assignments = re.findall(
                r'^\s*WorldDatabaseInfo\s*=\s*"([^"\r\n]*)"\s*(?:#.*)?$', text, re.MULTILINE
            )
            if len(assignments) != 1:
                return None, "WorldDatabaseInfo must have exactly one quoted assignment"
            fields = assignments[0].split(";")
            if len(fields) != 5 or not fields[0] or not fields[2] or not fields[4]:
                return None, "WorldDatabaseInfo format unsupported"
            host, port, user, password, database = fields
            port = int(port)
            if not 1 <= port <= 65535:
                return None, "WorldDatabaseInfo port invalid"
        except (OSError, ValueError, UnicodeError):
            return None, "worldserver configuration unavailable or invalid"
        factory = self.connection_factory
        kwargs = dict(
            host=host, port=port, user=user, password=password, database=database,
            autocommit=False, connect_timeout=self.timeout, read_timeout=self.timeout, write_timeout=self.timeout,
        )
        if factory is None:
            try:
                import pymysql
            except ImportError:
                return None, "optional pymysql dependency unavailable"
            kwargs["cursorclass"] = pymysql.cursors.DictCursor
            factory = pymysql.connect
        try:
            return factory(**kwargs), None
        except Exception:
            # Connector exception strings can include an account name or secret.
            return None, "world database connection unavailable"

    @staticmethod
    def _select(connection, sql, params=()):
        if not sql.lstrip().upper().startswith("SELECT "):
            raise ValueError("content inspection accepts SELECT statements only")
        with connection.cursor() as cursor:
            cursor.execute(sql, tuple(params))
            return [{key: _json_value(value) for key, value in row.items()} for row in cursor.fetchall()]

    @staticmethod
    def _validation(map_id, x, y, z, radius, phase_mask, spawn_mask, limit):
        for name, value in (("map_id", map_id), ("phase_mask", phase_mask), ("spawn_mask", spawn_mask)):
            if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 0xFFFFFFFF:
                raise ValueError(f"{name} must be an unsigned integer")
        if phase_mask == 0 or spawn_mask == 0:
            raise ValueError("phase_mask and spawn_mask must be nonzero")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
            raise ValueError("limit must be an integer between 1 and 500")
        values = (x, y, radius) if z is None else (x, y, z, radius)
        if any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
               for value in values):
            raise ValueError("coordinates and radius must be finite numbers")
        if not 0 < radius <= 2000:
            raise ValueError("radius must be greater than zero and at most 2000 yards")

    def inspect(self, map_id, x, y, z=None, radius=100, phase_mask=1, spawn_mask=1, limit=100):
        self._validation(map_id, x, y, z, radius, phase_mask, spawn_mask, limit)
        result = {
            "status": "unknown",
            "source": "AzerothCore static world database",
            "provenance": {"config_path": str(self.config_path) if self.config_path else None},
            "query": {
                "map_id": map_id, "x": x, "y": y, "z": z, "radius_yards": radius,
                "phase_mask": phase_mask, "spawn_mask": spawn_mask, "limit_per_kind": limit,
                "distance_metric": "horizontal XY circle; all height layers retained",
            },
            "creatures": _bucket(status="unknown"),
            "gameobjects": _bucket(status="unknown"),
            "graveyards": _bucket(status="unknown"),
            "patrols": _bucket(status="unknown"),
            "quest_hubs": _bucket(status="unknown"),
            "limitations": [
                "Spawn coordinates are static origins; current position, despawn and event activity are unknown.",
                "Phase and spawn masks are filtered; event/pool memberships do not prove current visibility.",
                "Stored zoneId/areaId may be zero or stale; resolve geography from map/DBC/collision data.",
                "Script and quest hints are incomplete; no result proves an area is free of gameplay.",
                "Patrol points cover linked waypoint_data routes; script_waypoint, SmartAI paths, random wander, "
                "summons and transport routes require additional analysis.",
                "game_graveyard supplements WorldSafeLocs.dbc; its absence does not mean no graveyard.",
            ],
        }
        connection, error = self._connect()
        if connection is None:
            result["reason"] = error
            return result
        try:
            with connection.cursor() as cursor:
                cursor.execute("SET SESSION TRANSACTION READ ONLY")
                cursor.execute("SET SESSION MAX_EXECUTION_TIME = %s", (self.timeout * 1000,))
                cursor.execute("START TRANSACTION READ ONLY")
            columns = self._select(
                connection,
                "SELECT TABLE_NAME AS table_name, COLUMN_NAME AS column_name FROM information_schema.columns "
                "WHERE table_schema=DATABASE() AND TABLE_NAME IN (" + ",".join(["%s"] * len(TABLES)) + ")",
                TABLES,
            )
            schema = defaultdict(set)
            for row in columns:
                schema[row["table_name"].lower()].add(row["column_name"].lower())
            result["provenance"]["tables_available"] = sorted(schema)
            result["metadata_availability"] = {
                "quests": all({"id", "quest"} <= schema[table]
                              for table in ("creature_queststarter", "creature_questender",
                                            "gameobject_queststarter", "gameobject_questender")),
                "quest_objectives": {"id", "requirednpcorgo1"} <= schema["quest_template"],
                "waypoints": {"id", "position_x", "position_y", "position_z"} <= schema["waypoint_data"],
                "spawn_groups": {"groupid", "spawntype", "spawnid"} <= schema["spawn_group"],
                "events": all({"guid", "evententry"} <= schema[table]
                              for table in ("game_event_creature", "game_event_gameobject")),
                "pools": all({"guid", "pool_entry"} <= schema[table] for table in ("pool_creature", "pool_gameobject")),
                "smart_scripts": {"entryorguid", "source_type"} <= schema["smart_scripts"],
            }
            for kind, table in (("creatures", "creature"), ("gameobjects", "gameobject")):
                essential = {"guid", "id", "map", "position_x", "position_y", "position_z", "phasemask",
                             "spawnmask"}
                if not essential <= schema[table]:
                    result[kind]["reason"] = "spawn table or required coordinate/mask columns unavailable"
                    continue
                rows = self._nearby(connection, schema, table, map_id, x, y, radius, phase_mask, spawn_mask, limit)
                result[kind] = _bucket(rows, limit)
                self._enrich(connection, schema, table, result[kind]["items"], limit)
                for row in result[kind]["items"]:
                    row["distance_xy_yards"] = round(math.hypot(row["x"] - x, row["y"] - y), 3)
                    row["delta_z_yards"] = None if z is None else round(row["z"] - z, 3)
                    row.pop("distance_squared", None)
            self._graveyards(connection, schema, result, map_id, x, y, radius, limit)
            self._patrols(connection, schema, result, map_id, x, y, radius, phase_mask, spawn_mask, limit)
            self._quest_hubs(result, limit)
            result["status"] = "available" if all(result[key]["status"] == "available"
                                                   for key in ("creatures", "gameobjects")) else "partial"
        except Exception:
            # Do not pass through connector SQL or config error messages.
            result["status"] = "unknown"
            result["reason"] = "world database inspection failed; no absence conclusion can be drawn"
            for key in ("creatures", "gameobjects", "graveyards", "patrols", "quest_hubs"):
                result[key] = _bucket(status="unknown")
        finally:
            try:
                connection.rollback()
            except Exception:
                pass
            try:
                connection.close()
            except Exception:
                pass
        return result

    def _nearby(self, connection, schema, table, map_id, x, y, radius, phase_mask, spawn_mask, limit):
        creature = table == "creature"
        template = table + "_template"
        projection = [
            "s.guid", "s.id AS entry", "s.map AS map_id", "s.position_x AS x", "s.position_y AS y",
            "s.position_z AS z", "s.phaseMask AS phase_mask", "s.spawnMask AS spawn_mask",
        ]
        extra = {"orientation": "orientation", "zoneid": "stored_zone_id", "areaid": "stored_area_id",
                 "scriptname": "spawn_script", "spawntimesecs": "respawn_seconds"}
        if creature:
            extra.update({"movementtype": "movement_type", "wander_distance": "wander_distance",
                          "createobject": "create_object"})
        else:
            extra.update({f"rotation{i}": f"rotation{i}" for i in range(4)})
        projection.extend(f"s.`{column}` AS `{alias}`" for column, alias in extra.items() if column in schema[table])
        join = ""
        if "entry" in schema[template]:
            join = f" LEFT JOIN {template} t ON t.entry=s.id"
            extras = {"name": "name", "scriptname": "template_script", "ainame": "ai_name"}
            if creature:
                extras.update({"minlevel": "min_level", "maxlevel": "max_level", "rank": "rank",
                               "faction": "faction", "killcredit1": "kill_credit1", "killcredit2": "kill_credit2"})
            else:
                extras.update({"type": "type", "displayid": "display_id", "size": "size"})
            projection.extend(f"t.`{column}` AS `{alias}`"
                              for column, alias in extras.items() if column in schema[template])
            if creature and "npcflag" in schema[template]:
                flag = "COALESCE(NULLIF(s.npcflag,0),t.npcflag)" if "npcflag" in schema[table] else "t.npcflag"
                projection.append(flag + " AS npc_flags")
        projection.append("((s.position_x-%s)*(s.position_x-%s)+(s.position_y-%s)*(s.position_y-%s)) "
                          "AS distance_squared")
        sql = (
            "SELECT " + ", ".join(projection) + f" FROM {table} s" + join +
            " WHERE s.map=%s AND s.position_x BETWEEN %s AND %s AND s.position_y BETWEEN %s AND %s"
            " AND (s.phaseMask & %s)<>0 AND (s.spawnMask & %s)<>0"
            " HAVING distance_squared <= %s ORDER BY distance_squared, s.guid LIMIT %s"
        )
        rows = self._select(connection, sql, (x, x, y, y, map_id, x - radius, x + radius, y - radius, y + radius,
                                              phase_mask, spawn_mask, radius * radius, limit + 1))
        for row in rows:
            if creature:
                row["roles"] = [name for flag, name in ROLE_FLAGS if int(row.get("npc_flags") or 0) & flag]
            else:
                row["roles"] = [GO_TYPES.get(row.get("type"), "unknown_gameobject_type")]
        return rows

    def _enrich(self, connection, schema, table, items, limit):
        if not items:
            return
        by_guid = {row["guid"]: row for row in items}
        by_entry = defaultdict(list)
        for row in items:
            by_entry[row["entry"]].append(row)
            for field in ("quests_started", "quests_ended", "quest_objectives", "spawn_groups", "events", "pools"):
                row[field] = []
            row["script_hints"] = [value for value in (row.get("spawn_script"), row.get("template_script"),
                                                       row.get("ai_name")) if value]
        entries = tuple(sorted(by_entry))
        guids = tuple(sorted(by_guid))
        entry_marks = ",".join(["%s"] * len(entries))
        guid_marks = ",".join(["%s"] * len(guids))
        hint_limit = min(10000, limit * 20 + 1)
        for suffix, field in (("queststarter", "quests_started"), ("questender", "quests_ended")):
            relation = table + "_" + suffix
            if {"id", "quest"} <= schema[relation]:
                rows = self._select(connection, f"SELECT id,quest FROM {relation} WHERE id IN ({entry_marks}) "
                                    "ORDER BY id,quest LIMIT %s", entries + (hint_limit,))
                for row in rows:
                    for item in by_entry[row["id"]]:
                        item[field].append(row["quest"])
                self._hint_truncation(items, field, rows, hint_limit)
        objective_columns = [f"requirednpcorgo{i}" for i in range(1, 5)
                             if f"requirednpcorgo{i}" in schema["quest_template"]]
        if objective_columns and "id" in schema["quest_template"]:
            # AzerothCore represents GameObject objectives by a negative entry.
            objective_targets = defaultdict(list)
            for item in items:
                credits = {item["entry"]}
                if table == "creature":
                    credits.update(int(item.get(key) or 0) for key in ("kill_credit1", "kill_credit2"))
                for entry in credits - {0}:
                    objective_targets[entry if table == "creature" else -entry].append(item)
            objective_entries = tuple(sorted(objective_targets))
            objective_marks = ",".join(["%s"] * len(objective_entries))
            predicates = [f"{column} IN ({objective_marks})" for column in objective_columns]
            names = ",".join(["ID AS quest_id"] + [f"{column} AS {column}" for column in objective_columns])
            params = objective_entries * len(objective_columns) + (hint_limit,)
            rows = self._select(connection, f"SELECT {names} FROM quest_template WHERE " + " OR ".join(predicates) +
                                " ORDER BY ID LIMIT %s", params)
            for row in rows:
                for column in objective_columns:
                    for item in objective_targets.get(int(row[column]), []):
                        if row["quest_id"] not in item["quest_objectives"]:
                            item["quest_objectives"].append(row["quest_id"])
            self._hint_truncation(items, "quest_objectives", rows, hint_limit)
        for relation, field, column in (("game_event_" + table, "events", "eventEntry"),
                                         ("pool_" + table, "pools", "pool_entry")):
            if {"guid", column.lower()} <= schema[relation]:
                rows = self._select(connection, f"SELECT guid,{column} AS value FROM {relation} "
                                    f"WHERE guid IN ({guid_marks}) ORDER BY guid,{column} LIMIT %s",
                                    guids + (hint_limit,))
                for row in rows:
                    by_guid[row["guid"]][field].append(row["value"])
                self._hint_truncation(items, field, rows, hint_limit)
        if {"groupid", "spawntype", "spawnid"} <= schema["spawn_group"]:
            spawn_type = 0 if table == "creature" else 1
            rows = self._select(connection, "SELECT groupId AS group_id,spawnId AS guid FROM spawn_group "
                                f"WHERE spawnType=%s AND spawnId IN ({guid_marks}) ORDER BY spawnId,groupId LIMIT %s",
                                (spawn_type,) + guids + (hint_limit,))
            for row in rows:
                by_guid[row["guid"]]["spawn_groups"].append(row["group_id"])
            self._hint_truncation(items, "spawn_groups", rows, hint_limit)
        if table == "creature":
            self._waypoint_hints(connection, schema, items, entries, guids, entry_marks, guid_marks, hint_limit)
            if {"spawnid", "entry"} <= schema["creature_multispawn"]:
                rows = self._select(connection, "SELECT spawnId AS guid,entry FROM creature_multispawn "
                                    f"WHERE spawnId IN ({guid_marks}) ORDER BY spawnId,entry LIMIT %s",
                                    guids + (hint_limit,))
                for row in rows:
                    by_guid[row["guid"]].setdefault("alternative_entries", []).append(row["entry"])
                self._hint_truncation(items, "alternative_entries", rows, hint_limit)
        if {"entryorguid", "source_type"} <= schema["smart_scripts"]:
            source_type = 0 if table == "creature" else 1
            rows = self._select(connection, "SELECT entryorguid,COUNT(*) AS rows_count FROM smart_scripts "
                                f"WHERE source_type=%s AND (entryorguid IN ({entry_marks}) "
                                f"OR entryorguid IN ({guid_marks})) GROUP BY entryorguid LIMIT %s",
                                (source_type,) + entries + tuple(-guid for guid in guids) + (hint_limit,))
            for row in rows:
                targets = by_entry.get(row["entryorguid"], []) if row["entryorguid"] > 0 else [
                    by_guid[-row["entryorguid"]]
                ]
                for item in targets:
                    item["script_hints"].append({"smart_script_key": row["entryorguid"],
                                                  "rows": row["rows_count"]})

    @staticmethod
    def _hint_truncation(items, field, rows, limit):
        if len(rows) >= limit:
            for item in items:
                item.setdefault("possibly_truncated_metadata", []).append(field)

    def _waypoint_hints(self, connection, schema, items, entries, guids, entry_marks, guid_marks, hint_limit):
        spawn_paths, template_paths = {}, {}
        for table, key, values, marks, output in (
            ("creature_addon", "guid", guids, guid_marks, spawn_paths),
            ("creature_template_addon", "entry", entries, entry_marks, template_paths),
        ):
            if {key, "path_id"} <= schema[table]:
                rows = self._select(connection, f"SELECT {key},path_id FROM {table} WHERE {key} IN ({marks}) "
                                    "LIMIT %s", values + (hint_limit,))
                output.update((row[key], row["path_id"]) for row in rows)
        for item in items:
            # A spawn-addon record overrides the entire template-addon record.
            item["waypoint_path_id"] = spawn_paths.get(item["guid"], template_paths.get(item["entry"], 0))
        paths = tuple(sorted({item["waypoint_path_id"] for item in items if item["waypoint_path_id"]}))
        required = {"id", "position_x", "position_y", "position_z"}
        if not paths or not required <= schema["waypoint_data"]:
            return
        marks = ",".join(["%s"] * len(paths))
        rows = self._select(
            connection,
            "SELECT id AS path_id,COUNT(*) AS points,MIN(position_x) AS min_x,MAX(position_x) AS max_x,"
            "MIN(position_y) AS min_y,MAX(position_y) AS max_y,MIN(position_z) AS min_z,MAX(position_z) AS max_z "
            f"FROM waypoint_data WHERE id IN ({marks}) GROUP BY id LIMIT %s",
            paths + (hint_limit,),
        )
        bounds = {row["path_id"]: row for row in rows}
        for item in items:
            item["waypoint_bounds"] = bounds.get(item["waypoint_path_id"])

    def _graveyards(self, connection, schema, result, map_id, x, y, radius, limit):
        if not {"id", "map", "x", "y", "z"} <= schema["game_graveyard"]:
            return
        rows = self._select(
            connection,
            "SELECT ID AS id,Map AS map_id,x,y,z,((x-%s)*(x-%s)+(y-%s)*(y-%s)) AS distance_squared "
            "FROM game_graveyard WHERE Map=%s AND x BETWEEN %s AND %s AND y BETWEEN %s AND %s "
            "HAVING distance_squared<=%s ORDER BY distance_squared,ID LIMIT %s",
            (x, x, y, y, map_id, x - radius, x + radius, y - radius, y + radius, radius * radius, limit + 1),
        )
        result["graveyards"] = _bucket(rows, limit)
        items = result["graveyards"]["items"]
        by_id = {row["id"]: row for row in items}
        for row in items:
            row["distance_xy_yards"] = round(math.sqrt(row.pop("distance_squared")), 3)
            row["zone_links"] = []
        if items and {"id", "ghostzone", "faction"} <= schema["graveyard_zone"]:
            marks = ",".join(["%s"] * len(items))
            links = self._select(connection, "SELECT ID AS id,GhostZone AS zone_id,Faction AS faction "
                                 f"FROM graveyard_zone WHERE ID IN ({marks}) ORDER BY ID,GhostZone LIMIT %s",
                                 tuple(by_id) + (min(10000, limit * 20 + 1),))
            for row in links:
                by_id[row["id"]]["zone_links"].append({"zone_id": row["zone_id"], "faction": row["faction"]})

    def _patrols(self, connection, schema, result, map_id, x, y, radius, phase_mask, spawn_mask, limit):
        required = {"id", "point", "position_x", "position_y", "position_z"}
        creature_required = {"guid", "id", "map", "phasemask", "spawnmask"}
        if not required <= schema["waypoint_data"] or not creature_required <= schema["creature"]:
            return
        joins = []
        if {"guid", "path_id"} <= schema["creature_addon"]:
            joins.append((" JOIN creature_addon a ON a.path_id=w.id JOIN creature c ON c.guid=a.guid", "", "spawn"))
        if {"entry", "path_id"} <= schema["creature_template_addon"]:
            # A spawn addon overrides even a zero path_id in the template addon.
            exclusion = ""
            if "guid" in schema["creature_addon"]:
                exclusion = " AND NOT EXISTS(SELECT 1 FROM creature_addon own WHERE own.guid=c.guid)"
            joins.append((" JOIN creature_template_addon a ON a.path_id=w.id JOIN creature c ON c.id=a.entry",
                          exclusion, "template"))
        if not joins:
            return
        nearby = []
        for join, exclusion, source in joins:
            rows = self._select(
                connection,
                "SELECT c.guid AS owner_guid,c.id AS owner_entry,w.id AS path_id,w.point AS point,"
                "w.position_x AS x,w.position_y AS y,w.position_z AS z,"
                "((w.position_x-%s)*(w.position_x-%s)+(w.position_y-%s)*(w.position_y-%s)) AS distance_squared "
                "FROM waypoint_data w" + join +
                " WHERE c.map=%s AND w.position_x BETWEEN %s AND %s AND w.position_y BETWEEN %s AND %s"
                " AND (c.phaseMask & %s)<>0 AND (c.spawnMask & %s)<>0" + exclusion +
                " HAVING distance_squared<=%s ORDER BY distance_squared,w.id,w.point,c.guid LIMIT %s",
                (x, x, y, y, map_id, x - radius, x + radius, y - radius, y + radius,
                 phase_mask, spawn_mask, radius * radius, limit + 1),
            )
            for row in rows:
                row["path_source"] = source
                row["interpretation"] = "configured waypoint route point; current patrol activity unknown"
            nearby.extend(rows)
        nearby.sort(key=lambda row: (row["distance_squared"], row["path_id"], row["point"], row["owner_guid"]))
        result["patrols"] = _bucket(nearby, limit)
        for row in result["patrols"]["items"]:
            row["distance_xy_yards"] = round(math.sqrt(row.pop("distance_squared")), 3)

    @staticmethod
    def _quest_hubs(result, limit):
        hubs = []
        for kind in ("creatures", "gameobjects"):
            for item in result[kind].get("items") or []:
                if item["quests_started"] or item["quests_ended"]:
                    hubs.append({
                        "kind": kind, "guid": item["guid"], "entry": item["entry"], "name": item.get("name"),
                        "x": item["x"], "y": item["y"], "z": item["z"],
                        "distance_xy_yards": item["distance_xy_yards"],
                        "quests_started": item["quests_started"], "quests_ended": item["quests_ended"],
                        "interpretation": "quest endpoint; settlement/hub is an inference requiring region analysis",
                    })
        hubs.sort(key=lambda row: row["distance_xy_yards"])
        relations = result["metadata_availability"]["quests"]
        status = "available" if relations and all(result[kind]["status"] == "available"
                                                 for kind in ("creatures", "gameobjects")) else "unknown"
        result["quest_hubs"] = _bucket(hubs, limit, status)
        if status == "available" and any(result[kind]["truncated"] for kind in ("creatures", "gameobjects")):
            result["quest_hubs"]["possibly_incomplete"] = True
            result["quest_hubs"]["total"] = None
