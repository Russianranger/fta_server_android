"""Offline comparison of real render artifacts and traceable placement proposals."""

import html
import json
from pathlib import Path

from .library import atomic_json, local_root


def _load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def build_gallery(manifest, destination):
    destination = Path(destination).resolve()
    root = local_root(destination.parent)

    def picture(path):
        path = Path(path).resolve()
        if root != path and root not in path.parents:
            raise ValueError('gallery captures must remain beneath its isolated lab directory')
        return path.relative_to(root).as_posix()

    def saved(path):
        picture(path)
        return _load(path)

    data = dict(manifest)
    data['treatments'] = []
    for treatment in manifest.get('treatments', []):
        item = {key: value for key, value in treatment.items() if key != 'revisions'}
        item['revisions'] = []
        for revision in treatment['revisions']:
            result = saved(revision['render_result'])
            design = saved(revision['design_path'])
            critique = saved(revision['critique_path']) if revision.get('critique_path') else {}
            review = revision.get('visual_review', {})
            if isinstance(review, str):
                review = saved(review) if Path(review).is_file() else {'status': review}
            item['revisions'].append({**revision, 'design': design, 'critique': critique,
                'visual_review': review,
                'captures': [{**capture, 'url': picture(capture['path'])} for capture in result['captures']],
                'warnings': result.get('warnings', []), 'missing': result.get('missing', []),
                'runtime_validated': False})
        data['treatments'].append(item)
    data['references'] = []
    for reference in manifest.get('references', []):
        row = dict(reference)
        if reference.get('render_result'):
            result = saved(reference['render_result'])
            row['captures'] = [{**capture, 'url': picture(capture['path'])} for capture in result['captures']]
        data['references'].append(row)
    base = saved(manifest['base_render_result'])
    data['base_captures'] = [{**capture, 'url': picture(capture['path'])} for capture in base['captures']]
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False).replace('<', '\\u003c')
    title = html.escape(manifest.get('title', 'One cave, three treatments'))
    document = '''<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__</title>
<style>
:root{color-scheme:dark;font-family:system-ui,sans-serif;background:#141715;color:#e8e5dc}
body{margin:0;padding:32px;max-width:1800px;margin:auto}h1{font:500 38px Georgia,serif;margin:0 0 10px}
h2{font-size:20px;font-weight:500}p{line-height:1.6;color:#bcbfb4}.eyebrow{color:#bea773;letter-spacing:.14em;
font-size:12px;text-transform:uppercase}button,select{background:#272d28;border:1px solid #535c4e;color:#eee;
padding:9px 13px;border-radius:6px}button{cursor:pointer}.controls{display:flex;gap:12px;align-items:center;
flex-wrap:wrap;padding:18px 0}.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px}
.card{border:1px solid #394237;border-radius:10px;overflow:hidden;background:#1c211d;padding:16px}
img{width:100%;display:block;border-radius:7px;cursor:zoom-in;background:#111}pre{white-space:pre-wrap;
overflow-wrap:anywhere;font:12px/1.5 Consolas,monospace;color:#b9c7b1;max-height:360px;overflow:auto}
.pill{font-size:12px;color:#b8c7a9}.muted{color:#919d8a;font-size:13px}.refs{display:grid;
grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px}.details{margin-top:14px}
dialog{max-width:94vw;max-height:94vh;border:1px solid #777;background:#111;padding:12px}
dialog img{width:auto;max-width:88vw;max-height:80vh;cursor:auto}table{width:100%;border-collapse:collapse;
font-size:12px}td,th{text-align:left;padding:7px;border-bottom:1px solid #343d33}summary{cursor:pointer}
@media(max-width:1000px){.grid{grid-template-columns:1fr}body{padding:20px}}
</style>
<div class="eyebrow">Isolated WotLK cave study · editable proposals</div><h1>__TITLE__</h1>
<p id="intro"></p><div class="controls"><label>Fixed view <select id="camera"></select></label>
<label>Saved version <select id="revision"></select></label><button id="base">Inspect unchanged cave</button></div>
<div class="grid" id="comparisons"></div>
<h2>Measured cave and protected space</h2><p id="analysis"></p>
<details><summary>Analysis evidence and coordinate contract</summary><pre id="contract"></pre></details>
<h2>Blizzard reference caves</h2><p>These views use source decorations and synthetic inspection lighting.
Source counts, visual interpretation and native navigation have separate confidence.</p>
<div class="refs" id="refs"></div>
<p class="muted">Rendered appearance and top-down diagnostics are not authoritative collision geometry.
No map, client archive, world database or server deployment was changed by these scene proposals.</p>
<dialog id="lightbox"><button onclick="this.parentElement.close()">Close</button>
<img id="large"><p id="caption"></p></dialog>
<script>
const D=__DATA__, $=id=>document.getElementById(id);
function el(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;
if(cls)n.className=cls;return n}
function photo(c){const i=el('img');i.src=c.url;i.alt=c.name;i.onclick=()=>{$('large').src=c.url;
$('caption').textContent=c.name+' · capture '+(c.sha256||'')+' · fixed camera '+(c.camera_id||'');
$('lightbox').showModal()};return i}
function download(value,name){const a=el('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)],
{type:'application/json'}));a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)}
$('intro').textContent=D.description||'One unchanged cave, three deliberately placed decorative treatments.';
$('analysis').textContent=D.analysis_description||'';
$('contract').textContent=JSON.stringify({geometry_id:D.geometry_id,geometry_summary:D.geometry_summary,
coordinate_contract:D.coordinate_contract,limits:D.limits,evidence:D.analysis_evidence},null,2);
const views=new Set(D.base_captures.map(c=>c.name));
for(const t of D.treatments)for(const r of t.revisions)for(const c of r.captures)views.add(c.name);
for(const name of views){const o=el('option',name);o.value=name;$('camera').append(o)}
$('camera').value=[...views].find(n=>n.includes('focal'))||'chamber_entry';
const count=Math.max(1,...D.treatments.map(t=>t.revisions.length));for(let i=1;i<=count;i++){
const o=el('option','Saved version '+i);o.value=i;$('revision').append(o)}
const latest=el('option','Latest inspected');latest.value='latest';$('revision').append(latest);
$('revision').value='latest';
function draw(){const root=$('comparisons');root.replaceChildren();for(const t of D.treatments){
const index=$('revision').value==='latest'?t.revisions.length-1:
Math.min(Number($('revision').value)-1,t.revisions.length-1);
const rev=t.revisions[index],card=el('section',undefined,'card');
const intent=rev.design.design_intent, description=typeof intent==='string'?intent:
(typeof t.description==='string'&&t.description?t.description:
rev.design.story||intent?.approach||'Purposeful clusters around protected movement space.');
const version=rev.capture_version?' · '+rev.capture_version:'';
card.append(el('h2',t.name),el('p','Design revision '+rev.revision+version+' · '+rev.revision_id,'muted'),
el('p',description));
const c=rev.captures.find(c=>c.name===$('camera').value);
if(c)card.append(photo(c));else card.append(el('p','This fixed view was not captured in this revision.','muted'));
const objects=rev.design.placements||rev.design.objects||[];
card.append(el('p',objects.length+' purpose-linked placements · '+rev.warnings.length+' render warnings','pill'));
const downloadButton=el('button','Download editable scene JSON');downloadButton.onclick=()=>download(rev.design,
(rev.design.id||t.id)+'-revision-'+rev.revision+'.json');card.append(downloadButton);
const details=el('details',undefined,'details');details.append(el('summary','Placement purposes and critique'));
const table=el('table');for(const p of objects){const row=el('tr');row.append(el('td',p.id),el('td',p.purpose||
p.story_purpose||'See placement evidence'),el('td',p.asset_path||p.asset_id||''));table.append(row)}
const evidence=el('details');evidence.append(el('summary','Placement evidence IDs and physical checks'),
el('pre',JSON.stringify(objects.map(p=>({id:p.id,evidence_ids:p.evidence_ids,validation:p.validation})),null,2)));
details.append(table,evidence,el('h3','Measured clearance critique'),el('pre',JSON.stringify(rev.critique,null,2)),
el('h3','Actual capture review'),el('pre',JSON.stringify(rev.visual_review||{},null,2)));
card.append(details);root.append(card)}}
$('camera').onchange=draw;$('revision').onchange=draw;$('base').onclick=()=>{
const c=D.base_captures.find(c=>c.name===$('camera').value);
if(c)photo(c).click();else alert('This view is not available in the baseline capture.');};draw();
for(const r of D.references){const card=el('section',undefined,'card');card.append(el('h2',r.name||r.asset_path));
if(r.captures?.length){const selector=el('select'),frame=el('div');for(const c of r.captures){
const o=el('option',c.name);o.value=c.name;selector.append(o)}selector.onchange=()=>frame.replaceChildren(
photo(r.captures.find(c=>c.name===selector.value)));selector.onchange();card.append(selector,frame)}
card.append(el('p',r.description||'Measured source reference; see evidence for decorations and dimensions.'));
const details=el('details');details.append(el('summary','Reference evidence'),
el('pre',JSON.stringify(r.summary||r,null,2)));
card.append(details);$('refs').append(card)}
</script></html>'''
    destination.write_text(document.replace('__TITLE__', title).replace('__DATA__', payload),
                           encoding='utf-8', newline='\n')
    return {'path': str(destination), 'treatments': len(data['treatments']),
            'references': len(data['references']), 'authoritative_geometry': False}
