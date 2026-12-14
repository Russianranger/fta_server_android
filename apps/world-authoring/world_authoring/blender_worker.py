"""Standalone Blender worker; invoked by render_blender, never inside the client.

Only the installed pywowlib file readers and native BLP decoder are reused. This
avoids addon UI operators, automatic MPQ precedence, user preferences and exports.
"""

import hashlib
import json
import math
from pathlib import Path
import re
import struct
import sys
import traceback

import bpy
from mathutils import Matrix, Quaternion, Vector


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def stable_evidence(prefix, value):
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return prefix + ":" + hashlib.sha256(data).hexdigest()[:24]


def uv_parameters(value):
    if not isinstance(value, dict) or set(value) - {"scale", "offset", "pivot", "rotation_degrees"}:
        raise ValueError("UV transform supports scale, offset, pivot and rotation_degrees only")
    result = {key: value.get(key, default) for key, default in (
        ("scale", [1, 1]), ("offset", [0, 0]), ("pivot", [0, 0]))}
    for key, pair in result.items():
        if not isinstance(pair, (list, tuple)) or len(pair) != 2 or any(
                type(v) not in (int, float) or not math.isfinite(v) or abs(v) > 64 for v in pair):
            raise ValueError("UV " + key + " needs two bounded finite components")
    if any(abs(v) < 1e-6 for v in result["scale"]):
        raise ValueError("UV scale cannot collapse an axis")
    rotation = value.get("rotation_degrees", 0)
    if type(rotation) not in (int, float) or not math.isfinite(rotation) or abs(rotation) > 3600:
        raise ValueError("UV rotation is outside its finite budget")
    return {**result, "rotation_degrees": rotation}


def affine_uv(uv, parameters):
    pivot, scale, offset = parameters["pivot"], parameters["scale"], parameters["offset"]
    x, y = (uv[0] - pivot[0]) * scale[0], (uv[1] - pivot[1]) * scale[1]
    angle = math.radians(parameters["rotation_degrees"])
    result = [pivot[0] + x * math.cos(angle) - y * math.sin(angle) + offset[0],
              pivot[1] + x * math.sin(angle) + y * math.cos(angle) + offset[1]]
    if any(not math.isfinite(v) or abs(v) > 4096 for v in result):
        raise ValueError("derived UV coordinate exceeds its finite sampling budget")
    return result


def wmo_override_items(value):
    if value is None:
        return {}
    if isinstance(value, list):
        pairs = [(row.get("material_id") if isinstance(row, dict) else None, row) for row in value]
    elif isinstance(value, dict):
        pairs = list(value.items())
    else:
        raise ValueError("wmo_material_overrides must be a native material-ID map or list")
    if len(pairs) > 64:
        raise ValueError("WMO surface edits exceed the 64-material budget")
    result = {}
    for key, row in pairs:
        if type(key) is int:
            material_id = key
        elif isinstance(key, str) and re.fullmatch(r"0|[1-9][0-9]{0,2}", key):
            material_id = int(key)
        else:
            raise ValueError("WMO override selector must be a canonical native material ID")
        if not 0 <= material_id < 255 or str(material_id) in result:
            raise ValueError("WMO override material ID is duplicate or outside its native byte range")
        if not isinstance(row, dict) or not {"texture_local_path", "sha256"} <= row.keys():
            raise ValueError("WMO surface override requires a hashed authored diffuse")
        if "material_id" in row and (type(row["material_id"]) is not int or row["material_id"] != material_id):
            raise ValueError("WMO override material ID differs from its map selector")
        if "uv_transform" in row:
            uv_parameters(row["uv_transform"])
        result[str(material_id)] = {**row, "material_id": material_id}
    return result


def authored_file(path, expected, kind, root):
    path = Path(path).resolve()
    allowed = root / "cave-lab"
    extensions = (".png", ".blp") if kind == "texture" else (".json",)
    if allowed not in path.parents or not path.is_file() or path.suffix.lower() not in extensions:
        raise ValueError("authored inputs must stay beneath isolated cave-lab")
    if not isinstance(expected, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", expected):
        raise ValueError("authored input lacks an explicit SHA256")
    if path.stat().st_size > 16 * 1024 * 1024:
        raise ValueError("authored input exceeds 16 MiB")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected.casefold():
        raise ValueError("authored input differs from its expected SHA256")
    if kind == "texture":
        if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 33 and data[12:16] == b"IHDR":
            width, height = struct.unpack_from(">2I", data, 16)
        elif data[:4] in (b"BLP1", b"BLP2") and len(data) >= 20:
            width, height = struct.unpack_from("<2I", data, 12)
        else:
            raise ValueError("authored texture must be PNG or BLP")
        if not 1 <= width <= 4096 or not 1 <= height <= 4096:
            raise ValueError("authored texture exceeds 4096 by 4096 pixels")
    return data


def mesh_object(name, vertices, faces, evidence_id, uvs=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj["evidence_id"] = evidence_id
    if uvs:
        layer = mesh.uv_layers.new(name="UVMap")
        for loop in mesh.loops:
            layer.data[loop.index].uv = uvs[loop.vertex_index]
    return obj


class Renderer:
    def __init__(self, options, scene):
        self.options, self.source = options, scene
        self.output = Path(options["output_dir"]).resolve()
        self.anchor = Vector(scene["anchor_server"])
        self.images, self.materials, self.warnings, self.asset_results = {}, {}, [], []
        self.override_results = {}
        addon = Path(options["addon_path"]).resolve()
        sys.path.insert(0, str(addon.parent))
        from io_scene_wmo.pywowlib import WoWVersionManager
        from io_scene_wmo.pywowlib.blp import BLP2PNG
        WoWVersionManager().set_client_version(2)
        self.decoder = BLP2PNG()
        self.texture_sources = {key.casefold(): value for key, value in scene["texture_paths"].items()}
        for asset in scene["assets"]:
            override = asset.get("material_override")
            if override:
                self.texture_sources["authored:" + override["sha256"].casefold()] = override["texture_local_path"]
        for override in scene.get("wmo_material_overrides", {}).values():
            self.texture_sources["authored:" + override["sha256"].casefold()] = override["texture_local_path"]
        self.offset = Matrix.Translation(-self.anchor)

    def image(self, member):
        if not member:
            return None
        key = member.replace("\\", "/").casefold()
        if key in self.images:
            return self.images[key]
        source = self.texture_sources.get(key)
        if not source:
            self.warnings.append("Missing diffuse texture: " + member)
            return None
        try:
            texture = Path(source).resolve()
            if texture.suffix.lower() == ".blp":
                name = digest(texture) + ".png"
                converted = self.output / "textures" / name
                converted.parent.mkdir(parents=True, exist_ok=True)
                if not converted.is_file():
                    self.decoder.convert([(texture.read_bytes(), name.encode("utf-8"))],
                                         str(converted.parent).encode("utf-8"))
                texture = converted
            result = bpy.data.images.load(str(texture), check_existing=True)
            self.images[key] = result
            return result
        except Exception as exc:
            self.warnings.append(f"Texture decode failed for {member}: {exc}")
            return None

    def material(self, member, *, blend_mode=0, cave_surface=False, required=False):
        key = member, blend_mode, cave_surface
        if key in self.materials:
            return self.materials[key]
        material = bpy.data.materials.new(member or "Missing source texture")
        material.use_nodes = True
        material.use_backface_culling = False
        bsdf = material.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Roughness"].default_value = 1.0
        bsdf.inputs["Specular"].default_value = 0.0
        bsdf.inputs["Base Color"].default_value = (0.45, 0.25, 0.55, 1.0)
        image = self.image(member)
        if required and image is None:
            raise ValueError("required authored diffuse texture could not be decoded")
        if image:
            texture = material.node_tree.nodes.new("ShaderNodeTexImage")
            texture.image = image
            color = texture.outputs["Color"]
            tint = (self.source.get("material_treatment", {}).get("cave_tint", [1, 1, 1])
                    if cave_surface else [1, 1, 1])
            if list(tint) != [1, 1, 1]:
                multiply = material.node_tree.nodes.new("ShaderNodeMixRGB")
                multiply.blend_type = "MULTIPLY"
                multiply.inputs[0].default_value = 1
                multiply.inputs[2].default_value = (*tint, 1)
                material.node_tree.links.new(color, multiply.inputs[1])
                color = multiply.outputs[0]
            material.node_tree.links.new(color, bsdf.inputs["Base Color"])
            if blend_mode:
                material.node_tree.links.new(texture.outputs["Alpha"], bsdf.inputs["Alpha"])
                material.blend_method = "CLIP" if blend_mode == 1 else "HASHED"
                material.use_screen_refraction = False
        self.materials[key] = material
        return material

    def terrain(self):
        for chunk in self.source["terrain"]:
            vertices = [Vector(vertex) - self.anchor for vertex in chunk["mesh"]["vertices"]]
            origin = chunk["origin_server"]
            # Origin-to-server mapping lives in coordinates.py; these normalized UVs
            # follow the measured atlas's decreasing-server-X/decreasing-server-Y axes.
            chunk_size = self.source["coordinate_system"]["tile_size"] / 16
            uvs = [((origin[1] - vertex[1]) / chunk_size,
                    1 - (origin[0] - vertex[0]) / chunk_size) for vertex in chunk["mesh"]["vertices"]]
            obj = mesh_object("Terrain " + chunk["id"], vertices, chunk["mesh"]["triangles"], chunk["id"], uvs)
            textures = chunk.get("textures", {})
            layers, weights = textures.get("layers", []), textures.get("weights", [])
            material = bpy.data.materials.new("Terrain layers " + chunk["id"])
            material.use_nodes = True
            nodes, links = material.node_tree.nodes, material.node_tree.links
            bsdf = nodes.get("Principled BSDF")
            bsdf.inputs["Roughness"].default_value = 1.0
            bsdf.inputs["Specular"].default_value = 0.0
            bsdf.inputs["Base Color"].default_value = (0.45, 0.25, 0.55, 1)
            uv = nodes.new("ShaderNodeUVMap")
            tiling = nodes.new("ShaderNodeVectorMath")
            tiling.operation = "SCALE"
            tiling.inputs[3].default_value = 8.0
            links.new(uv.outputs["UV"], tiling.inputs[0])
            summed = None
            if textures.get("status") != "measured" or len(layers) != len(weights):
                self.warnings.append("Unknown texture alpha coverage: " + chunk["id"])
            else:
                for index, (layer, weight) in enumerate(zip(layers, weights)):
                    image = self.image(layer["asset_path"])
                    if image is None:
                        continue
                    texture = nodes.new("ShaderNodeTexImage")
                    texture.image = image
                    links.new(tiling.outputs["Vector"], texture.inputs["Vector"])
                    alpha = bpy.data.images.new(chunk["id"] + f" alpha {index}", 64, 64, alpha=True)
                    alpha.colorspace_settings.name = "Non-Color"
                    pixels = [component for row in range(63, -1, -1) for column in range(64)
                              for component in (weight[row * 64 + column],) * 3 + (1.0,)]
                    alpha.pixels.foreach_set(pixels)
                    alpha_texture = nodes.new("ShaderNodeTexImage")
                    alpha_texture.image = alpha
                    alpha_texture.extension = "EXTEND"
                    links.new(uv.outputs["UV"], alpha_texture.inputs["Vector"])
                    weighted = nodes.new("ShaderNodeMixRGB")
                    weighted.blend_type = "MULTIPLY"
                    weighted.inputs[0].default_value = 1.0
                    links.new(texture.outputs["Color"], weighted.inputs[1])
                    links.new(alpha_texture.outputs["Color"], weighted.inputs[2])
                    if summed is None:
                        summed = weighted.outputs[0]
                    else:
                        add = nodes.new("ShaderNodeMixRGB")
                        add.blend_type = "ADD"
                        add.inputs[0].default_value = 1.0
                        links.new(summed, add.inputs[1])
                        links.new(weighted.outputs[0], add.inputs[2])
                        summed = add.outputs[0]
            if summed is not None:
                links.new(summed, bsdf.inputs["Base Color"])
            obj.data.materials.append(material)

    def m2(self, asset):
        from io_scene_wmo.pywowlib.m2_file import M2File
        from io_scene_wmo.pywowlib.file_formats.skin_format import M2SkinProfile
        model = M2File(2, filepath=asset["local_path"])
        source_uvs = [[vertex.tex_coords[0], 1 - vertex.tex_coords[1]] for vertex in model.root.vertices]
        derived_uvs = list(source_uvs)
        explicit = asset.get("vertex_uv_override")
        parameters = asset.get("uv_transform")
        if explicit and parameters:
            raise ValueError("use affine UVs OR an explicit original-index UV map")
        if explicit:
            saved = json.loads(Path(explicit["path"]).read_bytes())
            count = len(source_uvs)
            if (not isinstance(saved, dict) or saved.get("schema_version") != 1
                    or saved.get("coordinate_frame") != "blender_uv"
                    or type(saved.get("vertex_count")) is not int or saved["vertex_count"] != count
                    or not 1 <= count <= 100000 or not isinstance(saved.get("uv_by_vertex"), list)
                    or len(saved["uv_by_vertex"]) != count):
                raise ValueError("explicit UV map does not match the original M2 vertex indices")
            derived_uvs = saved["uv_by_vertex"]
            for uv in derived_uvs:
                if not isinstance(uv, list) or len(uv) != 2 or any(
                        type(v) not in (int, float) or not math.isfinite(v) or abs(v) > 64 for v in uv):
                    raise ValueError("explicit vertex UV exceeds its finite budget")
        elif parameters is not None:
            if not 1 <= len(source_uvs) <= 100000:
                raise ValueError("affine UV donor exceeds 100000 original vertices")
            parameters = uv_parameters(parameters)
            derived_uvs = [affine_uv(uv, parameters) for uv in source_uvs]
        changed = {i for i, (a, b) in enumerate(zip(source_uvs, derived_uvs))
                   if any(abs(a[k] - b[k]) > 1e-9 for k in range(2))}
        skin = M2SkinProfile()
        with open(asset["local_path"][:-3] + "00.skin", "rb") as file:
            skin.read(file)
        objects, used_indices, retextured_sections = [], set(), 0
        applied_uvs, applied_images = [], []
        override = asset.get("material_override")
        for index, section in enumerate(skin.submeshes):
            indices = range(section.vertex_start, section.vertex_start + section.vertex_count)
            source_indices = [skin.vertex_indices[i] for i in indices]
            source_vertices = [model.root.vertices[i] for i in source_indices]
            used_indices.update(source_indices)
            faces = [[skin.triangle_indices[i + j] - section.vertex_start for j in range(3)]
                     for i in range(section.index_start, section.index_start + section.index_count, 3)]
            obj = mesh_object(asset["asset_path"] + f" section {index}",
                              [vertex.pos for vertex in source_vertices], faces, asset["id"],
                              [derived_uvs[i] for i in source_indices])
            if any(list(vertex.co) != list(original.pos)
                   for vertex, original in zip(obj.data.vertices, source_vertices)):
                raise ValueError("derived donor changed source mesh positions")
            if override or parameters is not None or explicit:
                layer = obj.data.uv_layers.active
                for loop in obj.data.loops:
                    applied = list(layer.data[loop.index].uv)
                    expected = derived_uvs[source_indices[loop.vertex_index]]
                    if any(not math.isclose(applied[k], expected[k], rel_tol=1e-6, abs_tol=1e-6)
                           for k in range(2)):
                        raise ValueError("derived Blender UV readback differs from the requested original-index UV")
                    applied_uvs.append(applied)
            units = [unit for unit in skin.texture_units if unit.skin_section_index == index]
            member, blend_mode = None, 0
            if units:
                unit = units[0]
                texture = model.root.textures[model.root.texture_lookup_table[unit.texture_combo_index]]
                member = texture.filename.value if texture.type == 0 else None
                blend_mode = model.root.materials[unit.material_index].blending_mode
            replaced = False
            if override:
                only = override.get("source_diffuse_member")
                if not only or (member and member.replace("\\", "/").casefold() ==
                                only.replace("\\", "/").casefold()):
                    member = "authored:" + override["sha256"].casefold()
                    retextured_sections += 1
                    replaced = True
            obj.data.materials.append(self.material(member, blend_mode=blend_mode, required=replaced))
            if replaced:
                image = self.image(member)
                image_path = Path(bpy.path.abspath(image.filepath)).resolve()
                applied_images.append({"section_index": index, "diffuse_node_image_path": str(image_path),
                    "diffuse_node_image_sha256": digest(image_path), "image_dimensions": list(image.size),
                    "source_snapshot_sha256": override["sha256"], "material_connected_to_base_color": True})
            objects.append(obj)
        if override and not retextured_sections:
            raise ValueError("required authored diffuse did not match a rendered donor section")
        if override or parameters is not None or explicit:
            self.override_results[asset["id"]] = {
                "material_override": override, "uv_transform": parameters, "vertex_uv_override": explicit,
                "retextured_sections": retextured_sections, "source_vertex_count": len(source_uvs),
                "used_source_vertex_count": len(used_indices), "uv_changed_source_vertex_count": len(changed),
                "uv_changed_rendered_source_vertex_count": len(changed & used_indices),
                "source_uv_sha256": hashlib.sha256(b"".join(struct.pack("<2f", *uv) for uv in source_uvs)).hexdigest(),
                "derived_uv_sha256": hashlib.sha256(
                    b"".join(struct.pack("<2f", *uv) for uv in derived_uvs)).hexdigest(),
                "applied_blender_uv_loop_count": len(applied_uvs),
                "applied_blender_uv_sha256": hashlib.sha256(
                    b"".join(struct.pack("<2f", *uv) for uv in applied_uvs)).hexdigest(),
                "applied_blender_uv_bounds": {"minimum": [min(uv[k] for uv in applied_uvs) for k in range(2)],
                                              "maximum": [max(uv[k] for uv in applied_uvs) for k in range(2)]},
                "applied_diffuse_images": applied_images,
                "geometry_unchanged": True,
                "derived_uv_bounds": {"minimum": [min(uv[k] for uv in derived_uvs) for k in range(2)],
                                      "maximum": [max(uv[k] for uv in derived_uvs) for k in range(2)]},
                "changed_uv_samples": [{"vertex_index": i, "source_blender_uv": source_uvs[i],
                                        "derived_blender_uv": derived_uvs[i]} for i in sorted(changed)[:8]],
                "scope": "derived Blender mesh and per-prop diffuse only; native M2 bytes unchanged"}
        return objects

    def wmo(self, asset):
        from io_scene_wmo.pywowlib.wmo_file import WMOFile
        model = WMOFile(2, filepath=asset["local_path"])
        model.read()
        root_sha256 = digest(asset["local_path"])
        cave = asset["id"] == self.source.get("cave_geometry_evidence_id")
        overrides = self.source.get("wmo_material_overrides", {}) if cave else {}
        bindings = [model.motx.get_string(material.texture1_ofs) for material in model.momt.materials]
        if any(int(key) >= len(bindings) for key in overrides):
            raise ValueError("WMO override selector is absent from the native material table")
        receipts, materials, loop_total = {}, [], 0
        for material_id, material in enumerate(model.momt.materials):
            member, override = bindings[material_id], overrides.get(str(material_id))
            if override:
                expected = override.get("source_diffuse_member", member)
                if not isinstance(expected, str) or expected.replace("\\", "/").casefold() != (
                        member.replace("\\", "/").casefold()):
                    raise ValueError("WMO override differs from its native diffuse binding")
                native_path = self.texture_sources.get(member.replace("\\", "/").casefold())
                if "source_diffuse_sha256" in override and (not native_path or
                        digest(native_path) != override["source_diffuse_sha256"].casefold()):
                    raise ValueError("WMO override source diffuse hash differs from the native texture")
                receipts[material_id] = {"material_id": material_id, "source_diffuse_member": member,
                    "source_diffuse_sha256": digest(native_path) if native_path else None,
                    "override": override, "uv_transform": uv_parameters(override.get("uv_transform", {})),
                    "triangle_count": 0, "uv_changed_loop_count": 0, "groups": [], "loops": []}
                member = "authored:" + override["sha256"].casefold()
            materials.append(self.material(member, blend_mode=material.blend_mode,
                                           cave_surface=cave and not override, required=bool(override)))
            if override:
                image = self.image(member)
                image_path = Path(bpy.path.abspath(image.filepath)).resolve()
                receipts[material_id]["applied_diffuse_image"] = {
                    "diffuse_node_image_path": str(image_path), "diffuse_node_image_sha256": digest(image_path),
                    "image_dimensions": list(image.size), "source_snapshot_sha256": override["sha256"],
                    "material_connected_to_base_color": True}
        objects, geometry_receipts, unaffected_counts = [], [], {}
        for index, group in enumerate(model.groups):
            group_sha256 = digest(asset["local_path"][:-4] + f"_{index:03d}.wmo") if overrides else None
            faces, material_indices, source_triangles = [], [], []
            for triangle, record in enumerate(group.mopy.triangle_materials):
                if record.material_id == 0xFF or not 0 <= record.material_id < len(materials):
                    continue  # collision-only triangles have no appearance material
                faces.append(group.movi.indices[triangle * 3:triangle * 3 + 3])
                material_indices.append(record.material_id)
                source_triangles.append(triangle)
            if not faces:
                continue
            obj = mesh_object(asset["asset_path"] + f" group {index}", group.movt.vertices, faces, asset["id"],
                              [(uv[0], 1 - uv[1]) for uv in group.motv.tex_coords])
            if overrides and (len(group.monr.normals) != len(obj.data.vertices) or
                              len(group.motv.tex_coords) != len(obj.data.vertices)):
                raise ValueError("WMO surface edit lacks complete original normals or UVs")
            if len(group.monr.normals) == len(obj.data.vertices):
                obj.data.use_auto_smooth = True
                for polygon in obj.data.polygons:
                    polygon.use_smooth = True
                obj.data.normals_split_custom_set([group.monr.normals[loop.vertex_index] for loop in obj.data.loops])
            for material in materials:
                obj.data.materials.append(material)
            for polygon, material_index in zip(obj.data.polygons, material_indices):
                polygon.material_index = material_index
            if overrides:
                obj.data.calc_normals_split()
                source_normals, applied_normals = [], []
                maximum_normal_deviation = 0.0
                source_attribute = obj.data.attributes.new("source_wmo_normal", "FLOAT_VECTOR", "POINT")
                source_attribute.data.foreach_set("vector", [v for normal in group.monr.normals for v in normal])
                retained_normals = [list(record.vector) for record in source_attribute.data]
                if retained_normals != [list(normal) for normal in group.monr.normals]:
                    raise ValueError("WMO edit failed to retain exact original MONR data")
                for loop in obj.data.loops:
                    source_normal = list(group.monr.normals[loop.vertex_index])
                    applied_normal = list(loop.normal)
                    source_normals.append(source_normal)
                    applied_normals.append(applied_normal)
                    length = math.sqrt(sum(v * v for v in source_normal))
                    if length:
                        dot = sum(source_normal[k] * applied_normal[k] for k in range(3)) / length
                        maximum_normal_deviation = max(maximum_normal_deviation,
                                                       math.degrees(math.acos(max(-1, min(1, dot)))))
                if any(list(vertex.co) != list(original)
                       for vertex, original in zip(obj.data.vertices, group.movt.vertices)):
                    raise ValueError("WMO surface edit changed original mesh positions")
                if any(list(polygon.vertices) != list(face) for polygon, face in zip(obj.data.polygons, faces)):
                    raise ValueError("WMO surface edit changed original visual triangle indices")
                geometry_receipts.append({"group_index": index, "vertex_count": len(obj.data.vertices),
                    "visual_triangle_count": len(faces), "geometry_unchanged": True,
                    "source_positions_sha256": hashlib.sha256(b"".join(
                        struct.pack("<3f", *v) for v in group.movt.vertices)).hexdigest(),
                    "applied_positions_sha256": hashlib.sha256(b"".join(
                        struct.pack("<3f", *v.co) for v in obj.data.vertices)).hexdigest(),
                    "source_loop_normals_sha256": hashlib.sha256(b"".join(
                        struct.pack("<3f", *v) for v in source_normals)).hexdigest(),
                    "applied_loop_normals_sha256": hashlib.sha256(b"".join(
                        struct.pack("<3f", *v) for v in applied_normals)).hexdigest(),
                    "source_vertex_normals_sha256": hashlib.sha256(b"".join(
                        struct.pack("<3f", *v) for v in group.monr.normals)).hexdigest(),
                    "retained_source_normal_attribute_sha256": hashlib.sha256(b"".join(
                        struct.pack("<3f", *v) for v in retained_normals)).hexdigest(),
                    "source_normals_retained_without_edit": True,
                    "native_to_blender_max_normal_deviation_degrees": maximum_normal_deviation,
                    "normal_readback_basis": "original MONR retained exactly; "
                                             "imported Blender encoding may approximate"})
                layer = obj.data.uv_layers.active
                for polygon, material_id, triangle in zip(obj.data.polygons, material_indices, source_triangles):
                    receipt = receipts.get(material_id)
                    if receipt:
                        receipt["triangle_count"] += 1
                        if index not in receipt["groups"]:
                            receipt["groups"].append(index)
                    else:
                        unaffected_counts[str(material_id)] = unaffected_counts.get(str(material_id), 0) + 1
                    for loop_index in polygon.loop_indices:
                        loop = obj.data.loops[loop_index]
                        native_uv = group.motv.tex_coords[loop.vertex_index]
                        source_uv = [native_uv[0], 1 - native_uv[1]]
                        expected_uv = affine_uv(source_uv, receipt["uv_transform"]) if receipt else source_uv
                        if receipt:
                            layer.data[loop_index].uv = expected_uv
                        applied_uv = list(layer.data[loop_index].uv)
                        if any(not math.isclose(applied_uv[k], expected_uv[k], rel_tol=1e-6, abs_tol=1e-6)
                               for k in range(2)):
                            raise ValueError("WMO material UV readback differs from its selected surface edit")
                        if receipt:
                            loop_total += 1
                            if loop_total > 100000:
                                raise ValueError("WMO surface edit exceeds the 100000-loop readback budget")
                            receipt["uv_changed_loop_count"] += int(any(
                                abs(source_uv[k] - expected_uv[k]) > 1e-9 for k in range(2)))
                            row = {"group_index": index, "source_triangle_index": triangle,
                                "source_vertex_index": loop.vertex_index, "blender_loop_index": loop_index,
                                "material_id": material_id, "source_root_sha256": root_sha256,
                                "source_group_sha256": group_sha256,
                                "source_blender_uv": source_uv, "requested_blender_uv": expected_uv,
                                "applied_blender_uv": applied_uv,
                                "evidence_ids": [asset["id"], receipt["override"].get("evidence_id"),
                                    f"wmo-group:{group_sha256}:{index}:triangle:{triangle}"]}
                            row["id"] = stable_evidence("uv-loop", row)
                            receipt["loops"].append(row)
                obj.data.calc_normals_split()
                after_normals = [list(loop.normal) for loop in obj.data.loops]
                if after_normals != applied_normals:
                    raise ValueError("WMO surface edit changed the imported Blender normal readback")
                geometry_receipts[-1]["imported_normal_readback_unchanged_by_surface_edit"] = True
                geometry_receipts[-1]["after_surface_edit_loop_normals_sha256"] = hashlib.sha256(b"".join(
                    struct.pack("<3f", *v) for v in after_normals)).hexdigest()
            objects.append(obj)
        if overrides:
            for material_id, receipt in receipts.items():
                loops = receipt.pop("loops")
                if not loops:
                    raise ValueError("selected WMO material has no rendered source triangles")
                path = self.output / f"wmo-material-{material_id:03d}-UV-readback.json"
                payload = {"schema_version": 1, "cave_evidence_id": asset["id"],
                    "source_root_sha256": root_sha256, "material_id": material_id,
                    "coordinate_frame": "blender_uv", "loops": loops,
                    "id_basis": "canonical JSON payload before adding id; SHA256 prefix24"}
                payload["id"] = stable_evidence("uv-readback", payload)
                write_json(path, payload)
                receipt["uv_readback"] = {"path": str(path), "sha256": digest(path), "loop_count": len(loops),
                                          "evidence_id": payload["id"]}
                for prefix, key in (("source", "source_blender_uv"), ("applied", "applied_blender_uv")):
                    values = [row[key] for row in loops]
                    receipt[prefix + "_uv_sha256"] = hashlib.sha256(b"".join(
                        struct.pack("<2f", *v) for v in values)).hexdigest()
                    receipt[prefix + "_uv_bounds"] = {"minimum": [min(v[k] for v in values) for k in range(2)],
                                                     "maximum": [max(v[k] for v in values) for k in range(2)]}
                receipt["geometry_unchanged"] = True
                receipt["source_normals_preserved"] = True
            self.override_results[asset["id"]] = {"kind": "WMO_per_native_material",
                "geometry_unchanged": True, "source_normals_preserved": True,
                "normal_preservation_basis": "exact MONR retained as source_wmo_normal; imported normal readback "
                                             "unchanged by surface edits; Blender encoding approximation recorded",
                "material_overrides": list(receipts.values()), "group_geometry_readback": geometry_receipts,
                "unselected_native_material_triangle_counts": unaffected_counts,
                "unselected_material_bindings_and_uvs_unchanged": True,
                "scope": "isolated derived cave mesh UV/materials; original WMO/group bytes unchanged"}
        return objects

    def assets(self):
        for asset in self.source["assets"]:
            before = set(bpy.data.objects)
            try:
                objects = self.m2(asset) if asset["kind"] == "M2" else self.wmo(asset)
                matrix = self.offset @ Matrix(asset["matrix_server"])
                local = asset.get("decoration_local_transform")
                if local:
                    x, y, z, w = local["quaternion_xyzw"]
                    matrix = (matrix @ Matrix.Translation(Vector(local["position"])) @
                              Quaternion((w, x, y, z)).to_matrix().to_4x4() @ Matrix.Scale(local["scale"], 4))
                for obj in objects:
                    obj.matrix_world = matrix
                self.asset_results.append({"evidence_id": asset["id"], "status": "imported_static_geometry",
                    "kind": asset["kind"], "asset_path": asset["asset_path"], "object_count": len(objects),
                    "triangle_count": sum(len(obj.data.polygons) for obj in objects),
                    "authoring_overrides": self.override_results.get(asset["id"])})
                if not objects:
                    self.warnings.append("Asset has no visible source triangles: " + asset["asset_path"])
            except Exception as exc:
                for obj in set(bpy.data.objects) - before:
                    bpy.data.objects.remove(obj, do_unlink=True)
                self.asset_results.append({"evidence_id": asset["id"], "status": "failed", "error": str(exc)})
                self.warnings.append(f"Asset import failed {asset['asset_path']}: {exc}")
                traceback.print_exc()
                if (any(key in asset for key in ("material_override", "uv_transform", "vertex_uv_override")) or
                        (self.source.get("wmo_material_overrides") and
                         asset["id"] == self.source.get("cave_geometry_evidence_id"))):
                    raise ValueError("required authored surface/prop import failed before capture") from exc

    def floor(self, x, y):
        vertices = (vertex for chunk in self.source["terrain"] for vertex in chunk["mesh"]["vertices"])
        vertex = min(vertices, key=lambda point: (point[0] - self.anchor.x - x) ** 2 +
                     (point[1] - self.anchor.y - y) ** 2)
        return vertex[2] - self.anchor.z

    def cave_cameras(self):
        return [(row["name"], tuple(Vector(row["position_server"]) - self.anchor),
                 tuple(Vector(row["target_server"]) - self.anchor)) for row in self.source["cameras"]]

    def lighting(self, cave):
        world = bpy.context.scene.world.node_tree.nodes["Background"]
        world.inputs["Color"].default_value = (0.45, 0.55, 0.7, 1)
        world.inputs["Strength"].default_value = 0.02 if cave else 0.65
        if not cave:
            data = bpy.data.lights.new("Diagnostic sun", "SUN")
            data.energy = 2
            obj = bpy.data.objects.new("Diagnostic sun", data)
            bpy.context.collection.objects.link(obj)
            obj.rotation_euler = (math.radians(25), math.radians(-35), math.radians(-25))
            return
        settings = self.source.get("lighting", {})
        fixtures = settings.get("fixtures")
        if fixtures is None:
            fixtures = [{"name": "Inspection " + row["name"], "position_server": row["position_server"],
                         "power": settings.get("point_power", 250), "radius": settings.get("point_radius", 1.2),
                         "color": [1.0, 0.9, 0.78]} for row in self.source["cameras"]]
        for index, fixture in enumerate(fixtures):
            data = bpy.data.lights.new(fixture.get("name", f"Cave fixture {index}"), "POINT")
            data.energy = fixture.get("power", 250)
            data.color = fixture.get("color", [1, 1, 1])
            data.shadow_soft_size = fixture.get("radius", 1.2)
            obj = bpy.data.objects.new(data.name, data)
            bpy.context.collection.objects.link(obj)
            obj.location = Vector(fixture["position_server"]) - self.anchor
            obj["representation"] = "synthetic inspection or treatment lighting; no native WMO edit"

    def render(self):
        scene = bpy.context.scene
        for obj in list(bpy.data.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        scene.render.engine = self.options["engine"]
        if scene.render.engine == "CYCLES":
            scene.cycles.device = "CPU"
            scene.cycles.samples = self.options["samples"]
            scene.cycles.use_denoising = True
        else:
            scene.eevee.taa_render_samples = self.options["samples"]
        scene.render.resolution_x, scene.render.resolution_y = self.options["width"], self.options["height"]
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.view_settings.view_transform = "Standard"
        scene.world.use_nodes = True
        cave = self.source.get("camera_rig") == "cave_interior"
        authored = self.source.get("geometry_origin") == "authored_dungeon"
        self.lighting(cave)
        self.terrain()
        self.assets()
        bpy.context.view_layer.update()
        bounds = self.source["bounds"]
        span = max(bounds["max_x"] - bounds["min_x"], bounds["max_y"] - bounds["min_y"])
        span = max(20, span)
        center_z = self.floor(0, 0) if not cave else 0
        high_z = max((vertex[2] - self.anchor.z for chunk in self.source["terrain"]
                      for vertex in chunk["mesh"]["vertices"]), default=0)
        landmark = next((asset for asset in self.source["assets"] if asset["kind"] == "WMO"), None)
        landmark_target = Vector(landmark["position"]["server"]) - self.anchor if landmark else Vector((0, 0, center_z))
        camera_specs = self.cave_cameras() if cave else [
            ("high_oblique", (span * 0.65, -span * 0.65, high_z + span * 0.75), (0, 0, center_z)),
            ("player_eye", (0, -span * 0.25, self.floor(0, -span * 0.25) + 1.8), (0, 0, center_z + 3)),
            ("approach", (-span * 0.4, -span * 0.4, self.floor(-span * 0.4, -span * 0.4) + 8),
             (0, 0, center_z + 3)),
            ("landmark", tuple(landmark_target + Vector((span * 0.2, -span * 0.25, span * 0.12))),
             tuple(landmark_target + Vector((0, 0, 4)))),
            ("detail", (span * 0.05, -span * 0.07, self.floor(span * 0.05, -span * 0.07) + 12),
             (0, 0, center_z)),
        ]
        captures = []
        evidence = [chunk["id"] for chunk in self.source["terrain"]] + [asset["id"] for asset in self.source["assets"]]
        evidence.extend(row["evidence_id"] for row in self.source.get("derived_sources", []))
        evidence.extend(material["uv_readback"]["evidence_id"] for asset in self.asset_results
                        for material in (asset.get("authoring_overrides") or {}).get("material_overrides", []))
        for name, position, target in camera_specs:
            camera_data = bpy.data.cameras.new(name)
            fixed = next((row for row in self.source.get("cameras", []) if row["name"] == name), {})
            camera_data.lens = fixed.get("lens_mm", 35)
            if fixed.get("projection") == "orthographic":
                camera_data.type = "ORTHO"
                camera_data.ortho_scale = fixed["orthographic_span_yards"]
            camera_data.clip_start, camera_data.clip_end = 0.1, max(5000, span * 10)
            camera = bpy.data.objects.new(name, camera_data)
            bpy.context.collection.objects.link(camera)
            camera.location = Vector(position)
            camera.rotation_euler = (Vector(target) - camera.location).to_track_quat("-Z", "Y").to_euler()
            scene.camera = camera
            path = self.output / (name + ".png")
            scene.render.filepath = str(path)
            hidden_roof = fixed.get("hide_roof_for_diagnostic", False)
            restored, fill = [], None
            if hidden_roof:
                if not authored:
                    raise ValueError("roof cutaways are restricted to generated dungeon diagnostics")
                material_id = self.source["diagnostic_roof_material_id"]
                transparent = bpy.data.materials.new("Diagnostic roof cutaway " + name)
                transparent.use_nodes = True
                nodes, links = transparent.node_tree.nodes, transparent.node_tree.links
                nodes.clear()
                output_node = nodes.new("ShaderNodeOutputMaterial")
                shader = nodes.new("ShaderNodeBsdfTransparent")
                links.new(shader.outputs[0], output_node.inputs["Surface"])
                for obj in bpy.data.objects:
                    if (obj.type == "MESH" and obj.get("evidence_id") ==
                            self.source["cave_geometry_evidence_id"] and len(obj.data.materials) > material_id):
                        restored.append((obj, obj.data.materials[material_id]))
                        obj.data.materials[material_id] = transparent
                if not restored:
                    raise ValueError("diagnostic roof material was absent from the imported native WMO")
                light = bpy.data.lights.new("Diagnostic cutaway fill", "SUN")
                light.energy = 1.2
                fill = bpy.data.objects.new(light.name, light)
                bpy.context.collection.objects.link(fill)
                fill.rotation_euler = (math.radians(12), math.radians(-20), 0)
            try:
                bpy.ops.render.render(write_still=True)
            finally:
                for obj, material in restored:
                    obj.data.materials[material_id] = material
                if fill:
                    bpy.data.objects.remove(fill, do_unlink=True)
            capture_evidence = list(dict.fromkeys(evidence + fixed.get("evidence_ids", [])))
            captures.append({"name": name, "path": str(path), "evidence_ids": capture_evidence,
                "roof_hidden_for_diagnostic": hidden_roof,
                "camera": {"position_server": list(camera.location + self.anchor),
                           "target_server": list(Vector(target) + self.anchor), "lens_mm": camera_data.lens,
                           "projection": camera_data.type,
                           "orthographic_span_yards": camera_data.ortho_scale if camera_data.type == "ORTHO" else None,
                           "near_yards": camera_data.clip_start, "far_yards": camera_data.clip_end,
                           "evidence_ids": fixed.get("evidence_ids", []),
                           "eye_height_basis": ("analysis-selected cave point; runtime clearance unverified" if cave
                                                else "nearest terrain vertex; runtime clearance unverified")},
                "representation": ("diagnostic reimport of generated native dungeon WMO and embedded stock props"
                                   if authored else "diagnostic Blender appearance of unchanged cave WMO and "
                                   "explicit static props" if cave else "diagnostic Blender appearance of "
                                   "measured ADT and static meshes")})
        blend_path = None
        if self.options["save_blend"]:
            blend_path = self.output / "diagnostic-scene.blend"
            bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
        return {"schema_version": 1, "status": "rendered", "scene_sha256": self.options["scene_sha256"],
                "blender_version": bpy.app.version_string, "blender_build_hash": bpy.app.build_hash.decode(),
                "engine": scene.render.engine, "device": "CPU" if scene.render.engine == "CYCLES" else "OpenGL",
                "resolution": [self.options["width"], self.options["height"]], "samples": self.options["samples"],
                "captures": captures, "blend_path": str(blend_path) if blend_path else None,
                "asset_results": self.asset_results, "warnings": sorted(set(self.warnings)),
                "missing": self.source["missing"], "budgets": self.source["budgets"],
                "source_profile": self.source["source_profile"], "limitations": self.source["limitations"],
                "camera_rig": self.source.get("camera_rig", "bounded_terrain"),
                "geometry_origin": self.source.get("geometry_origin", "measured_source"),
                "lighting": self.source.get("lighting", {"mode": "diagnostic outdoor"}),
                "material_treatment": self.source.get("material_treatment", {}),
                "visual_review": "pending", "authoritative_geometry": False, "runtime_validated": False}


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    options = json.loads(Path(args[0]).read_text(encoding="utf-8"))
    if digest(__file__) != options["worker_sha256"]:
        raise ValueError("Blender worker implementation changed before rendering")
    root = Path("G:/WoW Stuff/Tools-master/World Authoring").resolve()
    output = Path(options["output_dir"]).resolve()
    if root not in output.parents:
        raise ValueError("worker output must be inside the World Authoring tool directory")
    scene_path = Path(options["scene_path"]).resolve()
    if digest(scene_path) != options["scene_sha256"]:
        raise ValueError("measured scene changed before rendering")
    scene = json.loads(scene_path.read_text(encoding="utf-8"))
    scene["wmo_material_overrides"] = wmo_override_items(scene.get("wmo_material_overrides"))
    if scene["wmo_material_overrides"]:
        if scene.get("camera_rig") != "cave_interior" or not scene.get("cave_geometry_evidence_id"):
            raise ValueError("WMO surface overrides require the selected measured cave")
        if list(scene.get("material_treatment", {}).get("cave_tint", [1, 1, 1])) != [1, 1, 1]:
            raise ValueError("per-material WMO edits require neutral cave_tint so unselected rock stays native")
    native_paths = {str(Path(asset["local_path"]).resolve()) for asset in scene["asset_sources"]}
    if any(str(Path(asset["local_path"]).resolve()) not in native_paths for asset in scene["assets"]):
        raise ValueError("a native model lacks its isolated source hash receipt")
    for asset in scene["asset_sources"]:
        path = Path(asset["local_path"]).resolve()
        if root not in path.parents or digest(path) != asset["sha256"]:
            raise ValueError("an isolated asset changed or is outside the authoring directory")
    authored = {str(Path(row["local_path"]).resolve()): row for row in scene.get("derived_sources", [])}
    for override in scene["wmo_material_overrides"].values():
        path = str(Path(override["texture_local_path"]).resolve())
        authored_file(path, override["sha256"], "texture", root)
        record = authored.get(path)
        if record and record["sha256"] != override["sha256"].casefold():
            raise ValueError("WMO authored texture differs from its scene dependency receipt")
        authored.setdefault(path, {"local_path": path, "sha256": override["sha256"].casefold(),
            "evidence_id": override.get("evidence_id", "authored:" + override["sha256"].casefold()),
            "source": {"kind": "authored WMO per-material diffuse texture", "native_asset": False}})
        override.setdefault("evidence_id", authored[path]["evidence_id"])
    for asset in scene["assets"]:
        if any(key in asset for key in ("material_override", "uv_transform", "vertex_uv_override")):
            if asset["kind"] != "M2":
                raise ValueError("authored donor overrides are restricted to isolated M2 props")
            if "uv_transform" in asset:
                uv_parameters(asset["uv_transform"])
            if "uv_transform" in asset and "vertex_uv_override" in asset:
                raise ValueError("affine and explicit UV overrides cannot be combined")
        for key, path_key, kind in (("material_override", "texture_local_path", "texture"),
                                    ("vertex_uv_override", "path", "uv")):
            override = asset.get(key)
            if key in asset:
                if not isinstance(override, dict) or not {path_key, "sha256"} <= override.keys():
                    raise ValueError("authored override requires an explicit local path and SHA256")
                path = str(Path(override[path_key]).resolve())
                authored_file(path, override["sha256"], kind, root)
                record = authored.get(path)
                if record and record["sha256"] != override["sha256"].casefold():
                    raise ValueError("authored prop hash differs from its scene dependency receipt")
                authored.setdefault(path, {"local_path": path, "sha256": override["sha256"].casefold(),
                    "evidence_id": override.get("evidence_id", "authored:" + override["sha256"].casefold()),
                    "source": {"kind": "authored " + kind, "native_asset": False}})
    unique_sizes = {record["sha256"]: Path(path).stat().st_size for path, record in authored.items()}
    if sum(unique_sizes.values()) > 64 * 1024 * 1024:
        raise ValueError("authored scene inputs exceed the combined 64 MiB budget")
    for path, record in authored.items():
        kind = "texture" if Path(path).suffix.lower() in (".png", ".blp") else "uv"
        authored_file(path, record["sha256"], kind, root)
    scene["derived_sources"] = list(authored.values())
    result = Renderer(options, scene).render()
    verified = []
    for asset in scene["asset_sources"]:
        readback = digest(asset["local_path"])
        if readback != asset["sha256"]:
            raise ValueError("an isolated source asset changed during rendering")
        verified.append({"evidence_id": asset["evidence_id"], "local_path": asset["local_path"],
                         "readback_sha256": readback, "source": asset["source"]})
    result["verified_asset_sources"] = verified
    verified_derived = []
    for path, record in authored.items():
        kind = "texture" if Path(path).suffix.lower() in (".png", ".blp") else "uv"
        authored_file(path, record["sha256"], kind, root)
        verified_derived.append({"evidence_id": record["evidence_id"], "local_path": path,
                                 "readback_sha256": digest(path), "source": record["source"]})
    result["verified_derived_sources"] = verified_derived
    result["source_readback"] = "all extracted source bytes hash-checked before and after rendering"
    result["worker_sha256"] = options["worker_sha256"]
    if digest(__file__) != options["worker_sha256"]:
        raise ValueError("Blender worker implementation changed during rendering")
    write_json(output / "render-result.json", result)


if __name__ == "__main__":
    main()
