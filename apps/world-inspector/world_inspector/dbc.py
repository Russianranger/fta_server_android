"""Small WDBC adapter for the exact 3.3.5 tables used by the inspector.

Field indices follow this checkout's DBCStructure.h/DBCfmt.h. No client archives
are parsed; the server's already extracted DBCs are the source of truth.
"""

import hashlib
import math
import struct
from pathlib import Path


class DbcError(ValueError):
    pass


class Table:
    def __init__(self, path, fields):
        self.path = Path(path)
        data = self.path.read_bytes()
        if len(data) < 20:
            raise DbcError(f"Truncated DBC header: {self.path.name}")
        magic, count, actual_fields, size, strings = struct.unpack_from("<4s4I", data)
        if magic != b"WDBC" or actual_fields != fields or size != fields * 4:
            raise DbcError(f"Unsupported DBC layout: {self.path.name}")
        if len(data) != 20 + count * size + strings:
            raise DbcError(f"Invalid DBC size: {self.path.name}")
        self.rows = list(struct.iter_unpack("<" + "I" * fields, data[20:20 + count * size]))
        self.pool = data[20 + count * size:]
        self.provenance = {"path": str(self.path), "sha256": hashlib.sha256(data).hexdigest()}

    def string(self, offset):
        if not 0 <= offset < len(self.pool):
            raise DbcError(f"Invalid DBC string offset: {self.path.name}")
        end = self.pool.find(b"\0", offset)
        if end == -1:
            raise DbcError(f"Unterminated DBC string: {self.path.name}")
        return self.pool[offset:end].decode("utf-8", "replace")

    def localized(self, row, first):
        return next((self.string(offset) for offset in row[first:first + 16] if offset), "")


def as_float(value):
    result = struct.unpack("<f", struct.pack("<I", value))[0]
    if not math.isfinite(result):
        raise DbcError("Nonfinite DBC coordinate or dimension")
    return result


class DbcCatalog:
    def __init__(self, data_dir):
        self.root = Path(data_dir) / "dbc"
        self.errors = []
        self.sources = []
        self.maps = self._load("Map.dbc", 66, self._map)
        self.areas = self._load("AreaTable.dbc", 36, self._area)
        self.liquids = self._load("LiquidType.dbc", 45, self._liquid)
        self.wmo_areas = self._load("WMOAreaTable.dbc", 28, self._wmo)
        self.taxis = self._load("TaxiNodes.dbc", 24, self._taxi)
        self.graveyards = self._load("WorldSafeLocs.dbc", 22, self._graveyard)
        self.triggers = self._load("AreaTrigger.dbc", 10, self._trigger)

    def _load(self, name, fields, convert):
        try:
            table = Table(self.root / name, fields)
            result = dict(convert(row, table) for row in table.rows)
            self.sources.append(table.provenance)
            return result
        except (OSError, DbcError, IndexError) as error:
            self.errors.append({"source": name, "error": str(error)})
            return {}

    @staticmethod
    def _map(row, table):
        return row[0], {"id": row[0], "name": table.localized(row, 5), "internal_name": table.string(row[1]),
                        "type": row[2], "linked_zone": row[22], "expansion": row[63]}

    @staticmethod
    def _area(row, table):
        return row[0], {"id": row[0], "map_id": row[1], "parent_zone_id": row[2], "flags": row[4],
                        "name": table.localized(row, 11), "level": row[10], "liquid_overrides": list(row[29:33])}

    @staticmethod
    def _liquid(row, table):
        return row[0], {"id": row[0], "name": table.string(row[1]), "type": row[3], "spell_id": row[5]}

    @staticmethod
    def _wmo(row, table):
        return tuple(row[1:4]), {"id": row[0], "flags": row[9], "area_id": row[10]}

    @staticmethod
    def _taxi(row, table):
        return row[0], {"id": row[0], "map_id": row[1], "position": [as_float(v) for v in row[2:5]],
                        "name": table.localized(row, 5), "source": "TaxiNodes.dbc"}

    @staticmethod
    def _graveyard(row, table):
        return row[0], {"id": row[0], "map_id": row[1], "position": [as_float(v) for v in row[2:5]],
                        "name": table.localized(row, 5), "source": "WorldSafeLocs.dbc",
                        "availability": "DBC safe location; graveyard link and team must also be checked"}

    @staticmethod
    def _trigger(row, table):
        return row[0], {"id": row[0], "map_id": row[1], "position": [as_float(v) for v in row[2:5]],
                        "radius": as_float(row[5]), "box_dimensions": [as_float(v) for v in row[6:9]],
                        "orientation": as_float(row[9]), "source": "AreaTrigger.dbc",
                        "meaning": "Trigger geometry; destination/script requires database or runtime context"}

    def area_context(self, map_id, terrain_area_id, surface=None):
        area_id = terrain_area_id or self.maps.get(map_id, {}).get("linked_zone", 0)
        outdoors = None
        basis = "terrain AreaTable flags"
        if surface and not surface.get("is_m2", True) and surface.get("wmo_context_valid", False):
            key = (surface.get("root_wmo_id"), surface.get("adt_id"), surface.get("group_id"))
            wmo = self.wmo_areas.get(key, {})
            area_id = wmo.get("area_id") or area_id
            outdoors = bool(surface.get("mogp_flags", 0) & 8)
            if wmo.get("flags", 0) & 4:
                outdoors = True
            elif wmo.get("flags", 0) & 2:
                outdoors = False
            basis = "VMAP WMO group and WMOAreaTable overrides"
        area = self.areas.get(area_id)
        if outdoors is None and area:
            flags = area["flags"] & (0x02000000 | 0x04000000)
            outdoors = flags != 0x02000000
        terrain_area = self.areas.get(terrain_area_id)
        wmo_candidate = None
        if surface and surface.get("source", "").lower().startswith("vmap") and not surface.get("is_m2", True):
            if not surface.get("wmo_context_valid", False):
                outdoors = None
                basis = "WMO floor found; volume membership not established"
                key = (surface.get("root_wmo_id"), surface.get("adt_id"), surface.get("group_id"))
                candidate_id = self.wmo_areas.get(key, {}).get("area_id")
                wmo_candidate = self.areas.get(candidate_id)
                area = None
        zone_id = (area.get("parent_zone_id") or area_id) if area else None
        return {"area": area, "zone": self.areas.get(zone_id), "outdoors": outdoors,
                "indoors": None if outdoors is None else not outdoors, "basis": basis,
                "terrain_area": terrain_area, "wmo_area_candidate": wmo_candidate}

    def liquid_context(self, map_id, area, liquid):
        if not liquid:
            return None
        result = dict(liquid)
        entry = result.get("entry_id", 0)
        terrain_liquid = str(result.get("source", "")).upper() == "MAP"
        if not terrain_liquid and map_id == 530 and entry == 2:
            entry = 15
        kind = self.liquids.get(entry, {}).get("type")
        if kind is not None and not 0 <= kind < 4:
            result["type_error"] = "Unsupported DBC liquid kind; expected water/ocean/magma/slime (0..3)"
            kind = None
        if 0 < entry < 21 and kind is not None and 0 <= kind < 4 and area:
            override = area["liquid_overrides"][kind]
            if not override and area.get("parent_zone_id"):
                override = self.areas.get(area["parent_zone_id"], {}).get("liquid_overrides", [0] * 4)[kind]
            if override in self.liquids:
                entry = override
                kind = self.liquids[entry]["type"]
                if not 0 <= kind < 4:
                    result["type_error"] = "Unsupported override liquid kind; expected 0..3"
                    kind = None
        if terrain_liquid and map_id == 530 and entry == 2:
            entry = 15
        result.update(entry_id=entry, type=kind, name=self.liquids.get(entry, {}).get("name"))
        if kind is not None:
            result["type_flags"] = (result.get("type_flags", 0) & 16) | 1 << kind
        return result

    @staticmethod
    def nearby(rows, map_id, x, y, radius):
        result = []
        for row in rows.values():
            if row["map_id"] != map_id:
                continue
            distance = math.hypot(row["position"][0] - x, row["position"][1] - y)
            if distance <= radius:
                result.append(dict(row, horizontal_distance=distance))
        return sorted(result, key=lambda row: (row["horizontal_distance"], row["id"]))
