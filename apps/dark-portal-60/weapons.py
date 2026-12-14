"""Extract the complete native model/skin/texture closure for the eleven weapon rewards."""
from pathlib import Path
import struct
from raid60 import common, ROOT
WEAPONS=common.module('raid60_author',Path(__file__).with_name('author.py')).WEAPONS
art=common.module('raid60_art',Path(__file__).with_name('art.py'))
decode_blp,Image=art.decode_blp,art.Image


def prepare():
    inventory=common.load(ROOT/'Audit/Asset_Inventory.json')
    database=common.load(ROOT/'Audit/Database.json')
    donors={r['entry']:r for r in database['cata_blues']}
    plan=[];tiles=[]
    with common.Effective(common.CLIENTS['chromiecraft']) as effective:
        dbc=common.DBC('ItemDisplayInfo',effective.read(r'DBFilesClient\ItemDisplayInfo.dbc')[0])

        def extract(member):
            raw,archive=effective.read(member)
            path=ROOT/'Art/Native'/member.replace('\\','/')
            common.publisher.install_bytes(path,raw)
            result=dict(member=member,path=str(path),sha256=common.sha(raw),archive=str(archive))
            if member.lower().endswith('.blp'):
                im=decode_blp(path)[0]
                png=ROOT/'Art/DecodedNative'/Path(member.replace('\\','/')).with_suffix('.png')
                png.parent.mkdir(parents=True,exist_ok=True);im.save(png)
                result.update(png=str(png),size=list(im.size),alpha_sha256=common.sha(im.getchannel('A').tobytes()))
            return result

        for i,(donor,reference,name,role) in enumerate(WEAPONS):
            d=dbc.rows[donors[donor]['displayid']]
            folder='Shield' if donors[donor]['subclass']==6 and donors[donor]['class']==4 else 'Weapon'
            stem=Path(d['ModelName[0]']).stem
            member='Item\\ObjectComponents\\'+folder+'\\'+stem+'.m2'
            assert member.lower() in inventory,member
            m=extract(member);raw=Path(m['path']).read_bytes()
            inner=raw[8:8+struct.unpack_from('<I',raw,4)[0]] if raw[:4]==b'MD21' else raw
            assert inner[:4]==b'MD20'
            m['skins']=[extract(member[:-3]+f'{v:02d}.skin') for v in range(struct.unpack_from('<I',inner,68)[0])]
            n,o=struct.unpack_from('<II',inner,80);m['textures']=[]
            for j in range(n):
                kind,flags,length,start=struct.unpack_from('<4I',inner,o+j*16)
                path=inner[start:start+length].rstrip(b'\0').decode() if length else ''
                m['textures'].append(dict(type=kind,flags=flags,path=path,dependency=extract(path) if path else None))
            texture=extract('Item\\ObjectComponents\\'+folder+'\\'+d['ModelTexture[0]']+'.blp')
            plan.append(dict(id=902140+i,donor=donor,name=name,role=role,folder=folder,display=d,model=m,texture=texture))
            tiles.append(dict(texture,key=texture['member'].lower(),id=902140+i))
    sheet=Image.new('RGBA',(1024,768),(0,0,0,0))
    for i,tile in enumerate(tiles):
        im=Image.open(tile['png']).convert('RGBA');ratio=min(256/im.width,256/im.height)
        w,h=round(im.width*ratio),round(im.height*ratio);x,y=(i%4)*256,(i//4)*256
        tile['rect']=[x,y,x+w,y+h];sheet.paste(im.resize((w,h),Image.Resampling.NEAREST),(x,y))
    path=ROOT/'Art/References/Weapons.png';sheet.save(path)
    common.save(ROOT/'Art/Weapons.json',dict(items=plan,tiles=tiles,reference=str(path)))
    print('Extracted',len(plan),'complete weapons:',path)


if __name__=='__main__':prepare()
