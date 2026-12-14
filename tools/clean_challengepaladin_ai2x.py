"""Apply a restrained fixed-resolution neural restoration pass to UV atlases.

RGB is blended 35% from the neural-restored output; alpha is copied byte-for-
byte from the 2x source.  This intentionally favors mapped-art stability over
aggressive repainting.
"""

from pathlib import Path

import numpy as np
import torch
from PIL import Image
from spandrel import ModelLoader


SOURCE = Path(r"F:\Downloads\Paladin\challengepaladin_red_ai2x_png")
DESTINATION = Path(r"F:\Downloads\Paladin\challengepaladin_red_ai2x_cleaned_png")
MODEL = Path(
    r"F:\StableDiffusion\stable-diffusion-webui-reForge-clean\models\ESRGAN"
    r"\1x-ITF-SkinDiffDetail-Lite-v1.pth"
)
RESTORATION_BLEND = 0.35


def restore_rgb(model, image: Image.Image) -> Image.Image:
    rgb = image.convert("RGB")
    pixels = np.asarray(rgb, dtype=np.float32) / 255.0
    tensor = torch.from_numpy(pixels).permute(2, 0, 1).unsqueeze(0).cuda()
    with torch.inference_mode():
        restored = model(tensor).clamp_(0.0, 1.0)
    restored_pixels = restored.squeeze(0).permute(1, 2, 0).float().cpu().numpy()
    restored_image = Image.fromarray((restored_pixels * 255.0).round().astype(np.uint8), "RGB")
    return Image.blend(rgb, restored_image, RESTORATION_BLEND)


def main() -> None:
    sources = sorted(SOURCE.glob("*challengepaladin*red*.png"))
    if not sources:
        raise SystemExit(f"No PNG files found in {SOURCE}")
    DESTINATION.mkdir(parents=True, exist_ok=True)
    model = ModelLoader().load_from_file(MODEL).cuda().eval()
    for source in sources:
        with Image.open(source) as image:
            rgba = image.convert("RGBA")
            cleaned = restore_rgb(model, rgba).convert("RGBA")
            cleaned.putalpha(rgba.getchannel("A"))
            destination = DESTINATION / source.name
            cleaned.save(destination, "PNG", optimize=False)
            print(f"Restored: {source.name}")
    print(f"Wrote {len(sources)} cleaned atlases to {DESTINATION}")


if __name__ == "__main__":
    main()
