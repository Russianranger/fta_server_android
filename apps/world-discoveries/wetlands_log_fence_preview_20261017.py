"""Render native log-fence and end-post meshes with their original or private darker atlas."""
import json
from pathlib import Path
import struct
import sys

import bpy
from mathutils import Vector

ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Duskwood_Wetlands_Private_Wood_20261017")
BEFORE = "--before" in sys.argv
MODELS = json.loads((ROOT / "Audit/Fence_Models.json").read_text(encoding="utf-8"))
PLAN = json.loads((ROOT / "Plan/Deployment.json").read_text(encoding="utf-8"))
TEXTURES = {row["member"].lower(): Path(row["path"]).with_suffix(".png") for row in
            json.loads((ROOT / "Audit/Fence_Textures.json").read_text(encoding="utf-8"))}
for row in PLAN["private_textures"]:
    source = Path(row["source_artwork"])
    TEXTURES[row["member"].lower()] = source.with_name(source.stem + "_Decoded.png")


def mesh(row):
    path = row["path"] if BEFORE else next(m["path"] for m in PLAN["archives"][0]["members"]
                                          if m["member"] == row["member"])
    raw = Path(path).read_bytes()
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
    count, start = struct.unpack_from("<II", raw, 80)
    assert count == 1
    _, _, length, offset = struct.unpack_from("<4I", raw, start)
    texture = raw[offset:offset + length].rstrip(b"\0").decode()
    material = bpy.data.materials.new(texture)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    nodes.clear()
    image = nodes.new("ShaderNodeTexImage")
    image.image = bpy.data.images.load(str(TEXTURES[texture.lower()]), check_existing=True)
    emission = nodes.new("ShaderNodeEmission")
    output = nodes.new("ShaderNodeOutputMaterial")
    material.node_tree.links.new(image.outputs["Color"], emission.inputs["Color"])
    material.node_tree.links.new(emission.outputs[0], output.inputs[0])
    faces, seen = [], set()
    for batch in batches:
        if batch[2] in seen:
            continue
        seen.add(batch[2])
        section = sections[batch[2]]
        assert lookup[batch[8]] == 0
        for n in range(section[4], section[4] + section[5], 3):
            faces.append(tuple(indices[triangles[n + j]] for j in range(3)))
    data = bpy.data.meshes.new(row["member"])
    data.from_pydata([v[:3] for v in vertices], [], faces)
    data.update()
    data.materials.append(material)
    obj = bpy.data.objects.new(row["member"], data)
    bpy.context.collection.objects.link(obj)
    uv = data.uv_layers.new(name="Unchanged Native UV")
    for polygon in data.polygons:
        for loop in polygon.loop_indices:
            vertex = vertices[data.loops[loop].vertex_index]
            uv.data[loop].uv = (vertex[14], 1 - vertex[15])
    return obj


bpy.ops.wm.read_factory_settings(use_empty=True)
fence, post = mesh(MODELS[0]), mesh(MODELS[3])
axis = max((0, 1), key=lambda k: max(v.co[k] for v in fence.data.vertices) -
           min(v.co[k] for v in fence.data.vertices))
post_center = (min(v.co[axis] for v in post.data.vertices) + max(v.co[axis] for v in post.data.vertices)) / 2
end = max(v.co[axis] for v in fence.data.vertices)
post.location[axis] = end - post_center
bpy.context.view_layer.update()
coords = [obj.matrix_world @ vertex.co for obj in (fence, post) for vertex in obj.data.vertices]
low = Vector(tuple(min(v[k] for v in coords) for k in range(3)))
high = Vector(tuple(max(v[k] for v in coords) for k in range(3)))
center, extent = (low + high) * 0.5, max(high - low)
camera_data = bpy.data.cameras.new("Camera")
camera = bpy.data.objects.new("Camera", camera_data)
bpy.context.collection.objects.link(camera)
angle = (1.5, -0.65, 0.65) if axis == 1 else (0.65, -1.5, 0.65)
camera.location = center + Vector(angle) * extent
camera.rotation_euler = (center - camera.location).to_track_quat("-Z", "Y").to_euler()
camera_data.type = "ORTHO"
camera_data.ortho_scale = extent * 1.25
scene = bpy.context.scene
scene.camera = camera
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x, scene.render.resolution_y = 1200, 800
scene.render.resolution_percentage = 100
scene.world = bpy.data.worlds.new("Neutral Diagnostic Background")
scene.world.color = (0.05, 0.05, 0.05)
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "Medium High Contrast"
scene.render.image_settings.file_format = "PNG"
name = "Wetlands_Log_Fence_Before" if BEFORE else "Wetlands_Log_Fence_Dark"
scene.render.filepath = str(ROOT / "Previews" / (name + ".png"))
bpy.ops.render.render(write_still=True)
