#!/usr/bin/env python3
"""Repair PocketPals portrait transparency without erasing dark interior art.

The generated portrait batches use a near-black/purple canvas. A simple color
key leaks into black fur, armor, and outlines, so this tool builds a foreground
silhouette from color-distance seeds, closes/fills only interior gaps, and
feathers the resulting outer edge. Existing portraits with useful alpha are
left untouched unless --force is supplied.
"""

from __future__ import annotations

import argparse
import math
from collections import deque
from pathlib import Path

from PIL import Image, ImageFilter, ImageStat


def border_background(rgb: Image.Image, width: int = 6) -> tuple[int, int, int]:
    width = max(1, min(width, rgb.width // 4, rgb.height // 4))
    pixels = []
    for y in range(rgb.height):
        for x in range(rgb.width):
            if x < width or x >= rgb.width - width or y < width or y >= rgb.height - width:
                pixels.append(rgb.getpixel((x, y)))
    pixels.sort(key=lambda p: (p[0] + p[1] + p[2], p[0], p[1], p[2]))
    sample = pixels[: max(1, len(pixels) * 3 // 4)]
    return tuple(int(round(sum(p[i] for p in sample) / len(sample))) for i in range(3))


def fill_enclosed_holes(mask: Image.Image) -> Image.Image:
    width, height = mask.size
    data = bytearray(mask.tobytes())
    visited = bytearray(width * height)
    queue: deque[int] = deque()

    def enqueue(x: int, y: int) -> None:
        index = y * width + x
        if not visited[index] and data[index] == 0:
            visited[index] = 1
            queue.append(index)

    for x in range(width):
        enqueue(x, 0)
        enqueue(x, height - 1)
    for y in range(height):
        enqueue(0, y)
        enqueue(width - 1, y)

    while queue:
        index = queue.popleft()
        x, y = index % width, index // width
        if x > 0:
            enqueue(x - 1, y)
        if x + 1 < width:
            enqueue(x + 1, y)
        if y > 0:
            enqueue(x, y - 1)
        if y + 1 < height:
            enqueue(x, y + 1)

    for index, value in enumerate(data):
        if value == 0 and not visited[index]:
            data[index] = 255
    return Image.frombytes("L", (width, height), bytes(data))


def has_useful_alpha(image: Image.Image) -> bool:
    if "A" not in image.getbands():
        return False
    lo, hi = image.getchannel("A").getextrema()
    return lo < 250 and hi > 0


def remove_detached_dark_debris(image: Image.Image) -> int:
    """Clear disconnected canvas fragments without touching the main artwork.

    Generated portraits occasionally retain isolated near-black islands after
    the edge-aware silhouette pass.  Dark pixels attached to the Pal remain
    part of the largest component, while colored detached spell particles are
    protected by the component brightness test.
    """
    rgba = image.convert("RGBA")
    width, height = rgba.size
    pixels = rgba.load()
    visited = bytearray(width * height)
    components: list[list[int]] = []

    for y in range(height):
        for x in range(width):
            start = y * width + x
            if visited[start] or pixels[x, y][3] <= 24:
                continue
            visited[start] = 1
            queue = deque([start])
            component: list[int] = []
            while queue:
                index = queue.popleft()
                component.append(index)
                cx, cy = index % width, index // width
                for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
                    if nx < 0 or nx >= width or ny < 0 or ny >= height:
                        continue
                    neighbor = ny * width + nx
                    if not visited[neighbor] and pixels[nx, ny][3] > 24:
                        visited[neighbor] = 1
                        queue.append(neighbor)
            components.append(component)

    if not components:
        return 0
    main = max(components, key=len)
    cleared = 0
    for component in components:
        if component is main:
            continue
        values = sorted(max(pixels[index % width, index // width][:3]) for index in component)
        median = values[len(values) // 2]
        p95 = values[min(len(values) - 1, int(len(values) * 0.95))]
        debris = (len(component) < 12 and p95 < 80) or (median < 24 and p95 < 64)
        if not debris:
            continue
        for index in component:
            x, y = index % width, index // width
            r, g, b, _ = pixels[x, y]
            pixels[x, y] = (r, g, b, 0)
            cleared += 1
    if cleared:
        image.paste(rgba)
    return cleared


def repair(source: Path, destination: Path, force: bool = False, cleanup: bool = False) -> bool:
    with Image.open(source) as opened:
        if has_useful_alpha(opened) and not force:
            image = opened.convert("RGBA")
            cleared = remove_detached_dark_debris(image) if cleanup else 0
            if cleared or source.resolve() != destination.resolve():
                destination.parent.mkdir(parents=True, exist_ok=True)
                image.info = {}
                image.save(destination, format="TGA", compression=None)
            return cleared > 0
        image = opened.convert("RGBA")

    rgb = image.convert("RGB")
    bg_r, bg_g, bg_b = border_background(rgb)
    seed = Image.new("L", rgb.size, 0)
    seed_data = bytearray(rgb.width * rgb.height)
    soft_data = bytearray(rgb.width * rgb.height)

    for index, (r, g, b) in enumerate(rgb.getdata()):
        distance = math.sqrt((r - bg_r) ** 2 + (g - bg_g) ** 2 + (b - bg_b) ** 2)
        brightness = max(r, g, b)
        # Saturated colored edge pixels are foreground even when their value is
        # low; neutral canvas pixels must clear both tests.
        chroma = max(r, g, b) - min(r, g, b)
        foreground = distance >= 28 or brightness >= 42 or (chroma >= 20 and distance >= 20)
        seed_data[index] = 255 if foreground else 0
        soft_data[index] = max(0, min(255, int(round((distance - 9) * 255 / 24))))

    seed.frombytes(bytes(seed_data))
    soft = Image.frombytes("L", rgb.size, bytes(soft_data))
    # Reach a few pixels into dark outlines, close narrow breaks, and restore
    # dark regions enclosed by visible artwork. Exterior gaps stay transparent.
    silhouette = seed.filter(ImageFilter.MaxFilter(7))
    silhouette = silhouette.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5))
    silhouette = fill_enclosed_holes(silhouette)
    silhouette = silhouette.filter(ImageFilter.GaussianBlur(0.65))
    alpha = Image.new("L", rgb.size)
    alpha_data = bytearray(rgb.width * rgb.height)
    for index, (solid, soft_value) in enumerate(zip(silhouette.getdata(), soft.getdata())):
        alpha_data[index] = min(solid, max(soft_value, solid if solid >= 220 else soft_value))
    alpha.frombytes(bytes(alpha_data))

    image.putalpha(alpha)
    if cleanup:
        remove_detached_dark_debris(image)
    destination.parent.mkdir(parents=True, exist_ok=True)
    # The 3.3.5 UI loader is most reliable with ordinary uncompressed 32-bit
    # TGA files. Preserve compatibility even though RLE would ship smaller.
    image.info = {}
    image.save(destination, format="TGA", compression=None)
    return True


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path, help="Portrait TGA or directory")
    parser.add_argument("--output", type=Path, help="Output file/directory; defaults to in-place")
    parser.add_argument("--force", action="store_true", help="Rebuild even when useful alpha exists")
    parser.add_argument("--cleanup-dark-debris", action="store_true",
                        help="Remove only disconnected near-black canvas fragments")
    args = parser.parse_args()

    sources = sorted(args.source.glob("Portrait_*.tga")) if args.source.is_dir() else [args.source]
    if not sources:
        parser.error("no Portrait_*.tga files found")

    changed = 0
    for source in sources:
        if args.output:
            destination = args.output / source.name if args.source.is_dir() else args.output
        else:
            destination = source
        changed += int(repair(source, destination, args.force, args.cleanup_dark_debris))
    print(f"Repaired {changed} of {len(sources)} portrait(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
