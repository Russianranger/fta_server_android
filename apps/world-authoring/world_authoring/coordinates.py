"""The single, verified coordinate boundary between server and Noggit/ADT space.

Server coordinates are X/Y horizontal and Z vertical, in WoW yards. Noggit
placement coordinates are X/Z horizontal and Y vertical. Rotation triples are
format-specific Euler angles and are deliberately not converted as positions.
"""

import math

TILE_SIZE = 1600.0 / 3.0
CHUNK_SIZE = TILE_SIZE / 16.0
UNIT_SIZE = CHUNK_SIZE / 8.0
MAP_MIDPOINT = 32.0 * TILE_SIZE

_PROOFS = [
    {
        "path": "src/common/Collision/Management/VMapMgr2.cpp",
        "sha256": "6e73a3d0a0322dcd032735f3dc90aaa8a43098dd05276b561327d49d94331b64",
        "fact": "convertPositionToInternalRep returns (mid-server_x, mid-server_y, server_z)",
    },
    {
        "path": "src/tools/vmap4_extractor/wmo.h",
        "sha256": "aacb32d5f4a550bad372e641ad2412abbfeff2901a4e287123704da437d57749",
        "fact": "fixCoords maps ADT/Noggit placement (x,y,z) to VMAP (z,x,y)",
    },
    {
        "path": "src/tools/map_extractor/adt.h",
        "sha256": "1366a371df85f16d86d08b302193be5dfa333896fa3dfa0d492919894f7c4dde",
        "fact": "MCNK header position is (zpos,xpos,ypos); map extractor adds ypos to MCVT heights",
    },
    {
        "path": "G:/WoW Stuff/Tools-master/Noggit-Red/app/scripts/docs/api/classes/vector_3d.md",
        "sha256": "387285ef51590457c6df01e1202c9367e8de121034185c9f9c8a020abf4069bb",
        "fact": "installed Noggit scripting documentation explicitly calls y height",
    },
]


def _finite(*values):
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in values):
        raise ValueError("coordinates must be finite numbers")
    return tuple(float(v) for v in values)


def server_to_noggit(x, y, z):
    x, y, z = _finite(x, y, z)
    return MAP_MIDPOINT - y, z, MAP_MIDPOINT - x


def noggit_to_server(x, y, z):
    x, y, z = _finite(x, y, z)
    return MAP_MIDPOINT - z, MAP_MIDPOINT - x, y


def tile_for_server(x, y):
    """Return ADT filename indices (tile_x, tile_y), not server grid indices."""
    x, y = _finite(x, y)
    tile_x = math.floor((MAP_MIDPOINT - y) / TILE_SIZE)
    tile_y = math.floor((MAP_MIDPOINT - x) / TILE_SIZE)
    if not 0 <= tile_x < 64 or not 0 <= tile_y < 64:
        raise ValueError("coordinates are outside the 64 by 64 ADT map")
    return tile_x, tile_y


def tile_server_bounds(tile_x, tile_y):
    if any(type(v) is not int or not 0 <= v < 64 for v in (tile_x, tile_y)):
        raise ValueError("tile indices must be integers from 0 through 63")
    return {
        "min_x": MAP_MIDPOINT - (tile_y + 1) * TILE_SIZE,
        "max_x": MAP_MIDPOINT - tile_y * TILE_SIZE,
        "min_y": MAP_MIDPOINT - (tile_x + 1) * TILE_SIZE,
        "max_y": MAP_MIDPOINT - tile_x * TILE_SIZE,
    }


def mcnk_vertex_to_server(position, row, column, height):
    """MCNK header floats already give server X/Y and base Z.

    This header has a different field order from MDDF/MODF placement positions.
    Rows proceed toward decreasing server X; columns toward decreasing server Y.
    Half rows/columns represent the central vertices in the staggered MCVT grid.
    """
    x, y, base_z = _finite(*position)
    row, column, height = _finite(row, column, height)
    return x - row * UNIT_SIZE, y - column * UNIT_SIZE, base_z + height


def coordinate_manifest():
    return {
        "id": "coordinates:wotlk-server-noggit:v1",
        "server": {"horizontal_axes": ["x", "y"], "vertical_axis": "z", "units": "WoW yards"},
        "noggit": {"horizontal_axes": ["x", "z"], "vertical_axis": "y", "units": "WoW yards"},
        "midpoint": MAP_MIDPOINT,
        "tile_size": TILE_SIZE,
        "server_to_noggit": ["midpoint - server.y", "server.z", "midpoint - server.x"],
        "verified_from": [dict(proof) for proof in _PROOFS],
        "precision_note": "double precision 1600/3; native float constants differ slightly at distant coordinates",
        "rotation_note": ("ADT Euler triples remain in their original frame; "
                          "position conversion is not a rotation conversion"),
        "original_model_local_to_server_linear": (
            "diag(-1,-1,1) * Rz(ADT.rotation.y) * Ry(ADT.rotation.x) * Rx(ADT.rotation.z) * scale"),
        "model_transform_verified_from": [
            {"path": "src/tools/vmap4_extractor/model.cpp",
             "sha256": "851205cdaf9db0710021d96f385ddbb5c18d35ad718734f5445f3ae56d834af2",
             "fact": "M2 vertex frame fixes cancel; raw placement rotation and scale/1024 are preserved"},
            {"path": "src/tools/vmap4_extractor/wmo.cpp",
             "sha256": "67739013810054410b87c091559bbedc6a7acf70bfcb7052a847038b94529133",
             "fact": "WMO MOVT vertices are written unchanged; raw ADT rotation and unit scale are preserved"},
            {"path": "src/common/Collision/Models/ModelInstance.cpp",
             "sha256": "6cdf2592e65109e189f986259d7bb9a26c54a16640adddc6a7bd63bd5b75838a",
             "fact": "VMAP rotation is fromEulerAnglesZYX(rotation.y, rotation.x, rotation.z)"},
            {"path": "deps/g3dlite/source/Matrix3.cpp",
             "sha256": "dde6f62c4ceba1c0e535a3bef5bb932f6aaa0cb9a4ea77b2ea8b5e8020fda3df",
             "fact": "fromEulerAnglesZYX implements Rz * Ry * Rx"},
        ],
    }


def model_local_to_server_matrix(placement):
    """Return a row-major affine 4x4 matrix for original M2/WMO local vertices.

    Verified chain: ModelInstance.cpp uses Rz(rotation.y)*Ry(rotation.x)*
    Rx(rotation.z) in VMAP space; VMapMgr2 flips VMAP X/Y into server X/Y.
    M2 extractor's (x,z,-y) followed by (x,-z,y) restores original vertex
    coordinates. WMO extractor writes original MOVT coordinates directly.
    This is a placement transform; animation/skinning remain outside its scope.
    """
    if placement.get("kind") not in ("M2", "WMO"):
        raise ValueError("placement kind must be M2 or WMO")
    position = _finite(*placement["position"]["server"])
    pitch, yaw, roll = (math.radians(v) for v in _finite(*placement["rotation"]["adt_euler_degrees"]))
    scale, = _finite(placement["scale"])
    if scale <= 0:
        raise ValueError("placement scale must be positive and confirmed")
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cr, sr = math.cos(roll), math.sin(roll)
    rotation = [
        [cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr],
        [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr],
        [-sp, cp * sr, cp * cr],
    ]
    rows = [[rotation[row][column] * scale * (-1 if row < 2 else 1) for column in range(3)]
            + [position[row]] for row in range(3)]
    return rows + [[0.0, 0.0, 0.0, 1.0]]


def transform_model_point(matrix, point):
    x, y, z = _finite(*point)
    return tuple(sum(matrix[row][column] * value for column, value in enumerate((x, y, z, 1.0)))
                 for row in range(3))
