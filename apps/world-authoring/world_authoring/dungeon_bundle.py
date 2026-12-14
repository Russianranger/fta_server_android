"""Persist generated dungeon evidence and a bounded offline review gallery."""

import hashlib
from html import escape
import json
from pathlib import Path
from urllib.parse import quote
import zipfile

from .cave_store import CaveStore, canonical
from .dungeon_package import isolated_path
from .library import atomic_json, stable_id

INDEX_VERSION = 2


def _inside(root, path):
    target = Path(path).resolve()
    if root not in target.parents or not target.is_file():
        raise ValueError("dungeon package input must be an existing file beneath its lab")
    return target


def _url(root, path):
    return quote(_inside(root, path).relative_to(root).as_posix(), safe="/")


def _records(value):
    found = {}

    def put(record, path):
        identifier = record["id"]
        scope = tuple(part for part in path if isinstance(part, str))
        rows = found.setdefault(identifier, [])
        for previous, previous_path, previous_scope in rows:
            if canonical(previous) == canonical(record):
                return
            if previous_scope == scope:
                raise ValueError("one artifact contains conflicting definitions of evidence ID " + identifier)
        rows.append((record, path, scope))

    def visit(item, path=()):
        if isinstance(item, dict):
            identifier = item.get("id") or item.get("evidence_id")
            if isinstance(identifier, str) and identifier:
                put(dict(item, id=identifier), path)
            for field in ("id_evidence", "evidence_id"):
                alias = item.get(field)
                if isinstance(alias, str) and alias and alias != identifier:
                    put({"id": alias, "kind": "evidence_alias", "source_record_id": identifier,
                         "source_field": field, "record": item}, path + (field,))
            if "triangle_evidence_ids" in item:
                triangles, identifiers = item["triangles"], item["triangle_evidence_ids"]
                if len(triangles) != len(identifiers):
                    raise ValueError("authored triangle IDs do not match the measured faces")
                for index, (face, face_id) in enumerate(zip(triangles, identifiers)):
                    put({"id": face_id, "kind": "authored_triangle", "group_id": item["id"],
                         "surface_role": item["surface_role"], "vertex_indices": face,
                         "vertices_server": [item["vertices_server"][vertex] for vertex in face],
                         "uvs_blender": [item["uvs_blender"][vertex] for vertex in face],
                         "normals_server": [item["normals_server"][vertex] for vertex in face],
                         "material_id": item["triangle_material_ids"][index],
                         "basis": "exact authored mesh triangle; native face lineage is separately indexed"},
                        path + ("triangles", index))
            for key, child in item.items():
                visit(child, path + (key,))
        elif isinstance(item, list):
            for index, child in enumerate(item):
                visit(child, path + (index,))

    visit(value)
    records = []
    for identifier, rows in found.items():
        if len(rows) == 1:
            records.append(rows[0][0])
        else:
            records.append({"id": identifier, "kind": "contextual_evidence",
                            "basis": "same source ID appears in separate named contexts; all records retained",
                            "occurrences": [{"json_path": list(path), "record": record}
                                            for record, path, scope in rows]})
    return records


def _gallery(root, overview, captures):
    frames = []
    for capture in captures:
        path = _inside(root, capture["path"])
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if capture.get("sha256") != digest:
            raise ValueError("rendered dungeon frame checksum changed")
        frames.append({"name": capture["name"], "url": _url(root, path), "sha256": digest,
                       "camera": capture.get("camera"), "evidence_ids": capture.get("evidence_ids", [])})
    data = json.dumps({"overview": overview, "frames": frames}, ensure_ascii=False, allow_nan=False)
    data = data.replace("<", "\\u003c")
    title = escape(overview.get("name", "Generated dungeon"))
    body = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__ — dungeon prototype</title>
<style>
:root{color-scheme:dark;font:16px system-ui;background:#101318;color:#e4ded4}
*{box-sizing:border-box}body{margin:0}main{max-width:1320px;margin:auto;padding:28px}
header{border-bottom:1px solid #4a3527;margin-bottom:22px;padding-bottom:18px}
h1{font-size:clamp(26px,4vw,42px);margin:0 0 10px;color:#f3c27d}p{line-height:1.55;max-width:950px}
.muted{color:#b4b5bb}.panel{background:#181d25;border:1px solid #333b47;border-radius:8px;padding:18px}
.toolbar{display:flex;flex-wrap:wrap;gap:10px;margin-bottom:16px}
button,a.download{font:inherit;border:1px solid #675340;border-radius:5px;background:#232731;
color:#e7d4b7;padding:8px 13px;text-decoration:none;cursor:pointer}
button[aria-pressed=true]{background:#684529;color:#fff3d8;border-color:#db9c52}
figure{margin:0}figure img{display:block;width:100%;max-height:760px;object-fit:contain;background:#08090c}
figcaption{padding:12px 0;line-height:1.5}.columns{display:grid;grid-template-columns:1.2fr 1fr;gap:18px;
margin-top:20px}pre{font:12px ui-monospace,monospace;white-space:pre-wrap;overflow-wrap:anywhere}
table{width:100%;border-collapse:collapse;font-size:13px}td,th{text-align:left;padding:10px 7px;
border-bottom:1px solid #343a45;vertical-align:top}td code{overflow-wrap:anywhere}
details{margin:12px 0}summary{cursor:pointer;color:#e2b677}a{color:#edb575}
@media(max-width:800px){.columns{grid-template-columns:1fr}main{padding:14px}}
</style><main><header><h1>__TITLE__</h1>
<p>A new, editable Dark Iron dungeon prototype: checkpoint, ore handling and a final forge chamber.
Native map assets and rendered diagnostics are saved separately with checksums and evidence IDs.</p>
<p class="muted">Blender images are diagnostic views. Native client visibility, runtime reachability,
actor traversal and actual combat still require in-game validation.</p></header>
<section class="panel"><div id="views" class="toolbar"></div><figure><img id="frame" alt="Dungeon diagnostic">
<figcaption id="caption"></figcaption></figure><details><summary>Fixed camera and frame evidence</summary>
<pre id="frame-evidence"></pre></details></section><div class="columns"><section class="panel">
<h2>Saved artifacts</h2><table><thead><tr><th>Artifact</th><th>Stable ID / drill-down</th></tr></thead>
<tbody id="artifacts"></tbody></table><p><a href="overview.json">Concise overview</a> ·
<a href="package-receipt.json">Package hashes</a> · <a href="WORK_STATE.md">Current work state</a></p>
</section><section class="panel"><h2>Measured and pending</h2><pre id="validation"></pre>
<details><summary>Scene summary</summary><pre id="scene-summary"></pre></details>
<p class="muted">Default inspection reads this saved summary. Full mesh and individual measurements
are retrieved only with an explicit report or evidence query.</p></section></div></main>
<script type="application/json" id="data">__DATA__</script><script>
const data=JSON.parse(document.getElementById('data').textContent), overview=data.overview;
const frame=document.getElementById('frame'), caption=document.getElementById('caption');
function show(index){const item=data.frames[index];if(!item)return;
frame.src=item.url;frame.alt=item.name+' — diagnostic dungeon view';caption.textContent=item.name;
document.getElementById('frame-evidence').textContent=JSON.stringify(item,null,2);
document.querySelectorAll('#views button').forEach((button,i)=>button.setAttribute('aria-pressed',i===index));}
data.frames.forEach((item,index)=>{const button=document.createElement('button');button.textContent=item.name;
button.addEventListener('click',()=>show(index));document.getElementById('views').append(button);});
Object.entries(overview.artifacts).forEach(([role,item])=>{const row=document.createElement('tr');
const label=document.createElement('td'), detail=document.createElement('td'), link=document.createElement('a');
label.textContent=role;link.href=item.url;link.textContent='Saved JSON';detail.append(link);
const code=document.createElement('pre');
code.textContent=item.id+'\\nRun-Python.cmd inspect_dungeon.py report --id '+item.id;
detail.append(code);row.append(label,detail);document.getElementById('artifacts').append(row);});
document.getElementById('validation').textContent=JSON.stringify(overview.validation,null,2);
document.getElementById('scene-summary').textContent=JSON.stringify(overview.summary,null,2);show(0);
</script></html>"""
    (root / "Cindervein-Foundry.html").write_text(body.replace("__TITLE__", title).replace("__DATA__", data),
                                               encoding="utf-8", newline="\n")
    return str(root / "Cindervein-Foundry.html")


def package_dungeon(lab, artifacts, summary, captures=()):
    """Index already measured/rendered/exported results; do not derive them again.

    artifacts maps roles to {path, summary}. Exact snapshots and ID-bearing
    measurements are immutable; concise summaries use the existing SQLite store.
    """
    root = isolated_path(lab)
    root.mkdir(parents=True, exist_ok=True)
    store, saved, hashes = CaveStore(root / "store"), {}, []
    for role, descriptor in artifacts.items():
        kind = "dungeon-v" + str(INDEX_VERSION) + "-" + role
        path = _inside(root, descriptor["path"])
        data = path.read_bytes()
        value = json.loads(data)
        item = store.save(kind, value, descriptor.get("summary", {}), _records(value))
        saved[role] = {"id": item["id"], "url": _url(root, path), "evidence_count": item["evidence_count"]}
        hashes.append({"role": role, "path": str(path), "sha256": hashlib.sha256(data).hexdigest(),
                       "store_id": item["id"]})
    overview = {"name": "Cindervein Foundry", "status": "isolated_generated_dungeon_prototype",
                "evidence_index_version": INDEX_VERSION,
                "summary": summary, "artifacts": saved,
                "validation": {"native_map_files": summary.get("native_map_files", "unknown"),
                    "static_geometry": summary.get("static_geometry", "unknown"),
                    "mmap_supported": (summary.get("mmap_supported", "unknown")
                                       if "navigation" in saved else "unknown"),
                    "runtime_reachable": "unknown", "actor_reachable": "unknown",
                    "dynamic_collision": "unknown", "in_game": "not_tested"},
                "active_client_modified": False, "active_server_modified": False,
                "full_command": "Run-Python.cmd inspect_dungeon.py report --id SAVED_ID --full"}
    overview["id"] = stable_id("dungeon-overview", overview)
    atomic_json(root / "overview.json", overview)
    gallery = _gallery(root, overview, captures)
    receipt = {"id": overview["id"], "artifacts": hashes, "gallery": gallery,
               "gallery_sha256": hashlib.sha256(Path(gallery).read_bytes()).hexdigest(),
               "overview_sha256": hashlib.sha256((root / "overview.json").read_bytes()).hexdigest(),
               "capture_count": len(captures), "active_world_modified": False}
    atomic_json(root / "package-receipt.json", receipt)
    store.export_index()
    return overview


def verified_delivery_zip(lab, output, files):
    """Archive explicit native/testing artifacts without live files or tool caches."""
    root, output = isolated_path(lab), isolated_path(output)
    if output.exists():
        raise ValueError("existing dungeon deliveries are immutable")
    if root not in output.parents:
        raise ValueError("delivery ZIP must remain beneath its dungeon lab")
    records, seen = [], set()
    for destination, source in files.items():
        if (not destination or ":" in destination or destination.startswith(("/", "\\"))
                or any(part in ("", ".", "..") for part in destination.replace("\\", "/").split("/"))):
            raise ValueError("delivery member must be a relative path")
        name = destination.replace("\\", "/")
        if name.casefold() in seen:
            raise ValueError("duplicate delivery member")
        seen.add(name.casefold())
        path = _inside(root, source)
        records.append({"member": name, "path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    if not records or len(records) > 4096:
        raise ValueError("delivery must contain 1-4096 explicit files")
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for record in records:
            archive.write(record["path"], record["member"])
    with zipfile.ZipFile(output) as archive:
        for record in records:
            if (hashlib.sha256(archive.read(record["member"])).hexdigest() != record["sha256"]
                    or hashlib.sha256(Path(record["path"]).read_bytes()).hexdigest() != record["sha256"]):
                raise ValueError("delivery ZIP readback differs from its saved artifact")
    receipt = {"status": "delivery_readback_verified", "path": str(output),
               "sha256": hashlib.sha256(output.read_bytes()).hexdigest(), "members": records,
               "active_client_modified": False, "active_server_modified": False, "in_game_validated": False}
    receipt["id"] = stable_id("dungeon-delivery", receipt)
    atomic_json(output.with_suffix(".zip-receipt.json"), receipt)
    return {key: receipt[key] for key in ("id", "status", "path", "sha256")}
