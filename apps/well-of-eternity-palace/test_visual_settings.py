"""Exercise the actual 3.3.5 video-panel functions and appended policy in separate Lua 5.1 states."""
import sys
from pathlib import Path

from projected_ground import ROOT, common

sys.path.insert(0, str(ROOT / "ToolDependencies"))
from lupa.lua51 import LuaRuntime

FIXTURE = r'''
values = {specular="1", projectedtextures="0", ffxglow="1"};
writes = {};
function GetCVar(name) return values[string.lower(name)]; end
function GetCVarDefault(name) return name == "specular" and "1" or "0"; end
function SetCVar(name, value, ...)
    writes[#writes + 1] = {name, value, ...};
    values[string.lower(name)] = tostring(value);
    return "native-result", nil, 123;
end
function ConsoleExec(command)
    values.projectedtextures = "0";
    values.specular = "1";
    return command, nil, 42;
end
function RestoreVideoEffectsDefaults()
    values.projectedtextures = "0";
    values.specular = "1";
    values.ffxglow = "0";
end
function securecall(fn, ...) return fn(...); end
tinsert = table.insert; gsub = string.gsub; abs = math.abs;
OPTIONS_FARCLIP_MIN = 200; OPTIONS_FARCLIP_MAX = 1000;
VIDEO_OPTIONS_CUSTOM_QUALITY = 0; VIDEO_OPTIONS_COMPARISON_EPSILON = .00001;
GRAY_FONT_COLOR = {r=.5,g=.5,b=.5};
local methods = {};
function methods:SetChecked(value) self.checked = value; end
function methods:GetChecked() return self.checked; end
function methods:Enable() self.enabled = true; end
function methods:Disable() self.enabled = false; end
function methods:GetName() return self.name; end
function methods:SetValue(v) self.value = v; end
function methods:SetText(...) end
function methods:SetFormattedText(...) end
function methods:SetTextColor(...) end
function methods:GetFontObject() return self; end
function methods:GetTextColor() return 1,1,1; end
function control(name, cvar)
    local object = setmetatable({name=name,cvar=cvar,type=1,enabled=true}, {__index=methods});
    _G[name] = object;
    _G[name.."Text"] = setmetatable({}, {__index=methods});
    return object;
end
spec = control("VideoOptionsEffectsPanelSpecularLighting", "specular");
proj = control("VideoOptionsEffectsPanelProjectedTextures", "projectedTextures");
other = control("VideoOptionsEffectsPanelFullScreenGlow", "ffxGlow");
VideoOptionsEffectsPanelQualitySlider = control("Quality", nil);
VideoOptionsEffectsPanelQualityLabel = control("QualityLabel", nil);
VideoOptionsEffectsPanelQualitySubText = control("QualitySubText", nil);
VideoOptionsEffectsPanel = { controls={spec,proj,other} };
GraphicsQualityLevels = {
    {VideoOptionsEffectsPanelSpecularLighting=true, VideoOptionsEffectsPanelProjectedTextures=false,
     VideoOptionsEffectsPanelFullScreenGlow=false},
    {VideoOptionsEffectsPanelSpecularLighting=true, VideoOptionsEffectsPanelProjectedTextures=true,
     VideoOptionsEffectsPanelFullScreenGlow=true},
};
'''

CHECKS = r'''
assert(GetCVar("specular") == "0" and GetCVar("projectedTextures") == "1");
local a,b,c = SetCVar("PROJECTEDTEXTURES", "0", "EVENT_NAME", "extra");
assert(a == "native-result" and b == nil and c == 123);
assert(writes[#writes][2] == "1" and writes[#writes][3] == "EVENT_NAME" and writes[#writes][4] == "extra");
SetCVar("SpEcUlAr", true);
assert(GetCVar("specular") == "0");
SetCVar("unrelated", 2.75, "OTHER_EVENT");
assert(GetCVar("unrelated") == "2.75" and writes[#writes][3] == "OTHER_EVENT");
local a,b,c = ConsoleExec("arbitrary command");
assert(a == "arbitrary command" and b == nil and c == 42);
assert(GetCVar("specular") == "0" and GetCVar("projectedTextures") == "1");
RestoreVideoEffectsDefaults();
assert(GetCVar("specular") == "0" and GetCVar("projectedTextures") == "1" and GetCVar("ffxGlow") == "0");
for pass=1,3 do
    for _, control in ipairs(VideoOptionsEffectsPanel.controls) do
        BlizzardOptionsPanel_SetupControl(control);
    end
    assert(not spec.enabled and not proj.enabled and other.enabled);
    assert(not spec:GetChecked() and proj:GetChecked());
    spec:SetChecked(true); proj:SetChecked(false);
    assert(not spec:GetChecked() and proj:GetChecked());
    spec:Enable(); proj:Enable(); other:Disable(); other:Enable();
    assert(not spec.enabled and not proj.enabled and other.enabled);
    for quality=1,2 do
        VideoOptionsEffectsPanel_SetVideoQuality(quality);
        VideoOptionsPanel_Okay(VideoOptionsEffectsPanel);
        assert(not spec:GetChecked() and proj:GetChecked());
        assert(GetCVar("specular") == "0" and GetCVar("projectedTextures") == "1");
        assert(GetCVar("ffxGlow") == tostring(quality - 1));
    end
    VideoOptionsEffectsPanel_SetCustomQuality();
    assert(not spec.enabled and not proj.enabled and other.enabled);
    spec.newValue="1"; proj.newValue="0";
    VideoOptionsPanel_Okay(VideoOptionsEffectsPanel);
    VideoOptionsPanel_Cancel(VideoOptionsEffectsPanel);
    VideoOptionsEffectsPanel_Default(VideoOptionsEffectsPanel);
    BlizzardOptionsPanel_Refresh(VideoOptionsEffectsPanel);
    assert(not spec:GetChecked() and proj:GetChecked());
    assert(spec.defaultValue == "0" and proj.defaultValue == "1");
    assert(GetCVar("specular") == "0" and GetCVar("projectedTextures") == "1");
end
'''


def main():
    policy = Path(__file__).with_name("required_visual_settings.lua").read_text(encoding="utf-8")
    results = []
    for context in ("FrameXML", "GlueXML"):
        folder = ROOT / "Policy_Before/Interface" / context
        for secure_hooks in (False, True):
            lua = LuaRuntime(unpack_returned_tuples=True)
            lua.execute(FIXTURE)
            if secure_hooks:
                lua.execute('''function hooksecurefunc(name, hook)
                    local original = _G[name];
                    local function after(...) hook(); return ...; end
                    _G[name] = function(...) return after(original(...)); end
                end''')
            lua.execute((folder / "OptionsPanelTemplates.lua").read_text(encoding="utf-8"))
            lua.execute((folder / "VideoOptionsPanels.lua").read_text(encoding="utf-8") + "\n" + policy)
            lua.execute(CHECKS)
            results.append(dict(context=context, secure_hooks=secure_hooks, passed=True))
    common.save(ROOT / "Settings_Tests.json", dict(lua="5.1", contexts=results, gameplay_verified=False))
    print("Lua 5.1: login and in-game policy passed native panel/preset/reset/console/setter fixtures", flush=True)


if __name__ == "__main__":
    main()
