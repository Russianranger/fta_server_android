"""Exercise the actual login/in-game Lua callbacks and reproduce the old high-quality clamp."""
import argparse
from pathlib import Path
import sys
from ui_settings import repair


BOOTSTRAP = r'''
CONTROLTYPE_SLIDER = 1;
CONTROLTYPE_CHECKBOX = 2;
abs = math.abs;
GetCVar = function() return "0" end;
GetCVarBool = function() return false end;
SetCVar = function() end;
CreateFrame = function()
    return setmetatable({}, {__index=function() return function() end end});
end;
'''

EXERCISE = r'''
local maximum = EffectsPanelOptions.componentTextureLevel.maxValue;
VideoOptionsEffectsPanelPlayerTexture = {
    cvar="componentTextureLevel", type=CONTROLTYPE_SLIDER, value=10,
    SetDisplayValue=function(self, value) self.value=math.max(8, math.min(maximum, value)) end,
    GetValue=function(self) return self.value end,
};
OtherControl = {
    cvar="otherSetting", type=CONTROLTYPE_SLIDER, value=9,
    SetDisplayValue=function(self, value) self.value=value end,
    GetValue=function(self) return self.value end,
};
GraphicsQualityLevels = {
    {VideoOptionsEffectsPanelPlayerTexture=8, OtherControl=9},
    {VideoOptionsEffectsPanelPlayerTexture=9, OtherControl=9},
};
BlizzardOptionsPanel_GetCVarMinSafe = function(cvar) return cvar=="componentTextureLevel" and 8 or 0 end;
BlizzardOptionsPanel_GetCVarMaxSafe = function() return 9 end;
VideoOptionsEffectsPanel = {};
VideoOptionsEffectsPanel_SetVideoQualityLabels = function() end;
VIDEO_OPTIONS_COMPARISON_EPSILON = 0.0001;
VideoOptionsEffectsPanelPlayerTexture:SetDisplayValue(10);
assert(VideoOptionsEffectsPanelPlayerTexture.value == EXPECTED_MAX);
VideoOptionsEffectsPanel_FixupQualityLevels();
assert(GraphicsQualityLevels[1].VideoOptionsEffectsPanelPlayerTexture == 8);
assert(GraphicsQualityLevels[2].VideoOptionsEffectsPanelPlayerTexture == EXPECTED_MAX);
assert(GraphicsQualityLevels[2].OtherControl == 9);
VideoOptionsEffectsPanel_SetVideoQuality(2);
assert(VideoOptionsEffectsPanelPlayerTexture.value == EXPECTED_MAX);
assert(VideoOptionsEffectsPanel_GetVideoQuality() == 2);
VideoOptionsEffectsPanel_SetVideoQuality(1);
assert(VideoOptionsEffectsPanelPlayerTexture.value == 8);
assert(OtherControl.value == 9);
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inputs', type=Path)
    parser.add_argument('--lua-deps', required=True)
    args = parser.parse_args()
    sys.path.insert(0, args.lua_deps)
    from lupa.lua51 import LuaRuntime
    files = list(args.inputs.rglob('VideoOptionsPanels.lua'))
    assert len(files) >= 2
    for path in files:
        before = path.read_bytes()
        after = repair(before)
        assert repair(after) == after
        for raw, maximum in ((before, 9), (after, 10)):
            lua = LuaRuntime()
            lua.execute(BOOTSTRAP)
            lua.execute(raw.decode('utf-8-sig'))
            lua.globals().EXPECTED_MAX = maximum
            lua.execute(EXERCISE)
        print('PASS:', path, 'old clamp reproduced; level 10 survives presets and refresh; low/other settings retained')


if __name__ == '__main__':
    main()
