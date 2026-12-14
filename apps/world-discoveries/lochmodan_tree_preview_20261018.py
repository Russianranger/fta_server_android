"""Compare both native Loch Modan pine meshes with original and private lighter diffuse artwork."""
import json
from pathlib import Path
import struct

import bpy
from mathutils import Vector

ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\LochModan_Tree_Lightness_20261018")
MODELS = json.loads((ROOT / "Audit/Models.json").read_text(encoding="utf-8"))
PLAN = json.loads((ROOT / "Plan/Deployment.json").read_text(encoding="utf-8"))
TEXTURES = {row["member"].lower(): Path(row["path"]).with_suffix(".png")
            for row in json.loads((ROOT / "Audit/Textures.json").read_text(encoding="utf-8"))}
TEXTURES[PLAN["private_textures"][0]["member"].lower()] = ROOT / "Sources/Pine_Light_Decoded.png"


def mesh(row, before, shift):
    path = row["path"] if before else next(member["path"] for member in PLAN["archives"][0]["members"]
                                          if member["member"] == row["member"])
    raw = Path(path).read_bytes()
    nv, ov = struct.unpack_from("<II", raw, 60)
    vertices = [struct.unpack_from("<3f4B4B3f2f2f", raw, ov + i * 48) for i in range(nv)]
    count, offset = struct.unpack_from("<II", raw, 80)
    assert count == 1
    _, _, length, start = struct.unpack_from("<4I", raw, offset)
    texture = raw[start:start + length].rstrip(b"\0").decode()
    nl, ol = struct.unpack_from("<II", raw, 128)
    lookup = struct.unpack_from("<" + "H" * nl, raw, ol)
    nm, om = struct.unpack_from("<II", raw, 112)
    native_materials = [struct.unpack_from("<HH", raw, om + 4 * i) for i in range(nm)]
    skin = Path(row["skins"][0]["path"]).read_bytes()
    ni, oi, nt, ot = struct.unpack_from("<4I", skin, 4)
    indices = struct.unpack_from("<" + "H" * ni, skin, oi)
    triangles = struct.unpack_from("<" + "H" * nt, skin, ot)
    ns, os = struct.unpack_from("<II", skin, 28)
    sections = [struct.unpack_from("<12H", skin, os + i * 48) for i in range(ns)]
    nb, ob = struct.unpack_from("<II", skin, 36)
    batches = [struct.unpack_from("<12H", skin, ob + i * 24) for i in range(nb)]
    materials = []
    for flags, blend in native_materials:
        assert blend in (0, 1)
        material = bpy.data.materials.new(texture + str(blend))
        material.use_nodes = True
        material.use_backface_culling = not bool(flags & 4)
        nodes = material.node_tree.nodes
        nodes.clear()
        image = nodes.new("ShaderNodeTexImage")
        image.image = bpy.data.images.load(str(TEXTURES[texture.lower()]), check_existing=True)
        emission = nodes.new("ShaderNodeEmission")
        output = nodes.new("ShaderNodeOutputMaterial")
        material.node_tree.links.new(image.outputs["Color"], emission.inputs["Color"])
        shader = emission.outputs[0]
        if blend == 1:
            material.blend_method = "CLIP"
            material.alpha_threshold = 0.5
            transparent = nodes.new("ShaderNodeBsdfTransparent")
            mix = nodes.new("ShaderNodeMixShader")
            material.node_tree.links.new(image.outputs["Alpha"], mix.inputs[0])
            material.node_tree.links.new(transparent.outputs[0], mix.inputs[1])
            material.node_tree.links.new(shader, mix.inputs[2])
            shader = mix.outputs[0]
        material.node_tree.links.new(shader, output.inputs[0])
        materials.append(material)
    faces, material_indices = [], []
    for batch in batches:
        assert lookup[batch[8]] == 0
        section = sections[batch[2]]
        for n in range(section[4], section[4] + section[5], 3):
            faces.append(tuple(indices[triangles[n + j]] for j in range(3)))
            material_indices.append(batch[5])
    data = bpy.data.meshes.new(row["member"])
    data.from_pydata([vertex[:3] for vertex in vertices], [], faces)
    data.update()
    for material in materials:
        data.materials.append(material)
    uv = data.uv_layers.new(name="Unchanged Native UV")
    for polygon, material_index in zip(data.polygons, material_indices):
        polygon.material_index = material_index
        for loop in polygon.loop_indices:
            vertex = vertices[data.loops[loop].vertex_index]
            uv.data[loop].uv = (vertex[14], 1 - vertex[15])
    obj = bpy.data.objects.new(row["member"], data)
    bpy.context.collection.objects.link(obj)
    obj.location.x = shift
    return obj


bpy.ops.wm.read_factory_settings(use_empty=True)
objects = []
labels = []
for before, shifts in ((True, (-17, -7)), (False, (7, 17))):
    for number, shift in zip((2, 7), shifts):
        row = next(row for row in MODELS if row["member"].endswith(f"{number:02}.M2"))
        objects.append(mesh(row, before, shift))
        labels.append((shift, ("BEFORE" if before else "LIGHTER") + f"  Pine {number:02}"))
bpy.context.view_layer.update()
coords = [obj.matrix_world @ vertex.co for obj in objects for vertex in obj.data.vertices]
low = Vector(tuple(min(value[k] for value in coords) for k in range(3)))
high = Vector(tuple(max(value[k] for value in coords) for k in range(3)))
center = (low + high) * 0.5
camera_data = bpy.data.cameras.new("Fixed Diagnostic Camera")
camera = bpy.data.objects.new("Camera", camera_data)
bpy.context.collection.objects.link(camera)
camera.location = center + Vector((0, -60, 8))
camera.rotation_euler = (center - camera.location).to_track_quat("-Z", "Y").to_euler()
camera_data.type = "ORTHO"
camera_data.ortho_scale = max(high.x - low.x, (high.z - low.z) * 2) * 1.15
label_material = bpy.data.materials.new("Diagnostic Labels")
label_material.use_nodes = True
label_material.node_tree.nodes.clear()
label_emission = label_material.node_tree.nodes.new("ShaderNodeEmission")
label_emission.inputs["Color"].default_value = (0.7, 0.7, 0.7, 1)
label_output = label_material.node_tree.nodes.new("ShaderNodeOutputMaterial")
label_material.node_tree.links.new(label_emission.outputs[0], label_output.inputs[0])
for x, text in labels:
    font = bpy.data.curves.new(text, "FONT")
    font.body, font.size, font.align_x = text, 0.65, "CENTER"
    font.materials.append(label_material)
    obj = bpy.data.objects.new(text, font)
    bpy.context.collection.objects.link(obj)
    obj.location = (x, -7, -1)
    obj.rotation_euler = camera.rotation_euler
scene = bpy.context.scene
scene.camera = camera
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x, scene.render.resolution_y = 1800, 900
scene.render.resolution_percentage = 100
scene.world = bpy.data.worlds.new("Neutral Diagnostic Background")
scene.world.color = (0.06, 0.06, 0.06)
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = str(ROOT / "Previews/Native_Pines_Before_After.png")
bpy.ops.render.render(write_still=True)
