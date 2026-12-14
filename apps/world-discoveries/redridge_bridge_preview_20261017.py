"""Preview the original Wetlands bridge geometry and UVs with shared or private materials."""
import json
from pathlib import Path
import struct
import sys

import bpy
from mathutils import Vector

ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Duskwood_Redridge_Bridge_Private_20261017")
if "--asset-root" in sys.argv:
    ROOT = Path(sys.argv[sys.argv.index("--asset-root") + 1])
MODEL = r"WORLD\WMO\KHAZMODAN\COLLIDABLEDOODADS\WETLANDSFOOTBRIDGE\WETLANDSFOOTBRIDGE01.WMO"
BEFORE = "--before" in sys.argv
APPROX = "--duskwood-approx" in sys.argv


def chunks(raw):
    offset = 0
    result = {}
    while offset < len(raw):
        tag, size = struct.unpack_from("<4sI", raw, offset)
        assert offset + size + 8 <= len(raw)
        result[tag[::-1].decode()] = raw[offset + 8:offset + 8 + size]
        offset += size + 8
    assert offset == len(raw)
    return result


plan = json.loads((ROOT / "Plan/Deployment.json").read_text(encoding="utf-8"))
source_root = Path(plan.get("preview_source_root", str(ROOT)))
models = json.loads((source_root / "Audit/Models.json").read_text(encoding="utf-8"))
model = next(row for row in models if row["member"].lower() == MODEL.lower())
fallback = model["path"] if BEFORE else plan["archives"][0]["members"][0]["path"]
model_path = plan.get("preview_model_path", fallback)
root_chunks = chunks(Path(model_path).read_bytes())
textures = {row["member"].lower(): Path(row["path"]).with_suffix(".png") for row in
            json.loads((source_root / "Audit/Textures.json").read_text(encoding="utf-8"))}
source_plan = json.loads((source_root / "Plan/Deployment.json").read_text(encoding="utf-8"))
for row in source_plan["private_textures"]:
    source = Path(row["source_artwork"])
    textures[row["member"].lower()] = source.with_name(source.stem + "_Decoded.png")
if not BEFORE:
    for row in plan["private_textures"]:
        source = Path(row["source_artwork"])
        textures[row["member"].lower()] = source.with_name(source.stem + "_Decoded.png")

bpy.ops.wm.read_factory_settings(use_empty=True)
materials = []
for offset in range(0, len(root_chunks["MOMT"]), 64):
    texture, = struct.unpack_from("<I", root_chunks["MOMT"], offset + 12)
    strings = root_chunks["MOTX"]
    name = strings[texture:strings.index(0, texture)].decode()
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    nodes.clear()
    image = nodes.new("ShaderNodeTexImage")
    image.image = bpy.data.images.load(str(textures[name.lower()]), check_existing=True)
    emission = nodes.new("ShaderNodeEmission")
    output = nodes.new("ShaderNodeOutputMaterial")
    color = image.outputs["Color"]
    if APPROX:
        # An illustrative cool ambient cast, applied identically to both palettes; not a game capture.
        multiply = nodes.new("ShaderNodeMixRGB")
        multiply.blend_type = "MULTIPLY"
        multiply.inputs[0].default_value = 1
        multiply.inputs[2].default_value = (0.22, 0.52, 0.76, 1)
        material.node_tree.links.new(color, multiply.inputs[1])
        color = multiply.outputs[0]
    material.node_tree.links.new(color, emission.inputs["Color"])
    material.node_tree.links.new(emission.outputs[0], output.inputs[0])
    materials.append(material)

objects = []
for group in model["groups"]:
    group_chunks = chunks(chunks(Path(group["path"]).read_bytes())["MOGP"][68:])
    vertices = [row for row in struct.iter_unpack("<3f", group_chunks["MOVT"])]
    uv_values = [row for row in struct.iter_unpack("<2f", group_chunks["MOTV"])]
    indices = struct.unpack("<" + "H" * (len(group_chunks["MOVI"]) // 2), group_chunks["MOVI"])
    faces, face_materials = [], []
    for batch in struct.iter_unpack("<6hI3H2B", group_chunks["MOBA"]):
        start, count, material = batch[6], batch[7], batch[11]
        assert count % 3 == 0 and material < len(materials)
        for index in range(start, start + count, 3):
            faces.append(indices[index:index + 3])
            face_materials.append(material)
    data = bpy.data.meshes.new(group["member"])
    data.from_pydata(vertices, [], faces)
    data.update()
    obj = bpy.data.objects.new(group["member"], data)
    bpy.context.collection.objects.link(obj)
    objects.append(obj)
    for material in materials:
        data.materials.append(material)
    uv = data.uv_layers.new(name="Unchanged Native UV")
    for polygon, material in zip(data.polygons, face_materials):
        polygon.material_index = material
        for loop in polygon.loop_indices:
            u, v = uv_values[data.loops[loop].vertex_index]
            uv.data[loop].uv = (u, 1 - v)

coords = [vertex.co for obj in objects for vertex in obj.data.vertices]
low = Vector(tuple(min(v[k] for v in coords) for k in range(3)))
high = Vector(tuple(max(v[k] for v in coords) for k in range(3)))
center, extent = (low + high) * 0.5, max(high - low)
camera_data = bpy.data.cameras.new("Camera")
camera = bpy.data.objects.new("Camera", camera_data)
bpy.context.collection.objects.link(camera)
camera.location = center + Vector((0.85, -1.5, 0.8)) * extent
camera.rotation_euler = (center - camera.location).to_track_quat("-Z", "Y").to_euler()
camera_data.type = "ORTHO"
camera_data.ortho_scale = extent * 1.2
scene = bpy.context.scene
scene.camera = camera
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x, scene.render.resolution_y = 1400, 900
scene.render.resolution_percentage = 100
scene.world = bpy.data.worlds.new("Neutral Diagnostic Background")
scene.world.color = (0.05, 0.05, 0.05)
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "Medium High Contrast"
scene.render.image_settings.file_format = "PNG"
name = "Bridge_Before" if BEFORE else "Bridge_Private_Brown"
scene.render.filepath = str(ROOT / "Previews" / (name + ("_DuskwoodApprox" if APPROX else "") + ".png"))
bpy.ops.render.render(write_still=True)
