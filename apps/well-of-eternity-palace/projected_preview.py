"""Self-contained moving review of the final decoded native models, textures and animation tracks."""
import base64
import io
import json
from pathlib import Path
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import projected_ground as task


def compact_track(track, default):
    blocks = track["sequence_blocks"]
    if not blocks:
        return dict(times=[0], values=[default], period=0, interpolation=0)
    block = blocks[0]
    assert block["status"] == "embedded" and track["interpolation"] in (0, 1)
    return dict(times=block["times"], values=block["values"],
                period=track["global_sequence_duration_ms"] or 0, interpolation=track["interpolation"],
                quaternion=track["value_format"] == "4H")


def export():
    plan = task.common.load(task.ROOT / "Plan.json")
    assets = {r["member"].casefold(): Path(r["path"]) for r in plan["assets"] if r["label"] == "chromiecraft"}
    models, textures = [], {}
    folder = task.ROOT / "Preview"
    folder.mkdir(exist_ok=True)
    for definition in sorted(plan["models"], key=lambda r: r["name"]):
        path = Path(definition["path"])
        meta = task.inspect_model(path)
        raw, skin = path.read_bytes(), path.with_name(path.stem + "00.skin").read_bytes()
        vertices = [struct.unpack("<3f4B4B3f4f", v) for v in task.array(raw, 60, 48)]
        native_meshes = task.posed_geometry(meta, raw, skin, 0, 0, {})
        layers = []
        for index, (batch, mesh) in enumerate(zip(meta["skin"]["batches"], native_meshes)):
            member = meta["textures"][meta["lookups"]["texture_lookup"][batch[9]]]["filename"]
            file = assets.get(member.casefold(), task.ROOT / "Dependencies" / member)
            texture_key = task.common.digest(file)
            if texture_key not in textures:
                pixels = task.decode_blp(file.read_bytes())
                png = folder / (texture_key + ".png")
                pixels.save(png)
                buffer = io.BytesIO()
                pixels.save(buffer, format="PNG")
                textures[texture_key] = "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()
            used = sorted({i for triangle in mesh["triangles"] for i in triangle})
            remap = {old: new for new, old in enumerate(used)}
            weights = {tuple(vertices[i][3:11]) for i in used}
            assert len(weights) == 1 and next(iter(weights))[:4] == (255, 0, 0, 0)
            bone = next(iter(weights))[4]
            color = meta["colors"][batch[5]]
            alpha = meta["texture_weights"][meta["lookups"]["transparency_lookup"][batch[11]]]
            layers.append(dict(projected=bool(batch[0] & 4), role=definition["layers"][index]["role"],
                               texture=texture_key,
                               vertices=[[float(x) for x in (*vertices[i][:3], *vertices[i][14:16])] for i in used],
                               triangles=[[remap[i] for i in triangle] for triangle in mesh["triangles"]],
                               rotation=compact_track(meta["bones"][bone]["rotation"], [32767.5] * 3 + [65535]),
                               color=compact_track(color["color"], [1, 1, 1]),
                               alpha=compact_track(alpha["alpha"], 1),
                               color_alpha=compact_track(color["alpha"], 1)))
        theme, kind = definition["name"].split("_")[1::2]
        models.append(dict(name=definition["name"], theme=theme, kind=kind, layers=layers,
                           sha256=task.common.digest(path)))
    data = dict(models=models, textures=textures, extent=task.EXTENT)
    template = Path(__file__).with_name("projected_preview.html").read_text(encoding="utf-8")
    html = template.replace("/*__NATIVE_DATA__*/", json.dumps(data, separators=(",", ":")))
    output = folder / "All_Circles_Animated.html"
    output.write_text(html, encoding="utf-8", newline="\n")
    task.common.save(folder / "Native_Review_Data.json", data)
    print("Animated gallery: " + str(output), flush=True)


def overview():
    """Render a portable GIF from decoded native poses. The HTML also provides angled/rim-only views."""
    folder = task.ROOT / "Preview"
    data = task.common.load(folder / "Native_Review_Data.json")
    size, header, frames = 220, 30, []
    font = ImageFont.truetype(r"C:\Windows\Fonts\segoeui.ttf", 13)
    title = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 18)
    # Every layer uses the centered inverse-pose UV transform of the native projected client pass.
    models = task.common.load(task.ROOT / "Plan.json")["models"]
    models = sorted(models, key=lambda r: r["name"])
    cached = []
    for model in models:
        path = Path(model["path"])
        meta = task.inspect_model(path)
        raw, skin = path.read_bytes(), path.with_name(path.stem + "00.skin").read_bytes()
        layers = next(m for m in data["models"] if m["name"] == model["name"])["layers"]
        pixels = [np.asarray(Image.open(folder / (layer["texture"] + ".png")).convert("RGBA")) / 255
                  for layer in layers]
        cached.append((model, meta, raw, skin, pixels))
    axis = (np.arange(size) + .5) * (2 * task.EXTENT / size) - task.EXTENT
    xx, yy = np.meshgrid(axis, axis)
    positions = np.stack((xx, yy, np.ones_like(xx)), axis=-1)
    # An integer number of each independent native clock is very long; retain real timing and mark
    # this as a six-second excerpt instead of silently resynchronizing the different effects.
    for frame in range(60):
        time = frame * 100
        sheet = Image.new("RGB", (size * 2 + 24, (size + header) * 7 + 80), "#171c27")
        draw = ImageDraw.Draw(sheet)
        draw.text((12, 10), "All corrected circles | animated after", font=title, fill="#f2e8cc")
        draw.text((12, 38), "Native poses and alpha | offline preview | 6-second excerpt", font=font, fill="#b8c2d5")
        for index, (model, meta, raw, skin, textures) in enumerate(cached):
            meshes = task.posed_geometry(meta, raw, skin, time, 0, {})
            rgb = np.zeros((size, size, 3)) + np.array([.09, .11, .15])
            for mesh, tex in zip(meshes, textures):
                used = sorted({i for t in mesh["triangles"] for i in t})[:3]
                p = np.array([mesh["positions"][i][:2] + [1] for i in used])
                uv = np.array([mesh["uv"][i] for i in used])
                pixels = task.sample_texture(tex, positions @ np.linalg.solve(p, uv), 0)
                rgb += pixels[..., :3] * pixels[..., 3:4] * np.array(mesh["color"]) * mesh["alpha"]
            image = Image.fromarray(np.uint8(np.clip(rgb * 255 + .5, 0, 255)))
            image = image.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            x, y = 12 + index % 2 * size, 70 + index // 2 * (size + header)
            sheet.paste(image, (x, y + header))
            name = model["name"].replace("Telegraph_", "").replace("_Circle_", " / ")
            draw.text((x + 4, y + 7), name, font=font, fill="#eddcb4" if "Soak" in name else "#f19c9c")
        frames.append(sheet)
        if frame % 10 == 0:
            print("Overview frame " + str(frame) + "/60", flush=True)
    frames[0].save(folder / "All_Circles_After.gif", save_all=True, append_images=frames[1:],
                   duration=100, loop=0, optimize=False, disposal=2)
    print("Moving overview saved", flush=True)


if __name__ == "__main__":
    {"export": export, "overview": overview}[sys.argv[1]]()
