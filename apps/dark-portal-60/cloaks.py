"""Private repaint inputs for the two visible accessory rewards."""
from pathlib import Path
from raid60 import common, ROOT
art=common.module('vanguard_cloak_art',Path(__file__).with_name('art.py'))


def prepare():
    rows=common.load(ROOT/'Owned_DBC_Rows.json')['ItemDisplayInfo'];plan=[]
    sheet=art.Image.new('RGBA',(512,256),(0,0,0,0))
    with common.Effective(common.CLIENTS['chromiecraft']) as reader:
        for i,identity in enumerate((902164,902165)):
            row=next(r for r in rows if r['ID']==identity)
            member='Item\\ObjectComponents\\Cape\\'+row['ModelTexture[0]']+'.blp'
            raw,archive=reader.read(member);assert raw is not None,member
            path=ROOT/'Art/Native'/member.replace('\\','/');common.publisher.install_bytes(path,raw)
            im=art.decode_blp(path)[0];png=ROOT/f'Art/DecodedNative/Cape_{identity}.png';im.save(png)
            ratio=min(256/im.width,256/im.height);w,h=round(im.width*ratio),round(im.height*ratio)
            sheet.paste(im.resize((w,h),art.Image.Resampling.NEAREST),(i*256,0))
            plan.append(dict(id=identity,member=member,path=str(path),archive=str(archive),
                sha256=common.sha(raw),png=str(png),size=list(im.size),rect=[i*256,0,i*256+w,h]))
    sheet.save(ROOT/'Art/References/Cloaks.png');common.save(ROOT/'Art/Cloaks.json',plan)
    print('Prepared two cloak textures')


if __name__=='__main__':prepare()
