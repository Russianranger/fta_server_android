"""Create a self-contained loot review from the generated item rows and decoded mesh previews."""
import base64
import html
import json
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
design = json.loads(Path(__file__).with_name("loot_design.json").read_text())
items = {int(r["entry"]): r for r in json.loads((ROOT / "loot-items.json").read_text())}
refs = {int(r["entry"]): r for r in json.loads((ROOT / "loot-references.json").read_text())}
stats = {3: "Agility", 4: "Strength", 5: "Intellect", 6: "Spirit", 7: "Stamina", 12: "Defense rating",
         13: "Dodge rating", 14: "Parry rating", 15: "Block rating", 31: "Hit rating", 32: "Crit rating",
         35: "Resilience", 36: "Haste rating", 37: "Expertise rating", 38: "Attack power",
         39: "Ranged attack power", 43: "Mana per 5 sec", 44: "Armor penetration", 45: "Spell power"}
stats[48] = "Block value"
bosses = {68001: "Wrath-Lord Drazkul", 68002: "Infernus the Siege Breaker", 68003: "Pit Commander Vorath"}
procs = {
    901102: "Equip: Reduces magic damage taken by 23 (same equip effect as the reference shoulders).",
    901115: "Chance on hit: Steals 285–315 life from the target (the original Glaive of the Pit effect).",
    901116: "Equip: Your melee and ranged attacks have a chance to grant 192 attack power and "
            "48 melee and ranged haste rating for 10 sec.",
    901117: "Equip: Your damaging spell critical strikes gather Breach Charges. At 3 charges, release "
            "550 Shadow damage into your target. Charges last 20 sec.",
    901118: "Equip: Your direct heals shield an ally who remains below 50% health, "
            "absorbing 900 damage for 15 sec.",
    901119: "Use: Absorbs 1,800 damage and increases armor by 1,100 for 10 sec."
}


images = []
image_indices = {}


def image(path):
    key = str(path)
    if key not in image_indices:
        image_indices[key] = len(images)
        images.append("data:image/png;base64," + base64.b64encode(path.read_bytes()).decode())
    return image_indices[key]


catalog = []
for d in design:
    row = items[d["id"]]
    values = [f"+{row['stat_value' + str(i)]} {stats.get(int(row['stat_type' + str(i)]), 'Stat ' + row['stat_type' + str(i)])}"
              for i in range(1, 11) if int(row["stat_value" + str(i)])]
    if int(row["armor"]):
        values.insert(0, row["armor"] + " Armor")
    if int(row["block"]):
        values.append(row["block"] + " Block")
    if float(row["dmg_max1"]):
        low, high, speed = float(row["dmg_min1"]), float(row["dmg_max1"]), int(row["delay"]) / 1000
        values.insert(0, f"{low:g}–{high:g} damage · {speed:.2f} speed · {(low + high) / 2 / speed:.1f} DPS")
    colors = {1: "Meta", 2: "Red", 4: "Yellow", 8: "Blue"}
    sockets = [colors.get(int(row["socketColor_" + str(i)]), "Prismatic") for i in range(1, 4)
               if int(row["socketColor_" + str(i)])]
    faces = []
    set_preview = bool(d.get("armor_set")) and d["id"] >= 901120 and d.get("slot") not in ("Head", "Waist")
    if set_preview:
        index = (d["id"] - 901120) // 7
        faces = [image(ROOT / f"Art/SetReview/set_{index}_male_{angle}.png") for angle in ("Front", "Back")]
    elif d["appearance"]:
        angles = ["back", "front"] if d["id"] in (901102, 901104, 901114, 901148) else ["front", "back"]
        faces = [image(ROOT / f"Art/ModelReview/{d['id']}_0_new_{angle}.png") for angle in angles]
    elif 901116 <= d["id"] <= 901119:
        faces = [image(ROOT / f"Art/Decoded/{d['id']}.png")]
    catalog.append(dict(d, boss_name=bosses[d["boss"]], ilvl=int(row["ItemLevel"]), stats=values,
                        durability=int(row["MaxDurability"]), sockets=sockets, socket_bonus=int(row["socketBonus"]),
                        effect=procs.get(d["id"], ""), images=faces, reference_name=refs[d["reference"]]["name"],
                        set_preview=set_preview, trinket=901116 <= d["id"] <= 901119,
                        chance=f"{100 / sum(x['boss'] == d['boss'] and x['loot_group'] == d['loot_group'] for x in design):g}%"))

document = r'''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Dark Portal · Loot Armory</title>
<style>
:root{color-scheme:dark;--bg:#0b1114;--panel:#111d21;--line:#294039;--green:#b1f471;--muted:#acc0b9}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:#eef5ee;font:16px/1.55 Segoe UI,Arial,sans-serif}
header{padding:60px max(5vw,24px) 35px;background:radial-gradient(ellipse at 85% 0,#294327,transparent 65%),#111b1c}
.kicker{letter-spacing:.2em;color:var(--green);font-size:12px;font-weight:700}h1{font-size:clamp(32px,4vw,60px);margin:8px 0}
header p{max-width:850px;color:var(--muted);margin:10px 0}.numbers{display:flex;gap:36px;margin:26px 0 4px}
.numbers strong{display:block;color:var(--green);font-size:25px}.numbers span{color:var(--muted);font-size:13px}
main{padding:24px max(5vw,24px) 55px}.controls{display:flex;gap:12px;flex-wrap:wrap;position:sticky;top:0;
background:#0b1114f5;padding:15px 0;z-index:2}input,select,button{font:inherit;border:1px solid var(--line);
background:#16252a;color:#f3f6ef;border-radius:8px;padding:10px 13px}input{flex:1;min-width:220px}
button{cursor:pointer}button:hover{border-color:var(--green)}#count{color:var(--muted);font-size:13px;margin:5px 0 20px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(290px,1fr));gap:20px}
article{border:1px solid var(--line);border-radius:13px;overflow:hidden;background:var(--panel);display:flex;flex-direction:column}
.art{height:270px;background:radial-gradient(ellipse at center,#263b35,#101a1f 75%);display:flex;
align-items:center;justify-content:center;position:relative}.art img{height:250px;max-width:94%;object-fit:contain}
.art img.icon{width:112px;height:112px;image-rendering:auto;border-radius:14px;box-shadow:0 0 45px #4b724840}
.art .empty{font-size:70px;color:#6e9780}.rotate{position:absolute;right:10px;bottom:10px;font-size:12px;padding:5px 10px}
.body{padding:20px;flex:1}.tag{font-size:11px;letter-spacing:.05em;color:var(--green);text-transform:uppercase}
h2{font-size:20px;color:#dba0ff;line-height:1.25;margin:9px 0}ul{list-style:none;padding:0;margin:15px 0;color:#eef4f0}
.effect{font-size:14px;padding:13px;border-left:2px solid var(--green);background:#192c25;color:#c8efb2}
.flavor{color:#d7bb83;font:italic 14px/1.5 Georgia,serif}.meta{font-size:12px;color:var(--muted)}
details{border-top:1px solid var(--line);margin-top:17px;padding-top:12px;font-size:12px;color:var(--muted)}
summary{cursor:pointer}.id{font-family:Consolas,monospace;color:#d2e5da}.note{margin-top:32px;border-top:1px solid var(--line);
padding-top:24px;max-width:950px;color:var(--muted);font-size:14px}a{color:var(--green)}
@media print{.controls,.rotate{display:none}body{background:white;color:black}.grid{grid-template-columns:repeat(2,1fr)}
article{break-inside:avoid}.art{height:160px}.art img{height:150px}}
</style>
<header><div class="kicker">FROM THE ASHES · LEVEL 70 RAID</div><h1>Spoils of the Dark Portal</h1>
<p>Weapons forged beyond the gate. Armor taken from the Legion's broken command. Four relics that remember
the expedition's last stand.</p><div class="numbers"><div><strong>__ITEM_COUNT__</strong><span>Custom epic rewards</span></div>
<div><strong>115–125</strong><span>Item level</span></div><div><strong>4</strong><span>Vorath trinkets</span></div></div>
<p>Four matching eight-piece armor sets. Three equipment drops per boss. Vorath guarantees one weapon/shield,
one armor piece and one trinket. Existing badges remain.</p></header>
<main><div class="controls"><input id="search" aria-label="Search loot" placeholder="Search name, role, stat or item ID…">
<select id="boss" aria-label="Boss"><option value="">All bosses</option><option value="68001">Drazkul</option>
<option value="68002">Infernus</option><option value="68003">Vorath</option></select>
<select id="type" aria-label="Loot category"><option value="">All rewards</option><option value="trinket">Trinkets</option>
<option value="appearance">Weapons and armor</option><option value="jewelry">Other jewelry</option></select></div>
<div id="count"></div><div class="grid" id="grid"></div>
<div class="note"><strong>Item rules.</strong> All rewards require level 70, are epic and bind on pickup.
All disenchant through TBC table 67 with Enchanting 300. Weapons and armor retain their reference durability;
jewelry and trinkets have no repair durability. Trinkets are unique-equipped. Socket colors and bonuses are
preserved from the listed reference items. Demonline boots trade 18 hit for 18 crit at the same budget.
Emberwatch Spellward trades 9 mana per 5 seconds for 22 crit rating within its Karazhan stat budget.
<br><br><strong>Appearance review.</strong> Matching Hellfire Citadel armor families use newly painted object
atlases and complete body components, original UV coordinates, and exact native alpha at every mip. Helmets,
paired shoulders and 3D buckles retain their full native display bindings. Mercy of the Emberwatch and
Vorath's Final Judgement have their hanging hilt ornaments removed. Donor appearances are preserved.
Body-item cards show the complete matching set on a native Blood Elf model. These previews render base surfaces;
they omit runtime particle simulation and animation. Full sets use native character attachments.
A fresh client session is required to check
equipped appearances and tooltips in game.<br><br><strong>Drop chances.</strong> Percentages are per boss kill
within separate equal-chance loot groups. Existing saved raid loot restrictions still apply.</div></main>
<script>const data=__DATA__,images=__IMAGES__;data.forEach(x=>x.images=x.images.map(i=>images[i]));
const escape=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function render(){let q=search.value.toLowerCase(),b=boss.value,t=type.value;let chosen=data.filter(x=>
(!b||x.boss==b)&&(!t||(t==='trinket'?x.trinket:t==='appearance'?x.appearance:!x.appearance&&!x.trinket))&&
([x.name,x.role,x.id,x.armor_set||'',x.slot||'',...x.stats,x.effect].join(' ').toLowerCase().includes(q)));
count.textContent=chosen.length+' rewards · every item is level 70 and bind on pickup';
grid.innerHTML=chosen.map(x=>`<article><div class="art">${x.images.length?`<img class="${x.trinket?'icon':''}"
src="${x.images[0]}" alt="${escape(x.name)}">`:'<span class="empty">◇</span>'}
${x.images.length>1?`<button class="rotate" data-id="${x.id}">Other side</button>`:''}</div>
<div class="body"><div class="tag">${escape(x.boss_name)} · ${x.chance}</div><h2>${escape(x.name)}</h2>
<div class="meta">${escape(x.role)} · Item level ${x.ilvl} · <span class="id">${x.id}</span></div>
${x.armor_set?`<p class="meta">${escape(x.armor_set)} · ${escape(x.slot)}${x.set_preview?' · Full set preview':''}</p>`:''}
<ul>${x.stats.map(s=>`<li>${escape(s)}</li>`).join('')}</ul>
${x.sockets.length?`<p class="meta">Sockets: ${x.sockets.join(' / ')}</p>`:''}
${x.effect?`<p class="effect">${escape(x.effect)}</p>`:''}<p class="flavor">“${escape(x.flavor)}”</p>
<details><summary>Budget and item rules</summary><p>Reference: ${escape(x.reference_name)} (${x.reference}).<br>
${x.appearance?'Appearance donor: retail ID '+x.appearance+'.<br>':''}Durability: ${x.durability||'Not used by this slot'}.<br>
BoP · Epic · Level 70 · Enchanting 300 · Disenchant table 67${x.trinket?' · Unique-equipped':''}.</p></details></div></article>`).join('');
grid.querySelectorAll('.rotate').forEach(btn=>btn.onclick=()=>{let x=data.find(d=>d.id==btn.dataset.id),im=btn.parentNode.querySelector('img');
im.src=im.src===x.images[0]?x.images[1]:x.images[0]});}
const search=document.getElementById('search'),boss=document.getElementById('boss'),type=document.getElementById('type'),
grid=document.getElementById('grid'),count=document.getElementById('count');
[search,boss,type].forEach(e=>e.addEventListener('input',render));render();</script></html>'''
(ROOT / "Dark_Portal_Loot_Armory.html").write_text(
    document.replace("__ITEM_COUNT__", str(len(catalog)))
    .replace("__DATA__", json.dumps(catalog).replace("</", "<\\/"))
    .replace("__IMAGES__", json.dumps(images)), encoding="utf-8")
lines = ["# Dark Portal loot", "", "All items: epic, level 70, BoP, Enchanting 300 / TBC disenchant table 67.",
         "Three equipment drops per boss; existing badges retained. Vorath guarantees weapon/shield, armor and trinket.",
         "Four complete eight-piece armor families: Broken Command, Felstalker, Demonline and Unbroken Stair.", "",
         "| ID | Item | Boss | Role | ilvl | Stats |", "| --- | --- | --- | --- | --- | --- |"]
for item in catalog:
    lines.append(f"| {item['id']} | {item['name']} | {item['boss_name']} | {item['role']} | "
                 f"{item['ilvl']} | {'; '.join(item['stats'])} |")
lines += ["", "## Equip and use effects", ""]
lines += [f"- **{items[i]['name']}**: {effect}" for i, effect in procs.items()]
(ROOT / "Dark_Portal_Loot_List.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("Created self-contained armory and complete loot list.")
