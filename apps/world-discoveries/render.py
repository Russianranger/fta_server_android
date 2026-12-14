"""Render original geometry/UVs with decoded output textures; no offline downport."""
import bpy
import json
import math
import struct
import sys
from pathlib import Path
from mathutils import Vector

ROOT=Path(sys.argv[sys.argv.index('--')+1]).resolve()
inventory=json.loads((ROOT/'Reports/Assets.json').read_text())
selected=sys.argv[sys.argv.index('--')+2:] if '--' in sys.argv else []
out=ROOT/'Previews/Models'
out.mkdir(parents=True,exist_ok=True)
for model in inventory['models']:
    stem=model['key']
    if selected and stem not in selected:
        continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    raw=Path(model['model']).read_bytes()
    data=raw[8:8+struct.unpack_from('<I',raw,4)[0]] if raw[:4]==b'MD21' else raw
    nv,ov=struct.unpack_from('<II',data,60)
    vertices=[struct.unpack_from('<3f4B4B3f2f2f',data,ov+i*48) for i in range(nv)]
    nm,om=struct.unpack_from('<II',data,112)
    materials=[struct.unpack_from('<HH',data,om+i*4) for i in range(nm)]
    nl,ol=struct.unpack_from('<II',data,128)
    lookup=struct.unpack_from('<'+'H'*nl,data,ol)
    skin=Path(model['skins'][0]).read_bytes()
    ni,oi,nt,ot=struct.unpack_from('<4I',skin,4)
    indices=struct.unpack_from('<'+'H'*ni,skin,oi)
    triangles=struct.unpack_from('<'+'H'*nt,skin,ot)
    ns,os=struct.unpack_from('<II',skin,28)
    sections=[struct.unpack_from('<12H',skin,os+i*48) for i in range(ns)]
    nb,ob=struct.unpack_from('<II',skin,36)
    batches=[struct.unpack_from('<12H',skin,ob+i*24) for i in range(nb)]
    textures=model['textures']
    mats=[]
    for name in textures:
        mat=bpy.data.materials.new(name)
        mat.use_nodes=True
        tex=mat.node_tree.nodes.new('ShaderNodeTexImage')
        tex.image=bpy.data.images.load(str(ROOT/'Previews/Textures'/Path(name).with_suffix('.png').name))
        node=mat.node_tree.nodes['Principled BSDF']
        mat.node_tree.links.new(tex.outputs['Color'],node.inputs['Base Color'])
        node.inputs['Roughness'].default_value=0.85
        node.inputs['Specular'].default_value=0.18
        emission=mat.node_tree.nodes.new('ShaderNodeEmission')
        mat.node_tree.links.new(tex.outputs['Color'],emission.inputs['Color'])
        emission.inputs['Strength'].default_value=0.85
        mat.node_tree.links.new(emission.outputs[0],mat.node_tree.nodes['Material Output'].inputs['Surface'])
        # Inspect painted diffuse directly; alpha can be a reflection mask instead of a cutout.
        mats.append(mat)
    faces=[]
    face_material=[]
    clipped_materials={}
    seen=set()
    for batch in batches:
        sec=batch[2]
        material=batch[5]
        texcombo=batch[8]
        if materials[material][1]>1 or sec in seen:
            continue
        seen.add(sec)
        texture=lookup[texcombo]
        mat_index=texture
        if materials[material][1]==1:
            if texture not in clipped_materials:
                mat=mats[texture].copy()
                mat.name+=' cutout'
                nodes=mat.node_tree.nodes
                tex=next(n for n in nodes if n.type=='TEX_IMAGE')
                emit=next(n for n in nodes if n.type=='EMISSION')
                transparent=nodes.new('ShaderNodeBsdfTransparent')
                mix=nodes.new('ShaderNodeMixShader')
                mat.node_tree.links.new(tex.outputs['Alpha'],mix.inputs[0])
                mat.node_tree.links.new(transparent.outputs[0],mix.inputs[1])
                mat.node_tree.links.new(emit.outputs[0],mix.inputs[2])
                mat.node_tree.links.new(mix.outputs[0],nodes['Material Output'].inputs['Surface'])
                mat.blend_method='CLIP'
                mat.alpha_threshold=0.5
                clipped_materials[texture]=len(mats)
                mats.append(mat)
            mat_index=clipped_materials[texture]
        section=sections[sec]
        first,count=section[4],section[5]
        for j in range(first,first+count,3):
            faces.append(tuple(indices[k] for k in triangles[j:j+3]))
            face_material.append(mat_index)
    assert faces,(stem,'no base surface faces')
    mesh=bpy.data.meshes.new(stem)
    mesh.from_pydata([v[:3] for v in vertices],[],faces)
    mesh.update()
    obj=bpy.data.objects.new(stem,mesh)
    bpy.context.collection.objects.link(obj)
    for mat in mats:
        mesh.materials.append(mat)
    uv=mesh.uv_layers.new()
    for poly,material in zip(mesh.polygons,face_material):
        poly.material_index=material
        poly.use_smooth=True
        for loop in poly.loop_indices:
            v=vertices[mesh.loops[loop].vertex_index]
            uv.data[loop].uv=(v[14],1-v[15])
    mesh.use_auto_smooth=True
    mesh.normals_split_custom_set_from_vertices([v[11:14] for v in vertices])
    glb_dir=ROOT/'Previews/GLB'
    glb_dir.mkdir(parents=True,exist_ok=True)
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(glb_dir/(stem+'.glb')),export_format='GLB',use_selection=True)
    used={i for f in faces for i in f}
    coords=[Vector(vertices[i][:3]) for i in used]
    lo=Vector(tuple(min(p[d] for p in coords) for d in range(3)))
    hi=Vector(tuple(max(p[d] for p in coords) for d in range(3)))
    center=(hi+lo)/2
    extents=hi-lo
    direction=Vector((0.4,-1.0,0.8))
    if stem.startswith('coffin_'):
        direction=Vector((0.4,-0.9,1.2))
    elif stem.startswith('mound_'):
        direction=Vector((0.3,-0.7,1.0))
    elif stem.startswith('cheese_'):
        direction=Vector((0.4,-0.7,1.0))
    elif stem.startswith('winevat_'):
        direction=Vector((0.6,-1.0,0.75))
    camera_data=bpy.data.cameras.new('Camera')
    camera=bpy.data.objects.new('Camera',camera_data)
    bpy.context.collection.objects.link(camera)
    camera.location=center+direction*max(extents)*3
    camera.rotation_euler=(center-camera.location).to_track_quat('-Z','Y').to_euler()
    camera_data.type='ORTHO'
    screen=camera.rotation_euler.to_matrix().inverted()
    projected=[screen@(p-center) for p in coords]
    width=max(p.x for p in projected)-min(p.x for p in projected)
    height=max(p.y for p in projected)-min(p.y for p in projected)
    # An asymmetric native mesh need not project around the centre of its axis-aligned bounds.
    frame_offset=Vector(((max(p.x for p in projected)+min(p.x for p in projected))/2,
                         (max(p.y for p in projected)+min(p.y for p in projected))/2,0))
    camera.location+=camera.rotation_euler.to_matrix()@frame_offset
    camera_data.ortho_scale=max(width,height*(768/512))*1.15
    scene=bpy.context.scene
    scene.camera=camera
    scene.render.engine='BLENDER_EEVEE'
    scene.eevee.taa_render_samples=32
    scene.world=bpy.data.worlds.new('World')
    scene.world.use_nodes=True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value=(0.15,0.18,0.23,1)
    scene.world.node_tree.nodes['Background'].inputs[1].default_value=0.8
    for label,location,power,size in [('Key',camera.location+Vector((1,1,2))*max(extents),650,4),
                                     ('Fill',camera.location+Vector((-2,1,-1))*max(extents),350,3)]:
        light_data=bpy.data.lights.new(label,'AREA')
        light_data.energy=power*max(extents)**2
        light_data.size=size*max(extents)
        light=bpy.data.objects.new(label,light_data)
        bpy.context.collection.objects.link(light)
        light.location=location
        light.rotation_euler=(center-light.location).to_track_quat('-Z','Y').to_euler()
    scene.view_settings.view_transform='Standard'
    scene.view_settings.look='Medium High Contrast'
    scene.render.resolution_x=768
    scene.render.resolution_y=512
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.film_transparent=True
    scene.render.filepath=str(out/(stem+'.png'))
    bpy.ops.render.render(write_still=True)
    print('RENDERED',stem,len(faces),flush=True)
