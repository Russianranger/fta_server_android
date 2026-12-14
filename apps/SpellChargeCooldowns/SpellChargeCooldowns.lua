--[[
SPELL CHARGE COOLDOWNS: ADDING MORE SPELLS

1. Add the FIRST rank's spell ID to acore_world.spell_charge_cooldowns.
   Example: give spell 12345 two charges using its normal DBC RecoveryTime:

   DELETE FROM `spell_charge_cooldowns` WHERE `spell` = 12345;
   INSERT INTO `spell_charge_cooldowns` (`spell`, `maxCharges`, `recoveryTimeMs`, `comment`)
   VALUES (12345, 2, 0, 'My charge spell');

2. Restart worldserver after changing definitions, then relog or /reload.
   The server sends ALL known ranks automatically. No Lua spell list to edit.
   Ranks share one pool, so downranking cannot grant additional charges.
3. maxCharges accepts 1..8. recoveryTimeMs = 0 uses the cast rank's RecoveryTime
   when present, otherwise CategoryRecoveryTime for a linked shared pool.
   A positive value overrides its existing personal/category bases, BEFORE the
   applicable cooldown modifiers, in milliseconds. For six-second Crusader Strike:

   UPDATE `spell_charge_cooldowns` SET `recoveryTimeMs` = 6000 WHERE `spell` = 35395;

   Each charge recovers independently from its cast time. The button shows
   the next charge to return. This does not change the spell's GCD.
4. Keep acore_characters.character_spell_charges. It stores live character state,
   NOT definitions; never add configuration rows there.

5. Shared-category pools use spell_charge_cooldown_links (spell, sharedSpell).
   sharedSpell is the FIRST rank of the main spell whose definition owns the
   pool. spell is the FIRST rank of another spell that will spend those charges.
   Existing rows for both spells can remain; maxCharges/recoveryTimeMs must
   match. Both buttons share one count and next timer, not two separate pools.

   Example: with the existing Aimed Shot (19434) and Multi-Shot (2643) rows both
   set to maxCharges=2 and recoveryTimeMs=0, link them without editing those rows:

   DELETE FROM `spell_charge_cooldown_links` WHERE `spell` = 2643;
   INSERT INTO `spell_charge_cooldown_links` (`spell`, `sharedSpell`, `comment`)
   VALUES (2643, 19434, 'Multi-Shot shares Aimed Shot charges');

   For another pool, replace these IDs with its two FIRST-rank IDs. The main
   spell must have a spell_charge_cooldowns row. A row for the linked spell is
   optional; if present, keep its capacity/recharge equal to the main row.
   To link more spells, point each directly to the same main spell, never to
   another link. Each member must share its spell family and cooldown category.
   Personal recovery is supported too: Aimed Shot's core-added personal cooldown
   supplies its recharge; Multi-Shot uses its category cooldown. Both default to
   10 seconds. Each cast's normal cooldown modifiers determine its return timer.
   Leave unrelated definitions and character_spell_charges unchanged.

6. Once the updated core and shared-pool SQL migration are installed, new valid
   spells/pools need only SQL changes and a worldserver restart, then relog or
   /reload. No new C++ build, Lua spell list or addon edit is needed per pool.

Only player spells are covered. Passive, channeled and cooldown-on-event spells
are rejected. Category cooldowns require explicit links within the same family
and category. Remove any old
dummy-spell/cooldown-reset workaround BEFORE configuring the same spell here;
for example, the old Blink scripts would otherwise refill Blink's new pool.
Use spell-specific live testing for talents/procs that modify or reset cooldowns.

Do not load the old CrusaderStrikeCharges addon alongside this addon.
Compatibility with its old server protocol is temporary until server deployment;
the full GCD repair and configurable definitions require the updated worldserver.
]]

local PREFIX = "SCC1"
local frame = CreateFrame("Frame")
local states, incoming, buttons, libraries = {}, nil, {}, {}
local serverReady, legacySeen = false, false
local nextQuery, nextScan, nextBoundary = 0, 0, math.huge
local retryInterval, elapsed, refreshNeeded = 2, 0, false
local refreshing = false
local gcdStart, gcdDuration, gcdEnabled = 0, 0, 1
local prefixes = {
    "ActionButton", "MultiBarBottomLeftButton", "MultiBarBottomRightButton",
    "MultiBarRightButton", "MultiBarLeftButton", "BonusActionButton",
}

local function Query()
    local now = GetTime()
    if now < nextQuery then return end
    nextQuery = now + retryInterval
    SendAddonMessage(PREFIX, "Q", "WHISPER", UnitName("player"))
    if not serverReady then
        if IsSpellKnown(35395) then
            SendAddonMessage("CSCHG1", "Q", "WHISPER", UnitName("player"))
        end
        retryInterval = math.min(retryInterval * 2, 30)
    end
end

local function SpellFromName(name)
    if type(name) == "number" then return name end
    if not name then return nil end
    local link = GetSpellLink(name)
    return link and tonumber(link:match("spell:(%d+)"))
end

local function ButtonSpell(button)
    if UnitHasVehicleUI and UnitHasVehicleUI("player") then return nil end
    if button.GetSpellId then
        local id = button:GetSpellId()
        if id then return SpellFromName(id) end
    end
    if button._state_type == "spell" then return SpellFromName(button._state_action) end
    if button._state_type and button._state_type ~= "action" then return nil end
    local slot = button._state_type == "action" and button._state_action
        or button.action or button:GetAttribute("action")
    if not slot then return nil end
    local kind, id, bookType, globalId = GetActionInfo(slot)
    if kind == "macro" then return SpellFromName(GetMacroSpell(id)) end
    if kind ~= "spell" then return nil end
    if globalId then return globalId end
    local link = GetSpellLink(id, bookType or BOOKTYPE_SPELL)
    return link and tonumber(link:match("spell:(%d+)"))
end

local function Display(spell, now)
    local state = spell and states[spell]
    if not state or not IsSpellKnown(spell) then return nil end
    local count, nextRecovery = state.count, nil
    for _, recovery in ipairs(state.recoveries) do
        if now >= recovery.finish then
            count = count + 1
        elseif not nextRecovery or recovery.finish < nextRecovery.finish then
            nextRecovery = recovery
        end
    end
    if nextRecovery then
        nextBoundary = math.min(nextBoundary, nextRecovery.finish)
        return count, nextRecovery.finish - nextRecovery.duration, nextRecovery.duration
    end
    return count, 0, 0
end

local function EffectiveCooldown(spell)
    local now = GetTime()
    local count, start, duration = Display(spell, now)
    if not count then return nil end
    local nativeStart, nativeDuration, nativeEnabled = GetSpellCooldown(61304)
    if nativeDuration and nativeDuration > 0 and nativeEnabled ~= 0 and nativeStart + nativeDuration > now then
        gcdStart, gcdDuration, gcdEnabled = nativeStart, nativeDuration, nativeEnabled
    end
    -- CLEAR_COOLDOWN followed by GCD restoration can briefly report no GCD.
    -- Keep the observed sweep through that gap, but never extend its deadline.
    if states[spell].usesGcd ~= false and gcdDuration > 0 and gcdStart + gcdDuration > now then
        nextBoundary = math.min(nextBoundary, gcdStart + gcdDuration)
        if count > 0 then return gcdStart, gcdDuration, gcdEnabled end
    end
    if duration > 0 then return start, duration, 1 end
    return GetSpellCooldown(spell)
end

-- LAB changes a button's metatable when paging between spells/items/macros.
-- Resolve the CURRENT prototype on each fallback, never a stale action method.
local function NativeMethod(button, method, ...)
    local meta = getmetatable(button)
    local prototype = meta and meta.__index
    local fn = type(prototype) == "table" and prototype[method]
    if fn then return fn(button, ...) end
end

local function InstallLibraryButton(button)
    if buttons[button] and buttons[button].library then return end
    local meta = getmetatable(button)
    if not meta or type(meta.__index) ~= "table" then return end
    buttons[button] = {library = true}
    refreshNeeded = true
    -- Supply the correct data BEFORE LAB draws. Repainting its cooldown in a
    -- post-callback made ElvUI alternate between native and charge timers.
    button.GetCooldown = function(self)
        local start, duration, enabled = EffectiveCooldown(ButtonSpell(self))
        if start ~= nil then return start, duration, enabled end
        return NativeMethod(self, "GetCooldown")
    end
    button.GetCount = function(self)
        local count = Display(ButtonSpell(self), GetTime())
        if count ~= nil then return count end
        return NativeMethod(self, "GetCount")
    end
    button.IsConsumableOrStackable = function(self)
        if Display(ButtonSpell(self), GetTime()) ~= nil then return true end
        return NativeMethod(self, "IsConsumableOrStackable")
    end
end

local function PaintStock(button)
    if not button or not buttons[button] or buttons[button].library then return end
    local spell = ButtonSpell(button)
    local count = Display(spell, GetTime())
    if count == nil then return end
    local name = button:GetName()
    local text = button.count or (name and _G[name .. "Count"])
    if text then text:SetText(tostring(count)); text:Show() end
    local cooldown = button.cooldown or (name and _G[name .. "Cooldown"])
    if cooldown then
        local start, duration, enabled = EffectiveCooldown(spell)
        CooldownFrame_SetTimer(cooldown, start, duration, enabled)
    end
end

local function ScanButtons()
    for _, prefix in ipairs(prefixes) do
        for i = 1, 12 do
            local button = _G[prefix .. i]
            if button and not buttons[button] then
                buttons[button] = {}
                refreshNeeded = true
            end
        end
    end
    if not LibStub then return end
    for _, name in ipairs({"LibActionButton-1.0", "LibActionButton-1.0-ElvUI"}) do
        local lib = LibStub(name, true)
        if lib and lib.GetAllButtons then
            for button in pairs(lib:GetAllButtons()) do InstallLibraryButton(button) end
            if not libraries[lib] then
                libraries[lib] = true
                lib.RegisterCallback(frame, "OnButtonCreated", function(_, button)
                    InstallLibraryButton(button)
                    refreshNeeded = true
                end)
            end
        end
    end
end

local function Refresh()
    if refreshing then return end
    refreshing, refreshNeeded, nextBoundary = true, false, math.huge
    for button, data in pairs(buttons) do
        local spell = ButtonSpell(button)
        local count = Display(spell, GetTime())
        if count ~= nil or data.active then
            if data.library then
                local start, duration, enabled = EffectiveCooldown(spell)
                if data.spell ~= spell or data.count ~= count or data.start ~= start
                    or data.duration ~= duration or data.enabled ~= enabled then
                    button:UpdateAction(true)
                    data.spell, data.count = spell, count
                    data.start, data.duration, data.enabled = start, duration, enabled
                end
            else
                ActionButton_Update(button)
                PaintStock(button)
            end
        end
        data.active = count ~= nil
    end
    -- Track off-bar recoveries too, so a later page always starts from fresh state.
    for spell in pairs(states) do Display(spell, GetTime()) end
    refreshing = false
end

local function ReadState(message)
    local spell, maximum, count, remaining, list = message:match("^S\t(%d+)\t(%d+)\t(%d+)\t(%d+)\t([%d,]+)$")
    spell, maximum, count, remaining = tonumber(spell), tonumber(maximum), tonumber(count), tonumber(remaining)
    if not spell or spell == 0 or maximum < 1 or maximum > 8 or count > maximum then return end
    if remaining > 691200000 then return end
    local durations = {}
    if count == maximum then
        if remaining ~= 0 or list ~= "0" then return end
    else
        for value in list:gmatch("[^,]+") do
            local duration = tonumber(value)
            if not duration or duration == 0 or duration > 86400000 then return end
            durations[#durations + 1] = duration / 1000
        end
        if #durations ~= maximum - count or remaining == 0 then return end
    end
    local target = incoming or states
    local recoveries, finish = {}, GetTime() + remaining / 1000
    for index, duration in ipairs(durations) do
        if index > 1 then finish = finish + duration end
        recoveries[index] = {finish = finish, duration = duration}
    end
    target[spell] = {max = maximum, count = count, recoveries = recoveries}
    if not incoming then refreshNeeded = true end
end

local function ReadIndependentState(message)
    local spell, maximum, count, usesGcd, list = message:match("^P\t(%d+)\t(%d+)\t(%d+)\t([01])\t([%d:,]+)$")
    spell, maximum, count = tonumber(spell), tonumber(maximum), tonumber(count)
    if not spell or spell == 0 or maximum < 1 or maximum > 8 or count > maximum then return end
    local recoveries, now = {}, GetTime()
    if count == maximum then
        if list ~= "0" then return end
    else
        if list:sub(1, 1) == "," or list:sub(-1) == "," or list:find(",,", 1, true) then return end
        for pair in list:gmatch("[^,]+") do
            local remaining, duration = pair:match("^(%d+):(%d+)$")
            remaining, duration = tonumber(remaining), tonumber(duration)
            if not remaining or remaining == 0 or remaining > 691200000
                or not duration or duration == 0 or duration > 86400000 then return end
            recoveries[#recoveries + 1] = {finish = now + remaining / 1000, duration = duration / 1000}
        end
        if #recoveries ~= maximum - count then return end
    end
    local target = incoming or states
    target[spell] = {max = maximum, count = count, recoveries = recoveries, usesGcd = usesGcd == "1"}
    if not incoming then refreshNeeded = true end
end

frame:RegisterEvent("PLAYER_ENTERING_WORLD")
frame:RegisterEvent("CHAT_MSG_ADDON")
frame:RegisterEvent("SPELLS_CHANGED")
frame:RegisterEvent("SPELL_UPDATE_COOLDOWN")
frame:RegisterEvent("ACTIONBAR_UPDATE_COOLDOWN")
frame:RegisterEvent("ACTIONBAR_SLOT_CHANGED")
frame:RegisterEvent("ACTIONBAR_PAGE_CHANGED")
frame:RegisterEvent("UPDATE_MACROS")
frame:RegisterEvent("ADDON_LOADED")
frame:RegisterEvent("UNIT_SPELLCAST_INTERRUPTED")
frame:RegisterEvent("UNIT_SPELLCAST_FAILED")
frame:SetScript("OnEvent", function(_, event, ...)
    if event == "CHAT_MSG_ADDON" then
        local prefix, message, channel, sender = ...
        if channel ~= "WHISPER" or (prefix ~= PREFIX and prefix ~= "CSCHG1") then return end
        if sender ~= UnitName("player") and sender ~= UnitName("player") .. "-" .. GetRealmName() then return end
        if prefix == PREFIX then
            serverReady, legacySeen, retryInterval = true, false, 2
            if message == "B" then incoming = {}
            elseif message == "E" then
                if incoming then states, incoming = incoming, nil end
                refreshNeeded = true
            elseif message:sub(1, 2) == "P\t" then ReadIndependentState(message)
            else ReadState(message) end
        elseif not serverReady then
            local count, remaining, duration, queued = message:match("^S\t(%d+)\t(%d+)\t(%d+)\t(%d+)$")
            if count then
                local list = count == "2" and "0" or (count == "0" and duration .. "," .. queued or duration)
                ReadState("S\t35395\t2\t" .. count .. "\t" .. remaining .. "\t" .. list)
                legacySeen = true
            end
        end
    else
        refreshNeeded = true
        if event == "PLAYER_ENTERING_WORLD" then
            states, incoming, serverReady, legacySeen = {}, nil, false, false
            gcdStart, gcdDuration, gcdEnabled = 0, 0, 1
            nextQuery, retryInterval, nextScan = 0, 2, 0
            Query()
        elseif (event == "UNIT_SPELLCAST_INTERRUPTED" or event == "UNIT_SPELLCAST_FAILED") and ... == "player" then
            gcdStart, gcdDuration, gcdEnabled = 0, 0, 1
        elseif event == "SPELLS_CHANGED" then
            Query()
        elseif event == "ADDON_LOADED" then nextScan = 0 end
    end
end)

frame:SetScript("OnUpdate", function(_, delta)
    elapsed = elapsed + delta
    if elapsed < 0.05 then return end
    elapsed = 0
    local now = GetTime()
    if now >= nextScan then
        ScanButtons()
        nextScan = now + 5
    end
    if now >= nextBoundary then
        refreshNeeded = true
        Query()
    end
    if refreshNeeded then Refresh() end
    if not serverReady or legacySeen then Query() end
end)

hooksecurefunc("ActionButton_UpdateCount", PaintStock)
hooksecurefunc("ActionButton_UpdateCooldown", PaintStock)
