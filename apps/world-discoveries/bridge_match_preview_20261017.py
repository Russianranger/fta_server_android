"""Render the unchanged native bridge and a fence/end-post assembly with matched diffuse materials."""
import json
from pathlib import Path
import struct
import sys

import bpy
from mathutils import Vector

ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Duskwood_Elwynn_Wood_Set_20261017")
SOURCES = json.loads((ROOT / "Audit/Sources.json").read_text(encoding="utf-8"))
BEFORE = "--before" in sys.argv
TEXTURES = {r["member"].lower(): Path(r["path"]).with_suffix(".png") for r in SOURCES if r.get("path")}
if not BEFORE:
    for row in json.loads((ROOT / "Plan/Bridge.json").read_text(encoding="utf-8"))["textures"]:
        source = Path(row["source_artwork"])
        TEXTURES[row["member"].lower()] = source.with_name(source.stem + "_Decoded.png")


def model(name):
    return next(r for r in SOURCES if Path(r["member"].replace("\\", "/")).name.lower() == name.lower())


def mesh(row):
    raw = Path(row["model_path"]).read_bytes()
    nv, ov = struct.unpack_from("<II", raw, 60)
    vertices = [struct.unpack_from("<3f4B4B3f2f2f", raw, ov + i * 48) for i in range(nv)]
    nl, ol = struct.unpack_from("<II", raw, 128)
    lookup = struct.unpack_from("<" + "H" * nl, raw, ol)
    skin = Path(row["skin_path"]).read_bytes()
    ni, oi, nt, ot = struct.unpack_from("<4I", skin, 4)
    indices = struct.unpack_from("<" + "H" * ni, skin, oi)
    triangles = struct.unpack_from("<" + "H" * nt, skin, ot)
    ns, os = struct.unpack_from("<II", skin, 28)
    sections = [struct.unpack_from("<12H", skin, os + i * 48) for i in range(ns)]
    nb, ob = struct.unpack_from("<II", skin, 36)
    batches = [struct.unpack_from("<12H", skin, ob + i * 24) for i in range(nb)]
    faces, materials, seen = [], [], set()
    for batch in batches:
        if batch[2] in seen:
            continue
        seen.add(batch[2])
        section = sections[batch[2]]
        for n in range(section[4], section[4] + section[5], 3):
            faces.append(tuple(indices[triangles[n + j]] for j in range(3)))
            materials.append(lookup[batch[8]])
    data = bpy.data.meshes.new(row["member"])
    data.from_pydata([v[:3] for v in vertices], [], faces)
    data.update()
    obj = bpy.data.objects.new(row["member"], data)
    bpy.context.collection.objects.link(obj)
    for name in row["textures"]:
        material = bpy.data.materials.new(name)
        material.use_nodes = True
        nodes = material.node_tree.nodes
        nodes.clear()
        image = nodes.new("ShaderNodeTexImage")
        image.image = bpy.data.images.load(str(TEXTURES[name.lower()]), check_existing=True)
        emission = nodes.new("ShaderNodeEmission")
        output = nodes.new("ShaderNodeOutputMaterial")
        material.node_tree.links.new(image.outputs["Color"], emission.inputs["Color"])
        material.node_tree.links.new(emission.outputs[0], output.inputs[0])
        data.materials.append(material)
    uv = data.uv_layers.new(name="Unmodified Native UV")
    for polygon, material in zip(data.polygons, materials):
        polygon.material_index = material
        for loop in polygon.loop_indices:
            vertex = vertices[data.loops[loop].vertex_index]
            uv.data[loop].uv = (vertex[14], 1 - vertex[15])
    return obj


def render(objects, name, angle, resolution):
    coords = [obj.matrix_world @ vertex.co for obj in objects for vertex in obj.data.vertices]
    low = Vector(tuple(min(v[k] for v in coords) for k in range(3)))
    high = Vector(tuple(max(v[k] for v in coords) for k in range(3)))
    center, extent = (low + high) * 0.5, max(high - low)
    camera_data = bpy.data.cameras.new("Camera")
    camera = bpy.data.objects.new("Camera", camera_data)
    bpy.context.collection.objects.link(camera)
    camera.location = center + Vector(angle) * extent
    camera.rotation_euler = (center - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = extent * 1.25
    scene = bpy.context.scene
    scene.camera = camera
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = resolution
    scene.render.resolution_percentage = 100
    scene.world = bpy.data.worlds.new("Neutral Diagnostic Background")
    scene.world.color = (0.05, 0.05, 0.05)
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "Medium High Contrast"
    scene.render.image_settings.file_format = "PNG"
    suffix = "_Before_Family" if BEFORE else "_Brown"
    scene.render.filepath = str(ROOT / "Previews" / (name + suffix + ".png"))
    bpy.ops.render.render(write_still=True)


bpy.ops.wm.read_factory_settings(use_empty=True)
render([mesh(model("ElwynnFootbridge.m2"))], "Bridge", (0.85, -1.5, 0.8), (1400, 900))
bpy.ops.wm.read_factory_settings(use_empty=True)
fence = mesh(model("ElwynnWoodFence01.m2"))
post = mesh(model("ElwynnWoodPost01.m2"))
# The rail mesh includes its internal posts; show its separate shared-texture endpoint beside it.
fence_min = min(v.co.x for v in fence.data.vertices)
post_max = max(v.co.x for v in post.data.vertices)
post.location.x = fence_min - post_max + 0.05
bpy.context.view_layer.update()
render([fence, post], "Fence_With_Shared_Post", (0.25, -1.5, 0.5), (1400, 650))
bpy.ops.wm.read_factory_settings(use_empty=True)
render([mesh(model("ElwynnFenceSimple.m2"))], "Simple_Fence", (1.5, -0.5, 0.5), (1400, 650))
