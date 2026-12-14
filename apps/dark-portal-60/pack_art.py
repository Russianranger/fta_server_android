"""Package UV-aligned artwork with exact native alpha and unchanged model/skin geometry."""
from dataclasses import replace
from pathlib import Path
import struct
import sys
from raid60 import common, ROOT
from physics_companions import copy_companion, companion_asset

sys.path.insert(0,r'G:\WoW Stuff\WotLK_PNG_to_BLP_DXT5_Converter')
import wotlk_blp_decoder as dec
from png_to_wotlk_blp_fixed_v6_exe_ready import build_blp2_paletted
from PIL import Image


def levels(raw):
    meta=dec._inspect_bytes(raw)
    assert meta.magic=='BLP2'
    offsets=struct.unpack_from('<16I',raw,20);sizes=struct.unpack_from('<16I',raw,84)
    result=[]
    for i in range(meta.mip_count):
        m=replace(meta,width=max(1,meta.width>>i),height=max(1,meta.height>>i),
                  mip_offset=offsets[i],mip_length=sizes[i])
        result.append((dec._decode_palette if m.encoding==1 else dec._decode_dxt if m.encoding==2
                       else dec._decode_raw3)(raw,m))
    return result


def target(member):
    p=ROOT/'Payload/assets'/member.replace('\\','/');p.parent.mkdir(parents=True,exist_ok=True)
    return p


def encode(paint,original,member,limit):
    native=levels(Path(original['path']).read_bytes())
    source=native[0];factor=min(2,limit/max(source.size))
    size=(round(source.width*factor),round(source.height*factor))
    rgb=paint.convert('RGB').resize(size,Image.Resampling.LANCZOS)
    mips=[];w,h=size;alphas=[]
    while True:
        im=rgb.resize((w,h),Image.Resampling.LANCZOS).convert('RGBA')
        exact=next((p for p in native if p.size==(w,h)),None)
        alpha=(exact if exact is not None else min(native,key=lambda p:abs(p.width-w)+abs(p.height-h)))
        a=alpha.getchannel('A').resize((w,h),Image.Resampling.NEAREST)
        im.putalpha(a);mips.append(im);alphas.append(common.sha(a.tobytes()))
        if w==h==1:break
        w,h=max(1,w//2),max(1,h//2)
    # PalA8 is a native WotLK BLP2 format. The separate alpha plane is lossless at every mip.
    raw=build_blp2_paletted(mips,8);target(member).write_bytes(raw)
    decoded=levels(raw)
    assert len(decoded)==len(mips)
    assert [common.sha(p.getchannel('A').tobytes()) for p in decoded]==alphas
    assert max(decoded[0].size)<=limit
    png=ROOT/'Art/Decoded'/Path(member.replace('\\','/')).with_suffix('.png')
    png.parent.mkdir(parents=True,exist_ok=True);decoded[0].save(png)
    return dict(member=member,path=str(target(member)),png=str(png),native_source=original['member'],
                size=size,format='BLP2 PalA8',all_mip_alpha_exact=True,alpha_sha256=alphas,sha256=common.sha(raw))


def clone(model,member,texture,original_texture,proof):
    raw=Path(model['path']).read_bytes();wrapped=raw[:4]==b'MD21'
    old=raw[8:8+struct.unpack_from('<I',raw,4)[0]] if wrapped else raw
    assert old[:4]==b'MD20'
    data=bytearray(old);nt,ot=struct.unpack_from('<II',data,80);allowed=set();bindings={}
    primary_count=0
    for i,t in enumerate(model['textures']):
        primary=t['type']==2 or t['path'].lower()==original_texture['member'].lower()
        if primary:
            primary_count+=1;bindings[str(i)]=texture['png']
            if t['type']==0:
                name=(texture['member']+'\0').encode('ascii')
                struct.pack_into('<II',data,ot+i*16+8,len(name),len(data));data.extend(name)
                allowed.update(range(ot+i*16+8,ot+i*16+16))
        else:
            assert t['dependency'] and t['dependency'].get('png'),(member,i,t)
            bindings[str(i)]=t['dependency']['png']
    assert primary_count,(member,'Missing primary binding')
    nv,ov=struct.unpack_from('<II',old,60)
    assert data[ov:ov+nv*48]==old[ov:ov+nv*48]
    assert all(a==b or i in allowed for i,(a,b) in enumerate(zip(old,data)))
    result=struct.pack('<4sI',b'MD21',len(data))+data+raw[8+len(old):] if wrapped else bytes(data)
    target(member).write_bytes(result);skins=[]
    for i,s in enumerate(model['skins']):
        skin=member[:-3]+f'{i:02d}.skin';b=Path(s['path']).read_bytes();target(skin).write_bytes(b)
        assert target(skin).read_bytes()==b;skins.append(skin)
    with common.Effective(common.CLIENTS['chromiecraft']) as effective:
        physics = copy_companion(model['member'], member, target, effective.read)
    proof.append(dict(member=member,source=model['member'],sha256=common.sha(result),
        vertices=nv,vertex_uv_skin_bytes_unchanged=True,all_other_model_bytes_unchanged=True,
        ribbons=struct.unpack_from('<I',old,288)[0],particles=struct.unpack_from('<I',old,296)[0],
        physics=physics))
    return dict(model=str(target(member)),skin=str(target(skins[0])),textures=bindings)


def apply_component_repairs(textures, components):
    manifest = ROOT / 'Art/Component_Repairs.json'
    if not manifest.exists():
        return
    for repair in common.load(manifest):
        member = repair['member']
        index = next(i for i, t in enumerate(textures) if t['member'].lower() == member.lower())
        current = textures[index]
        assert current['sha256'] in (repair['before_sha256'], repair['sha256']), 'Repair baseline drift'
        raw = Path(repair['path']).read_bytes()
        assert common.sha(raw) == repair['sha256']
        decoded = levels(raw)
        assert [common.sha(p.getchannel('A').tobytes()) for p in decoded] == current['alpha_sha256']
        target(member).write_bytes(raw)
        decoded[0].save(current['png'])
        textures[index] = dict(repair['record'], path=str(target(member)), png=current['png'])
        components[member.lower()] = textures[index]


def prepare():
    plans=common.load(ROOT/'Art/Plan.json');weapons=common.load(ROOT/'Art/Weapons.json')
    textures=[];models=[];overrides={};components={};bindings={}
    slot_order={1:0,3:1,5:2,20:2,9:3,10:4,6:5,7:6,8:7}
    for family in plans:
        name=family['name'];sheet=Image.open(ROOT/f'Art/Generated/{name}.png').convert('RGB')
        sheet=sheet.resize(Image.open(family['reference']).size,Image.Resampling.LANCZOS)
        tiles={t['key']:t for t in family['tiles']};stems={}
        for part in family['body']:
            key=(part['slot'],part['stem'])
            stems.setdefault(key,f'DPV_{family["index"]}_{len(stems):02d}')
            suffix=Path(part['member'].replace('\\','/')).stem[len(part['stem']):]
            member=part['member'].rsplit('\\',1)[0]+'\\'+stems[key]+suffix+'.blp'
            tile=tiles[part['member'].lower()]
            t=encode(sheet.crop(tile['rect']),part,member,512)
            textures.append(t);components[member.lower()]=t
        for item in family['items']:
            identity=902100+family['index']*8+slot_order[item['InventoryType']]
            overrides[str(identity)]={}
            for slot in range(8):
                old=item['display'][f'Texture[{slot}]']
                if old:overrides[str(identity)][f'Texture[{slot}]']=stems[(slot,old)]
        object_textures={}
        for obj in family['objects']:
            item=next(i for i in family['items'] if i['entry']==obj['item'])
            identity=902100+family['index']*8+slot_order[item['InventoryType']]
            original=obj['texture'];key=original['member'].lower()
            if key not in object_textures:
                member=f'Item\\ObjectComponents\\{obj["folder"]}\\DPV_{identity}.blp'
                t=encode(sheet.crop(tiles[key]['rect']),original,member,512)
                textures.append(t);object_textures[key]=t
            t=object_textures[key];side=obj['side']
            old_stem=Path(item['display'][f'ModelName[{side}]']).stem
            new_stem=f'dpv_{identity}_{side}'
            overrides[str(identity)].update({f'ModelName[{side}]':new_stem+'.mdx',
                                            f'ModelTexture[{side}]':Path(t['member'].replace('\\','/')).stem})
            for model in obj['models']:
                suffix=Path(model['member'].replace('\\','/')).stem[len(old_stem):]
                member=f'Item\\ObjectComponents\\{obj["folder"]}\\{new_stem}{suffix}.m2'
                bindings[member.lower()]=clone(model,member,t,original,models)
        assert all(not any('collections_' in i['display'][f'ModelName[{side}]'].lower() for side in range(2))
                   for i in family['items'])
        print('Packaged complete set',name,flush=True)
    sheet=Image.open(ROOT/'Art/Generated/Weapons.png').convert('RGB').resize((1024,768),Image.Resampling.LANCZOS)
    tiles={t['id']:t for t in weapons['tiles']}
    for item in weapons['items']:
        identity=item['id'];folder=item['folder'];member=f'Item\\ObjectComponents\\{folder}\\DPV_{identity}.blp'
        t=encode(sheet.crop(tiles[identity]['rect']),item['texture'],member,512 if folder=='Shield' else 1024)
        textures.append(t)
        new_stem=f'dpv_{identity}';member=f'Item\\ObjectComponents\\{folder}\\{new_stem}.m2'
        bindings[member.lower()]=clone(item['model'],member,t,item['texture'],models)
        overrides[str(identity)]={'ModelName[0]':new_stem+'.mdx','ModelTexture[0]':f'DPV_{identity}'}
        assert not item['display']['ModelName[1]'],item['id']
    sheet=Image.open(ROOT/'Art/Generated/Cloaks.png').convert('RGB').resize((512,256),Image.Resampling.LANCZOS)
    for item in common.load(ROOT/'Art/Cloaks.json'):
        identity=item['id'];member=f'Item\\ObjectComponents\\Cape\\DPV_{identity}.blp'
        textures.append(encode(sheet.crop(item['rect']),item,member,512))
        overrides[str(identity)]={'ModelTexture[0]':f'DPV_{identity}'}
    apply_component_repairs(textures, components)
    common.save(ROOT/'Art/Display_Overrides.json',overrides)
    common.save(ROOT/'Art/Components.json',components)
    common.save(ROOT/'Art/Bindings.json',bindings)
    common.save(ROOT/'Art/Proof.json',dict(textures=textures,models=models))
    print('Verified',len(textures),'native-alpha textures and',len(models),'native models')


if __name__=='__main__':prepare()
