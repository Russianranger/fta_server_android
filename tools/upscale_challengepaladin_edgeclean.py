"""ESRGAN 2x upscaling with premultiplied-alpha edge protection for UV atlases."""

from pathlib import Path

import numpy as np
import torch
from PIL import Image
from spandrel import ModelLoader


SOURCE = Path(r"F:\Downloads\Paladin")
DESTINATION = SOURCE / "challengepaladin_red_ai2x_edgeclean_png"
MODEL = Path(
    r"F:\StableDiffusion\stable-diffusion-webui-reForge-clean\models\ESRGAN"
    r"\4x-UltraSharp.pth"
)


def resize_float_plane(plane: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    image = Image.fromarray(plane.astype(np.float32), "F")
    return np.asarray(image.resize(size, Image.Resampling.LANCZOS), dtype=np.float32)


def enhance_one(model, source: Path, destination: Path) -> None:
    with Image.open(source) as image:
        rgba = image.convert("RGBA")
        rgb = np.asarray(rgba.convert("RGB"), dtype=np.float32) / 255.0
        alpha = np.asarray(rgba.getchannel("A"), dtype=np.float32) / 255.0

    tensor = torch.from_numpy(rgb).permute(2, 0, 1).unsqueeze(0).cuda()
    with torch.inference_mode():
        enhanced = model(tensor).clamp_(0.0, 1.0)
    enhanced_rgb = enhanced.squeeze(0).permute(1, 2, 0).float().cpu().numpy()

    # Keep colour and alpha together during reduction.  This prevents hidden
    # pixels outside a UV island from contaminating its antialiased boundary.
    alpha_4x = resize_float_plane(alpha, (enhanced_rgb.shape[1], enhanced_rgb.shape[0]))
    premultiplied = enhanced_rgb * alpha_4x[:, :, None]
    target_size = (rgba.width * 2, rgba.height * 2)
    alpha_2x = resize_float_plane(alpha_4x, target_size).clip(0.0, 1.0)
    colour_2x = np.stack(
        [resize_float_plane(premultiplied[:, :, channel], target_size) for channel in range(3)],
        axis=2,
    )
    safe_alpha = np.maximum(alpha_2x[:, :, None], 1.0 / 255.0)
    colour_2x = np.where(alpha_2x[:, :, None] > 0.0, colour_2x / safe_alpha, 0.0).clip(0.0, 1.0)
    result = np.dstack((colour_2x, alpha_2x[:, :, None]))
    result = (result * 255.0).round().astype(np.uint8)
    destination.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(result, "RGBA").save(destination, "PNG", optimize=False)


def main() -> None:
    files = sorted(SOURCE.glob("*challengepaladin*red*.png"))
    if not files:
        raise SystemExit(f"No matching source PNGs found in {SOURCE}")
    DESTINATION.mkdir(parents=True, exist_ok=True)
    model = ModelLoader().load_from_file(MODEL).cuda().eval()
    for source in files:
        print(f"Edge-clean ESRGAN 2x: {source.name}")
        enhance_one(model, source, DESTINATION / source.name)
    print(f"Wrote {len(files)} files to {DESTINATION}")


if __name__ == "__main__":
    main()
