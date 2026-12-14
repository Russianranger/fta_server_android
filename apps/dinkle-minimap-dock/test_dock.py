"""Reproduce Questie marker capture and exercise the complete dock under Lua 5.1."""
from pathlib import Path
from hashlib import sha256
import json
import sys

sys.path.insert(0, r"G:\Codex_Workspace\DeploymentArtifacts\NPCBotPaperdoll_Refresh_20261002-021038\python")
from lupa.lua51 import LuaRuntime

APP = Path(__file__).parent
ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\DinkleMinimapDock_Questie_20261011")
CLIENT = Path(r"G:\WoW Stuff\ChromieCraft_3.3.5a\Interface\AddOns")

MOCK = r'''
frames, messages = {}, {}
local methods = {}
local frameMeta = { __index = methods }
function CreateFrame(kind, name, parent)
    local frame = setmetatable({
        kind = kind, name = name, parent = parent or UIParent, shown = true,
        scripts = {}, hooks = {}, points = {}, width = 32, height = 32, strata = "MEDIUM", level = 1,
    }, frameMeta)
    frames[#frames + 1] = frame
    if name then _G[name] = frame end
    return frame
end
function methods:GetObjectType() return self.kind end
function methods:GetName() return self.name end
function methods:GetParent() return self.parent end
function methods:SetParent(parent) assert(not self.protected); self.parent = parent end
function methods:GetChildren()
    local children = {}
    for _, frame in ipairs(frames) do
        if frame.parent == self then children[#children + 1] = frame end
    end
    return unpack(children)
end
function methods:SetScript(event, callback) self.scripts[event] = callback end
function methods:GetScript(event) return self.scripts[event] end
function methods:HookScript(event, callback)
    self.hooks[event] = self.hooks[event] or {}
    table.insert(self.hooks[event], callback)
end
function methods:Fire(event, ...)
    if self.scripts[event] then self.scripts[event](self, ...) end
    for _, callback in ipairs(self.hooks[event] or {}) do callback(self, ...) end
end
function methods:Show() local changed = not self.shown; self.shown = true; if changed then self:Fire("OnShow") end end
function methods:Hide() local changed = self.shown; self.shown = false; if changed then self:Fire("OnHide") end end
function methods:IsShown() return self.shown end
function methods:IsProtected() return self.protected or false end
function methods:IsMovable() return self.movable or false end
function methods:SetMovable(value) self.movable = value end
function methods:SetWidth(value) self.width = value end
function methods:SetHeight(value) self.height = value end
function methods:GetWidth() return self.width end
function methods:GetHeight() return self.height end
function methods:GetLeft() return self.left or 100 end
function methods:GetRight() return self.right or self:GetLeft() + self.width end
function methods:GetTop() return self.top or 1000 end
function methods:GetBottom() return self.bottom or self:GetTop() - self.height end
function methods:SetPoint(...) assert(not self.protected); self.points[#self.points + 1] = {...} end
function methods:GetPoint(index) return unpack(self.points[index or 1] or {}) end
function methods:GetNumPoints() return #self.points end
function methods:ClearAllPoints() assert(not self.protected); self.points = {} end
function methods:SetFrameStrata(value) assert(not self.protected); self.strata = value end
function methods:GetFrameStrata() return self.strata end
function methods:SetFrameLevel(value) assert(not self.protected); self.level = value end
function methods:GetFrameLevel() return self.level end
function methods:CreateTexture() return CreateFrame("Texture", nil, self) end
function methods:CreateFontString() return CreateFrame("FontString", nil, self) end
function methods:SetVertexColor(...) self.vertexColor = {...} end
function methods:SetTexture(value) self.texturePath = value end
function methods:SetText(value) self.text = value end
local function noop() end
for _, name in ipairs({
    "SetAllPoints", "RegisterEvent", "SetBackdrop", "SetBackdropColor", "SetBackdropBorderColor",
    "SetToplevel", "SetClampedToScreen", "EnableMouse", "RegisterForClicks", "RegisterForDrag",
    "SetTextColor", "SetOwner", "AddLine", "StartMoving", "StopMovingOrSizing",
}) do methods[name] = noop end
UIParent = CreateFrame("Frame", "UIParent")
UIParent.left, UIParent.right, UIParent.top, UIParent.bottom = 0, 1920, 1080, 0
UIParent.width, UIParent.height = 1920, 1080
Minimap = CreateFrame("Frame", "Minimap", UIParent)
MinimapCluster = CreateFrame("Frame", "MinimapCluster", UIParent)
GameTooltip = CreateFrame("GameTooltip", "GameTooltip", UIParent)
DEFAULT_CHAT_FRAME = { AddMessage = function(_, message) messages[#messages + 1] = message end }
SlashCmdList = {}
IsShiftKeyDown = function() return false end
libDBIcon = {objects = {}}
LibStub = function(name) if name == "LibDBIcon-1.0" then return libDBIcon end end
QuestieCompat = { Is335 = true, HBDPins = { activeMinimapPins = {}, worldmapPins = {} } }
Questie = {icons = {glow = "QuestieGlow"}, Debug = noop}
QuestieFramePool = {Qframe = {}}
local _Qframe = {
    OnClick = noop, OnLeave = noop, BaseOnShow = noop, BaseOnHide = noop,
}
function launcher(name, parent)
    local frame = CreateFrame("Button", name, parent or Minimap)
    frame:SetScript("OnClick", function() frame.clicks = (frame.clicks or 0) + 1 end)
    frame:SetPoint("CENTER", Minimap, "CENTER", 14, -8)
    return frame
end
function initialize()
    for _, frame in ipairs(frames) do
        if frame.scripts.OnEvent then frame:Fire("OnEvent", "ADDON_LOADED", "DinkleMinimapDock") end
    end
    SlashCmdList.DINKLEMINIMAPDOCK("show")
end
function scan() SlashCmdList.DINKLEMINIMAPDOCK("scan") end
function newQuestPin(id, parent)
    local pin = QuestieFramePool.Qframe:New(id, function() end)
    pin:SetParent(parent or Minimap)
    pin.miniMapIcon = true
    pin:Show()
    return pin
end
function countButtons()
    local count = 0
    for _, frame in ipairs(frames) do
        if frame.parent == DinkleMinimapDockPanel and frame.kind == "Button" then count = count + 1 end
    end
    return count
end
'''


def fixture(source):
    lua = LuaRuntime(unpack_returned_tuples=True)
    assert lua.eval("_VERSION") == "Lua 5.1"
    lua.execute(MOCK)
    questie = (CLIENT / "Questie-335/Modules/FramePool/QuestieFrame.lua").read_text(encoding="utf-8-sig")
    start = questie.index("function QuestieFramePool.Qframe:New(")
    factory = questie[start:questie.index("function _Qframe:OnLeave()")]
    lua.execute("local _Qframe = {OnClick=function()end, OnLeave=function()end, "
                "BaseOnShow=function()end, BaseOnHide=function()end}; " + factory)
    lua.execute(source)
    return lua


SCENE = r'''
pins = {}
for id = 1, 300 do pins[id] = newQuestPin(id) end
questieLauncher = launcher("LibDBIcon10_Questie")
libDBIcon.objects.Questie = questieLauncher
normalLauncher = launcher("CustomAddonButton")
protectedButton = launcher("SecureMinimapButton")
protectedButton.protected = true
blizzardButton = launcher("MinimapZoomIn")
initialize()
'''


def main():
    old = fixture((ROOT / "Original/Core.lua").read_text(encoding="utf-8-sig"))
    old.execute(SCENE)
    assert old.eval("countButtons()") == 302
    assert old.eval("pins[1]:GetParent() == DinkleMinimapDockPanel")
    source = (APP / "addon/DinkleMinimapDock/Core.lua").read_text(encoding="utf-8-sig")
    lua = fixture(source)
    lua.execute(SCENE)
    lua.execute(r'''
        assert(countButtons() == 2)
        assert(questieLauncher:GetParent() == DinkleMinimapDockPanel)
        assert(normalLauncher:GetParent() == DinkleMinimapDockPanel)
        questieLauncher:Fire("OnClick")
        assert(questieLauncher.clicks == 1)
        for _, pin in ipairs(pins) do
            assert(pin:GetParent() == Minimap)
            assert(pin:GetFrameStrata() == "FULLSCREEN")
            assert(pin:GetScript("OnClick") ~= nil)
        end
        local glow = pins[1].glow
        glow:SetParent(Minimap)
        glow:SetScript("OnClick", function() end)
        glow:Show()
        scan()
        assert(glow:GetParent() == Minimap and countButtons() == 2)
        assert(protectedButton:GetParent() == Minimap and blizzardButton:GetParent() == Minimap)
        for cycle = 1, 30 do
            for _, pin in ipairs(pins) do pin:Hide(); pin:Show(); pin.miniMapIcon = nil end
            scan()
            assert(countButtons() == 2)
        end
        late = launcher("LateQuestMarker")
        late:SetFrameStrata("FULLSCREEN")
        late:SetFrameLevel(77)
        scan()
        assert(late:GetParent() == DinkleMinimapDockPanel)
        late.frameId, late.BaseOnShow, late.miniMapIcon = 8001, function() end, false
        scan()
        assert(countButtons() == 2 and late:GetParent() == Minimap)
        assert(late:GetFrameStrata() == "FULLSCREEN" and late:GetFrameLevel() == 77)
        local point, parent, relative, x, y = late:GetPoint()
        assert(point == "CENTER" and parent == Minimap and x == 14 and y == -8)
        late:Fire("OnClick")
        assert(late.clicks == 1)
        registry = launcher("AnonymousMinimapIcon")
        scan()
        assert(registry:GetParent() == DinkleMinimapDockPanel)
        QuestieCompat.HBDPins.activeMinimapPins[registry] = {}
        scan()
        assert(countButtons() == 2 and registry:GetParent() == Minimap)
        QuestieCompat.HBDPins.activeMinimapPins[registry] = nil
        scan()
        assert(registry:GetParent() == DinkleMinimapDockPanel and #registry.hooks.OnShow == 1)
        QuestieCompat.HBDPins.worldmapPins[registry] = {}
        scan()
        assert(registry:GetParent() == Minimap and countButtons() == 2)
        group = CreateFrame("Frame", "QuestieFrameGroup", Minimap)
        groupedPin = newQuestPin(501, group)
        scan()
        assert(groupedPin:GetParent() == group and countButtons() == 2)
        questieLauncher:Hide()
        scan()
        assert(questieLauncher:IsShown() == false)
        questieLauncher:Show()
        QuestieCompat = nil
        scan()
        assert(normalLauncher:GetParent() == DinkleMinimapDockPanel)
        assert(questieLauncher:GetParent() == DinkleMinimapDockPanel)
        assert(pins[1]:GetParent() == Minimap)
        DinkleMinimapDockFrame.left, DinkleMinimapDockFrame.right = 1890, 1918
        DinkleMinimapDockFrame.top, DinkleMinimapDockFrame.bottom = 40, 12
        scan()
        assert(DinkleMinimapDockPanel:GetPoint() == "BOTTOMRIGHT")
        SlashCmdList.DINKLEMINIMAPDOCK("hide")
        assert(not DinkleMinimapDockPanel:IsShown())
        SlashCmdList.DINKLEMINIMAPDOCK("show")
        assert(DinkleMinimapDockPanel:IsShown())
    ''')
    result = dict(passed=True, lua="5.1", original_capture_reproduced=300, questie_pins_preserved=True,
                  questie_launcher_clickable=True, pooled_rescans=30, late_marker_restored=True,
                  registry_markers_excluded=True, hidden_launcher_respected=True, protected_controls_untouched=True,
                  edge_anchoring_preserved=True, questie_optional=True, gameplay_verified=False,
                  source_sha256=sha256(source.encode("utf-8")).hexdigest())
    (ROOT / "Tests.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
