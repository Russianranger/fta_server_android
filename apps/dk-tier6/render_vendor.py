"""Separate interpreter keeps the DBC and mesh native_io helpers isolated."""
from pathlib import Path
import json
import sys
from PIL import Image, ImageDraw, ImageFont

ROOT=Path(r"G:\WoW Stuff\Tools-master\DK_Tier6_Gravebound_20261009")
sys.path.insert(0,str(ROOT.parent/"DK_Tier5_Necrotic_Boneplate_20261007/PreviewTools"))
from build_preview import cached_scene, export_scenes
from render_review import render, BG

job=json.loads((ROOT/"NPC_Preview/Job.json").read_text())
cache={}
scene=cached_scene(job,cache)
sheet=Image.new("RGB",(1440,810),BG)
draw=ImageDraw.Draw(sheet)
draw.text((15,10),job["label"],font=ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf",17),fill="#edc087")
for i,angle in enumerate((0,45,90,180)):
    sheet.paste(render(job,scene,angle,360,755),(i*360,40))
sheet.save(ROOT/"NPC_Preview/Veyra_Review.png")
export_scenes([scene],cache,ROOT/"NPC_Preview/Viewer")
print("Rendered Veyra Dawnforged",flush=True)
