"""Match the original metal strip to complete, unmodified Goblin source atlases."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image


def select_palettes(source):
    result = []
    for color in range(19):
        original = source / f"hair00_{color:02}_hd.blp"
        with Image.open(original) as image:
            rgba = np.array(image.convert("RGBA"))
        if rgba.shape != (256, 512, 4) or rgba[:, 256:, 3].any():
            raise ValueError("Expected the audited incomplete 512x256 hair atlas")
        # The source's existing left metal strip and complete right metal strip share
        # their vertical layout. Compare the metal, excluding differently arranged gems.
        original_metal = rgba[40:96, 221:235, :3].astype(np.int16)
        candidates = []
        for palette in range(1, 9):
            path = source / f"hair{palette:02}_{color:02}_hd.blp"
            with Image.open(path) as image:
                complete = np.array(image.convert("RGBA"))
            if complete.shape != rgba.shape or np.any(complete[:, :, 3] != 255):
                raise ValueError("Expected a complete opaque native atlas")
            left_error = np.abs(complete[:, :256].astype(np.int16) - rgba[:, :256].astype(np.int16))
            if left_error.mean() > 0.2:
                raise ValueError("Candidate changes the existing hair artwork")
            score = float(np.abs(complete[40:96, 477:491, :3].astype(np.int16) - original_metal).mean())
            candidates.append((score, palette, path, float(left_error.mean())))
        score, palette, path, left_error = min(candidates)
        result.append({"hair_color": color, "native_palette": palette, "source": str(path),
                       "source_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                       "metal_mean_rgb_error": round(score, 6),
                       "left_half_mean_rgba_error": round(left_error, 6),
                       "match": "close" if score < 2 else "closest available native palette",
                       "all_palette_scores": {str(p): round(s, 6) for s, p, _, _ in candidates}})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(select_palettes(args.source), indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
