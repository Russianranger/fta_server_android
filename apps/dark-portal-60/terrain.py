"""Clone the installed battlefield into an independent map without changing its geometry."""
import struct
from raid60 import common, ROOT

OLD='FtaDarkPortalSiege'
NEW='FtaDarkPortalVanguard'


def area(value):
    assert value==0 or 5100<=value<=5119,('Unexpected source area',value)
    return value+46800 if value else 0


def client_adt(raw):
    data=bytearray(raw);offset=0;count=0;allowed=set()
    while offset<len(data):
        tag,size=struct.unpack_from('<4sI',data,offset)
        assert offset+8+size<=len(data)
        if tag==b'KNCM':
            at=offset+8+52
            value=struct.unpack_from('<I',data,at)[0]
            struct.pack_into('<I',data,at,area(value));allowed.update(range(at,at+4));count+=1
        offset+=8+size
    assert offset==len(data) and count==256
    assert all(a==b or i in allowed for i,(a,b) in enumerate(zip(raw,data)))
    return bytes(data),count


def server_map(raw):
    data=bytearray(raw);h=struct.unpack_from('<11I',data)
    offset,size=h[3:5];magic,flags,grid=struct.unpack_from('<IHH',data,offset)
    assert magic==0x41455241 and size in (8,520)
    struct.pack_into('<H',data,offset+6,area(grid))
    if not flags&1:
        assert size==520
        for at in range(offset+8,offset+size,2):
            value=struct.unpack_from('<H',data,at)[0]
            struct.pack_into('<H',data,at,area(value))
    assert data[:offset]==raw[:offset] and data[offset+size:]==raw[offset+size:]
    return bytes(data)


def prepare():
    inventory=common.load(ROOT/'Audit/Asset_Inventory.json');proof=[]
    with common.Effective(common.CLIENTS['chromiecraft']) as reader:
        for key,value in inventory.items():
            if not key.startswith('world\\maps\\ftadarkportalsiege\\'):continue
            member=value['member'];raw,archive=reader.read(member)
            output,chunks=client_adt(raw) if key.endswith('.adt') else (raw,0)
            new=member.replace(OLD,NEW)
            assert new!=member
            path=ROOT/'Payload/assets'/new.replace('\\','/')
            common.publisher.install_bytes(path,output)
            proof.append(dict(kind='client',source=member,member=new,source_archive=str(archive),
                source_sha256=common.sha(raw),sha256=common.sha(output),area_chunks=chunks,path=str(path)))
        # The existing battlefield has no unique world-map artwork; its WorldMapArea reuses Hellfire.
        member=r'Textures\Minimap\md5translate.trs'
        try:raw,archive=reader.read(member)
        except (FileNotFoundError,KeyError):raw=b''
        if raw:
            text=raw.decode('utf-8-sig');lines=[l for l in text.splitlines() if OLD.lower() in l.lower()]
            common.save(ROOT/'Audit/Minimap_Source.json',dict(member=member,source=str(archive),lines=lines))
    for folder in ('maps','vmaps','mmaps'):
        base=common.SERVERS['dinklepack']/'Data'/folder
        for source in sorted(base.glob('901*')):
            if not source.is_file():continue
            raw=source.read_bytes();output=server_map(raw) if folder=='maps' else raw
            relative='Data/'+folder+'/902'+source.name[3:]
            path=ROOT/'Payload/server'/relative
            common.publisher.install_bytes(path,output)
            proof.append(dict(kind='server',source=str(source),relative=relative,path=str(path),
                source_sha256=common.sha(raw),sha256=common.sha(output),geometry_bytes_preserved=True))
    assert sum(p.get('area_chunks',0) for p in proof)==15*256
    assert sum(p.get('relative','').startswith('Data/maps/') for p in proof)==15
    common.save(ROOT/'Terrain_Manifest.json',proof)
    print('Prepared',len(proof),'terrain/collision/navigation files; all geometry unchanged.')


if __name__=='__main__':prepare()
