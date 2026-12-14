"""Diagnostic views of the original bridge meshes and their effective diffuse textures."""
import json
from pathlib import Path
import struct
import sys

import bpy
from mathutils import Vector

ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Duskwood_Discovery_Balance_20261017")
sources = json.loads((ROOT / "Audit/Bridge_Sources.json").read_text(encoding="utf-8"))
textures = {}
for row in sources:
    if row.get("path"):
        textures.setdefault(row["member"].lower(), Path(row["path"]).with_suffix(".png"))
candidate = "--candidate" in sys.argv
if candidate:
    textures[r"dungeons\textures\wood\elwynnplankbottom02.blp"] = ROOT / "Sources/Bridge_Light_Decoded.png"
    textures[r"dungeons\textures\wood\elwynnfence.blp"] = ROOT / "Sources/Bridge_Posts_Light_Decoded.png"
for model in (r for r in sources if r.get("model_path") and r["member"].lower().endswith(".m2")):
    if candidate and "ElwynnFootbridge" not in model["member"]:
        continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path = Path(model["model_path"])
    raw = path.read_bytes()
    nv, ov = struct.unpack_from("<II", raw, 60)
    vertices = [struct.unpack_from("<3f4B4B3f2f2f", raw, ov + i * 48) for i in range(nv)]
    nl, ol = struct.unpack_from("<II", raw, 128)
    lookup = struct.unpack_from("<" + "H" * nl, raw, ol)
    skin = path.with_name(path.stem + "00.skin").read_bytes()
    ni, oi, nt, ot = struct.unpack_from("<4I", skin, 4)
    indices = struct.unpack_from("<" + "H" * ni, skin, oi)
    triangles = struct.unpack_from("<" + "H" * nt, skin, ot)
    ns, os = struct.unpack_from("<II", skin, 28)
    sections = [struct.unpack_from("<12H", skin, os + i * 48) for i in range(ns)]
    nb, ob = struct.unpack_from("<II", skin, 36)
    batches = [struct.unpack_from("<12H", skin, ob + i * 24) for i in range(nb)]
    mats = []
    for name in model["textures"]:
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nodes = mat.node_tree.nodes
        nodes.clear()
        image = nodes.new("ShaderNodeTexImage")
        image.image = bpy.data.images.load(str(textures[name.lower()]))
        emission = nodes.new("ShaderNodeEmission")
        output = nodes.new("ShaderNodeOutputMaterial")
        mat.node_tree.links.new(image.outputs["Color"], emission.inputs["Color"])
        mat.node_tree.links.new(emission.outputs[0], output.inputs[0])
        mats.append(mat)
    faces, material_indices, seen = [], [], set()
    for batch in batches:
        if batch[2] in seen:
            continue
        seen.add(batch[2])
        section = sections[batch[2]]
        for n in range(section[4], section[4] + section[5], 3):
            faces.append(tuple(indices[triangles[n + j]] for j in range(3)))
            material_indices.append(lookup[batch[8]])
    mesh = bpy.data.meshes.new(path.stem)
    mesh.from_pydata([v[:3] for v in vertices], [], faces)
    mesh.update()
    obj = bpy.data.objects.new(path.stem, mesh)
    bpy.context.collection.objects.link(obj)
    for mat in mats:
        mesh.materials.append(mat)
    uv = mesh.uv_layers.new(name="Native UV")
    for polygon, material in zip(mesh.polygons, material_indices):
        polygon.material_index = material
        for loop in polygon.loop_indices:
            v = vertices[mesh.loops[loop].vertex_index]
            uv.data[loop].uv = (v[14], 1 - v[15])
    center = sum((Vector(v[:3]) for v in vertices), Vector()) / len(vertices)
    extent = max(max(v[k] for v in vertices) - min(v[k] for v in vertices) for k in range(3))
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
    scene.render.resolution_x = 1400
    scene.render.resolution_y = 900
    scene.render.resolution_percentage = 100
    scene.world = bpy.data.worlds.new("Diagnostic Background")
    scene.world.color = (0.05, 0.05, 0.05)
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "Medium High Contrast"
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(ROOT / "Audit" / (path.stem + ("_Light.png" if candidate else "_Current.png")))
    bpy.ops.render.render(write_still=True)
