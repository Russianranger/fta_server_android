"""Create a non-destructive 2x ESRGAN-enhanced copy of the Paladin UV atlases.

The model only sees the existing raster pixels; it never regenerates or moves
UV islands.  Colour channels receive a 4x ESRGAN pass and are then reduced to
the requested 2x power-of-two size.  Alpha is separately resampled so its
mask remains aligned with the source atlas.
"""

from pathlib import Path

import numpy as np
import torch
from PIL import Image
from spandrel import ModelLoader


SOURCE = Path(r"F:\Downloads\Paladin")
DESTINATION = SOURCE / "challengepaladin_red_ai2x_png"
MODEL = Path(
    r"F:\StableDiffusion\stable-diffusion-webui-reForge-clean\models\ESRGAN"
    r"\4x-UltraSharp.pth"
)


def enhance_rgb(model, image: Image.Image) -> Image.Image:
    rgb = image.convert("RGB")
    pixels = np.asarray(rgb, dtype=np.float32) / 255.0
    tensor = torch.from_numpy(pixels).permute(2, 0, 1).unsqueeze(0).cuda()

    with torch.inference_mode():
        result = model(tensor).clamp_(0.0, 1.0)

    output = result.squeeze(0).permute(1, 2, 0).float().cpu().numpy()
    output = (output * 255.0).round().astype(np.uint8)
    enhanced_4x = Image.fromarray(output, "RGB")
    return enhanced_4x.resize((rgb.width * 2, rgb.height * 2), Image.Resampling.LANCZOS)


def enhance_one(model, source: Path, destination: Path) -> None:
    with Image.open(source) as original:
        source_rgba = original.convert("RGBA")
        enhanced = enhance_rgb(model, source_rgba)
        alpha = source_rgba.getchannel("A").resize(enhanced.size, Image.Resampling.LANCZOS)
        result = enhanced.convert("RGBA")
        result.putalpha(alpha)
        destination.parent.mkdir(parents=True, exist_ok=True)
        result.save(destination, "PNG", optimize=False)


def main() -> None:
    files = sorted(SOURCE.glob("*challengepaladin*red*.png"))
    if not files:
        raise SystemExit(f"No matching source PNGs found in {SOURCE}")

    DESTINATION.mkdir(parents=True, exist_ok=True)
    model = ModelLoader().load_from_file(MODEL).cuda().eval()
    for source in files:
        destination = DESTINATION / source.name
        print(f"ESRGAN 2x: {source.name}")
        enhance_one(model, source, destination)
    print(f"Wrote {len(files)} files to {DESTINATION}")


if __name__ == "__main__":
    main()
