"""Prepare a native mirror-image appearance preview for the requested Eredar quartermaster."""
from pathlib import Path
import hashlib
import json
import struct
import subprocess
import sys

from PIL import Image
from audit import ROOT, native, DBC, save
from build_art import native_mips

REGIONS = {"ArmUpper": (0,0,256,128), "ArmLower": (0,128,256,128), "Hand": (0,256,256,64),
    "TorsoUpper": (256,0,256,128), "TorsoLower": (256,128,256,64), "LegUpper": (256,192,256,128),
    "LegLower": (256,320,256,128), "Foot": (256,448,256,64)}
SLOT_REGIONS = {"legs": (5,6), "feet": (6,7), "chest": (0,1,3,4),
                "waist": (4,5), "wrists": (1,), "hands": (1,2)}


def main():
    native.HERE = ROOT / "NPC_Preview/Native_Audit"
    plan = json.loads((ROOT/"Database/Vendor_Plan.json").read_text())
    folder = ROOT/"NPC_Preview"
    folder.mkdir(exist_ok=True)
    sources = {}
    def fetch(member, optional=False):
        found, missing = native.resolve([member], optional=optional)
        sources.update(found)
        return found.get(member.replace("/","\\").lower())
    def table(name):
        record = fetch("DBFilesClient\\"+name+".dbc")
        return DBC(name, Path(record["path"]).read_bytes())
    def picture(member):
        record = fetch(member)
        path = folder/(record["sha256"]+".png")
        image = native_mips(record["path"])[0]
        image.save(path)
        return image, str(path)
    races, display, models, sections, gear = [table(n) for n in
        ("ChrRaces", "CreatureDisplayInfo", "CreatureModelData", "CharSections", "ItemDisplayInfo")]
    race, sex, skin = 26, 1, plan["outfit"]["skin"]
    rows = list(sections.rows.values())
    def section(base, color, variation):
        return next(r for r in rows if (r["RaceID"],r["SexID"],r["BaseSection"],r["ColorIndex"],r["VariationIndex"])
                    ==(race,sex,base,color,variation) and r["Flags"]&1)
    body = section(0,skin,0)
    face = section(1,skin,plan["outfit"]["face"])
    hair = section(3,plan["outfit"]["haircolor"],plan["outfit"]["hair"])
    model_row = models.rows[display.rows[races.rows[race]["FemaleDisplayId"]]["ModelID"]]
    member = model_row["ModelName"].replace(".mdx",".m2")
    model, modelskin = fetch(member), fetch(member[:-3]+"00.skin")
    atlas = picture(body["TextureName[0]"])[0].resize((512,512)).convert("RGBA")
    atlas.putalpha(255)
    for i, box in ((0,(0,384,256,128)), (1,(0,320,256,64))):
        image, _ = picture(face[f"TextureName[{i}]"])
        atlas.alpha_composite(image.resize(box[2:]), box[:2])
    for i, box in ((1,(0,384,256,128)), (2,(0,320,256,64))):
        if hair[f"TextureName[{i}]"]:
            image, _ = picture(hair[f"TextureName[{i}]"])
            atlas.alpha_composite(image.resize(box[2:]), box[:2])
    equipped = {slot: gear.rows[value] for slot,value in plan["outfit"].items()
                if slot in ("head","shoulders","body","chest","waist","legs","feet","wrists","hands","back","tabard") and value}
    layers=[]
    for slot in ("legs","feet","chest","waist","wrists","hands"):
        for i,(region,box) in enumerate(REGIONS.items()):
            # Legacy display rows contain placeholder textures for unrelated body regions.
            # A glove must not overwrite the chest, legs and boots with those placeholders.
            if i not in SLOT_REGIONS[slot]:
                continue
            stem=equipped[slot][f"Texture[{i}]"]
            if not stem:
                continue
            options=[f"Item\\TextureComponents\\{region}Texture\\{stem}_{s}.blp" for s in ("f","u")]
            chosen=next((name for name in options if fetch(name,True)),None)
            assert chosen,options
            image,_=picture(chosen)
            atlas.alpha_composite(image.resize(box[2:]),box[:2])
            layers.append(dict(slot=slot,member=chosen))
    atlas_path=folder/"Veyra_Body.png"
    atlas.save(atlas_path)
    raw=Path(model["path"]).read_bytes()
    tx={}
    n,o=struct.unpack_from("<II",raw,80)
    for i in range(n):
        kind,_,length,offset=struct.unpack_from("<4I",raw,o+i*16)
        if kind==1:
            tx[str(i)]=str(atlas_path)
        else:
            member=body["TextureName[1]"] if kind==8 else hair["TextureName[0]"] if kind==6 else (
                raw[offset:offset+length].split(b"\0")[0].decode() if kind==0 else None)
            if member:
                tx[str(i)]=picture(member)[1]
    s=Path(modelskin["path"]).read_bytes()
    ns,os=struct.unpack_from("<II",s,28)
    available={struct.unpack_from("<H",s,os+i*48)[0] for i in range(ns)}
    hair_geometry = next(r for r in table("CharHairGeosets").rows.values()
        if (r["RaceID"], r["SexID"], r["VariationID"]) == (race, sex, plan["outfit"]["hair"]))
    facial_data = Path(fetch("DBFilesClient\\CharacterFacialHairStyles.dbc")["path"]).read_bytes()
    count, fields, stride, _ = struct.unpack_from("<4I", facial_data, 4)
    assert fields == 8 and stride == 32
    facial_geometry = next(v for v in (struct.unpack_from("<8I", facial_data, 20+i*stride)
        for i in range(count)) if v[:3] == (race, sex, plan["outfit"]["facialhair"]))
    selected={0,hair_geometry["GeosetID"],702,801,901,1101,1301,1702,1801,
        401+equipped["hands"]["GeosetGroup[0]"],501+equipped["feet"]["GeosetGroup[0]"]}
    selected.update(100*(i+1)+value for i,value in enumerate(facial_geometry[3:6]))
    if hair_geometry["Showscalp"]:
        selected.add(1)
    job=dict(name="veyra_dawnforged",label="Veyra Dawnforged / Female Eredar / Warrior Tier 6 / No Helmet",
        model=model["path"],skin=modelskin["path"],textures=tx,visible_geosets=sorted(selected&available),
        pose_animation_id=0,pose_time_ms=0,preview_time_ms=0,attachments=[],
        notes="Actual Eredar skin 10 and native Onslaught item displays. Mirror-image outfit; client render pending.")
    for index,anchor in ((0,6),(1,5)):
        row=equipped["shoulders"]
        member="Item\\ObjectComponents\\Shoulder\\"+row[f"ModelName[{index}]"].replace(".mdx",".m2")
        m,sk=fetch(member),fetch(member[:-3]+"00.skin")
        raw=Path(m["path"]).read_bytes();n,o=struct.unpack_from("<II",raw,80);textures={}
        for i in range(n):
            kind,_,length,offset=struct.unpack_from("<4I",raw,o+i*16)
            name=raw[offset:offset+length].split(b"\0")[0].decode() if kind==0 else (
                "Item\\ObjectComponents\\Shoulder\\"+row[f"ModelTexture[{index}]"]+".blp")
            textures[str(i)]=picture(name)[1]
        skinraw=Path(sk["path"]).read_bytes();ns,os=struct.unpack_from("<II",skinraw,28)
        ids=sorted({struct.unpack_from("<H",skinraw,os+i*48)[0] for i in range(ns)})
        job["attachments"].append(dict(id=anchor,slot="Shoulders",label="Onslaught Pauldron",optional_equipment=True,
            job=dict(name="veyra_shoulder_"+str(index),model=m["path"],skin=sk["path"],textures=textures,
                     visible_geosets=ids,pose_animation_id=0,pose_time_ms=0,preview_time_ms=0)))
    save("NPC_Preview/Job.json",job)
    save("NPC_Preview/Provenance.json",dict(sources=sources,outfit=plan["outfit"],layers=layers,
        character_model=model,skin=body,face=face,hair=hair,selected_geosets=job["visible_geosets"]))
    subprocess.run([sys.executable,str(Path(__file__).with_name("render_vendor.py"))],check=True)


if __name__=="__main__":
    main()
