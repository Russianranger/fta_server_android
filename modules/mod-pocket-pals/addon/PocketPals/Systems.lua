local ADDON_NAME, ns = ...

-- Client presentation metadata only. Item eligibility, item consumption, stat
-- bonuses, status rolls, and learned moves remain server-authoritative.
ns.GearSlots = {
    { token = "CHARM", name = "Charm", role = "Trinket imprint", icon = "Interface\\Icons\\INV_Jewelry_Talisman_07" },
    { token = "GUARD", name = "Guard", role = "Armor imprint", icon = "Interface\\Icons\\INV_Chest_Chain_05" },
    { token = "RELIC", name = "Relic", role = "Collar imprint", icon = "Interface\\Icons\\INV_Misc_Bandana_03" },
}

ns.GearSlotByToken = {}
for _, slot in ipairs(ns.GearSlots) do
    ns.GearSlotByToken[slot.token] = slot
end

ns.MajorStatuses = {
    burn = {
        name = "Burn", short = "BRN", color = { 1.00, 0.30, 0.12 },
        icon = "Interface\\Icons\\Spell_Fire_Fire",
        sound = "Sound\\Spells\\fireballimpacta.ogg",
    },
    poison = {
        name = "Poison", short = "PSN", color = { 0.52, 0.88, 0.20 },
        icon = "Interface\\Icons\\Spell_Nature_CorrosiveBreath",
        sound = "Sound\\Spells\\bestowdiseaseimpact.ogg",
    },
    paralysis = {
        name = "Paralysis", short = "PAR", color = { 1.00, 0.82, 0.16 },
        icon = "Interface\\Icons\\Spell_Nature_ChainLightning",
        sound = "Sound\\Spells\\lightningboltimpact.ogg",
    },
    sleep = {
        name = "Sleep", short = "SLP", color = { 0.72, 0.52, 1.00 },
        icon = "Interface\\Icons\\Spell_Nature_Sleep",
        sound = "Sound\\Spells\\sleepimpact.ogg",
    },
    freeze = {
        name = "Freeze", short = "FRZ", color = { 0.42, 0.84, 1.00 },
        icon = "Interface\\Icons\\Spell_Frost_FrostNova",
        sound = "Sound\\Spells\\icenuke_impact.ogg",
    },
}

function ns.GetMajorStatus(token)
    token = string.lower(tostring(token or "none"))
    return ns.MajorStatuses[token]
end

function ns.GetItemPresentation(itemEntry)
    itemEntry = tonumber(itemEntry) or 0
    if itemEntry <= 0 then
        return "Empty", "Interface\\Icons\\INV_Misc_QuestionMark"
    end
    local name, _, _, _, _, _, _, _, _, icon = GetItemInfo(itemEntry)
    return name or ("Item " .. itemEntry), icon or "Interface\\Icons\\INV_Misc_QuestionMark"
end

function ns.PlayPocketSound(path, fallback)
    local settings = ns.Controller and ns.Controller.GetSettings and ns.Controller:GetSettings()
    if settings and settings.sound == false then return end
    if path and type(PlaySoundFile) == "function" then
        -- The 3.3.5 client returns nil even after successfully starting a file,
        -- so pcall success is the only usable signal. These paths are verified
        -- against the shipped client listfile; falling through on nil would play
        -- both the file and the fallback kit on every event.
        local ok = pcall(PlaySoundFile, path)
        if ok then return end
    end
    if fallback and type(PlaySound) == "function" then pcall(PlaySound, fallback) end
end
