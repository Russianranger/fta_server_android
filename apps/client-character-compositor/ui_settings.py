"""Keep both native Player Textures sliders and graphics presets compatible with the 1024 EXE."""
import argparse
from pathlib import Path
import re


MARKER = b"local function WXL_NormalizePlayerTexturePresets()"
HELPER = b"""local function WXL_NormalizePlayerTexturePresets()
    for _, preset in ipairs(GraphicsQualityLevels or {}) do
        if ( preset.VideoOptionsEffectsPanelPlayerTexture == 9 ) then
            preset.VideoOptionsEffectsPanelPlayerTexture = 10;
        end
    end
end

"""


def repair(raw):
    if MARKER in raw:
        assert b'componentTextureLevel' in raw and b'maxValue = 10' in raw
        assert raw.count(b'WXL_NormalizePlayerTexturePresets();') == 3
        return raw
    pattern = rb'(componentTextureLevel\s*=\s*\{[^\r\n]*?maxValue\s*=\s*)9(\s*,)'
    raw, count = re.subn(pattern, rb'\g<1>10\2', raw)
    assert count == 1, 'Unknown Player Textures options; do not replace this file'
    functions = (
        b'function VideoOptionsEffectsPanel_SetVideoQuality (quality)',
        b'function VideoOptionsEffectsPanel_GetVideoQuality ()',
        b'function VideoOptionsEffectsPanel_FixupQualityLevels ()',
    )
    newline = b'\r\n' if b'\r\n' in raw else b'\n'
    assert raw.count(functions[0]) == 1
    raw = raw.replace(functions[0], HELPER.replace(b'\n', newline) + functions[0], 1)
    for declaration in functions:
        assert raw.count(declaration + newline) == 1
        raw = raw.replace(declaration + newline,
                          declaration + newline + b'\tWXL_NormalizePlayerTexturePresets();' + newline, 1)
    maximum = b'local maxValue = BlizzardOptionsPanel_GetCVarMaxSafe(control.cvar);'
    assert raw.count(maximum) == 1
    raw = raw.replace(maximum, maximum + newline +
                      b'\t\t\t\tif ( control.cvar == "componentTextureLevel" ) then' + newline +
                      b'\t\t\t\t\tmaxValue = 10;' + newline + b'\t\t\t\tend', 1)
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    assert args.input.resolve() != args.output.resolve(), 'Write a separate candidate'
    result = repair(args.input.read_bytes())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(result)


if __name__ == '__main__':
    main()
