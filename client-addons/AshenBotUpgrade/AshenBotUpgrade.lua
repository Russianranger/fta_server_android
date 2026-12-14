--[[
  Ashen Bot Upgrade - Client AddOn for WoW 3.3.5a
  Put this file beside AshenBotUpgrade.toc in:
    Interface\AddOns\AshenBotUpgrade\

  What it does:
    - Receives NPCBot snapshots from AshenBotUpgrade_Server.lua
    - Caches bot class/spec-role/current equipped item levels
    - Adds tooltip lines when a hovered item is an item-level upgrade for a cached bot

  Slash commands:
    /abu
    /abu on
    /abu off
    /abu debug
    /abu refresh       -- asks the server script and NPCBotPaperdoll bridge for fresh snapshots
    /abu showempty     -- toggle showing "No bot upgrade found"
    /abu delta 1       -- minimum ilvl gain required; default 1
    /abu bagmenu       -- toggle Shift+LeftClick bag item dropdown equip menu
    /abu bagmenuscale 1.15 -- size multiplier for that dropdown
    /abu bagmenureset -- clear saved dropdown position
]]

local ADDON_NAME = ... or "AshenBotUpgrade"
local PREFIX = "ABU"
local VERSION = "1.3.4"

local ABU = CreateFrame("Frame", "AshenBotUpgradeFrame")
_G.AshenBotUpgrade = ABU

AshenBotUpgradeDB = AshenBotUpgradeDB or {}
local DB = AshenBotUpgradeDB
if DB.enabled == nil then DB.enabled = true end
if DB.debug == nil then DB.debug = false end
if DB.showEmpty == nil then DB.showEmpty = false end
if DB.minDelta == nil then DB.minDelta = 1 end
if DB.maxLines == nil then DB.maxLines = 6 end
if DB.bagMenu == nil then DB.bagMenu = true end
if DB.bagMenuScale == nil then DB.bagMenuScale = 1.00 end
if DB.bagMenuFontSize == nil then DB.bagMenuFontSize = 13 end
if DB.bagMenuRowHeight == nil then DB.bagMenuRowHeight = 22 end
if DB.bagMenuMinWidth == nil then DB.bagMenuMinWidth = 345 end
if DB.minScoreDelta == nil then DB.minScoreDelta = 3 end

ABU.bots = {}
ABU.botOrder = {}
ABU.lastSync = 0
ABU.syncCount = 0
ABU.tooltipBusy = false
ABU.evalCache = {}
ABU.evalPending = {}
ABU.evalPendingKeys = {}
ABU.evalNextRequestId = 1

local CLASS_NAMES = {
  [1] = "Warrior",
  [2] = "Paladin",
  [3] = "Hunter",
  [4] = "Rogue",
  [5] = "Priest",
  [6] = "Death Knight",
  [7] = "Shaman",
  [8] = "Mage",
  [9] = "Warlock",
  [11] = "Druid",
  [12] = "Blademaster",
  [13] = "Sphynx",
  [14] = "Archmage",
  [15] = "Dreadlord",
  [16] = "Spellbreaker",
  [17] = "Dark Ranger",
  [18] = "Necromancer",
  [19] = "Sea Witch",
  [20] = "Crypt Lord",
}

local CLASS_TOKEN = {}
for id, name in pairs(CLASS_NAMES) do
  CLASS_TOKEN[id] = string.lower(name)
end
CLASS_TOKEN[6] = "death knight"

-- WoW class colors. Used for bot names in the tooltip.
local CLASS_HEX = {
  [1]  = "ffc79c6e", -- Warrior
  [2]  = "fff58cba", -- Paladin
  [3]  = "ffabd473", -- Hunter
  [4]  = "fffff569", -- Rogue
  [5]  = "ffffffff", -- Priest
  [6]  = "ffc41f3b", -- Death Knight
  [7]  = "ff0070de", -- Shaman
  [8]  = "ff69ccf0", -- Mage
  [9]  = "ff9482c9", -- Warlock
  [11] = "ffff7d0a", -- Druid

  -- Custom NPCBot classes / fallback colors
  [12] = "ffffd100", -- Blademaster
  [13] = "ffb48ef7", -- Sphynx
  [14] = "ff69ccf0", -- Archmage
  [15] = "ff9482c9", -- Dreadlord
  [16] = "fff58cba", -- Spellbreaker
  [17] = "ffabd473", -- Dark Ranger
  [18] = "ff9482c9", -- Necromancer
  [19] = "ff0070de", -- Sea Witch
  [20] = "ffc79c6e", -- Crypt Lord
}

local CLASS_CAN_HEAL = {
  [2]=true, -- Paladin
  [5]=true, -- Priest
  [7]=true, -- Shaman
  [11]=true, -- Druid
}

local CLASS_CAN_TANK = {
  [1]=true, -- Warrior
  [2]=true, -- Paladin
  [6]=true, -- Death Knight
  [11]=true, -- Druid
  [20]=true, -- Crypt Lord custom fallback
}

local CLASS_DEFAULT_ROLE = {
  [1]="Melee", [2]="DPS", [3]="Ranged", [4]="Melee", [5]="Ranged",
  [6]="Melee", [7]="Ranged", [8]="Ranged", [9]="Ranged", [11]="DPS",
  [12]="Melee", [13]="Ranged", [14]="Ranged", [15]="Ranged", [16]="Melee",
  [17]="Ranged", [18]="Ranged", [19]="Ranged", [20]="Tank",
}

local function ColorText(hex, text)
  return "|c" .. tostring(hex or "ffffffff") .. tostring(text or "") .. "|r"
end

local function GetBotNameColored(bot)
  if not bot then return ColorText("ffffffff", "Bot") end
  local name = bot.name or ("Bot " .. tostring(bot.id or ""))
  return ColorText(CLASS_HEX[tonumber(bot.classId or 0)] or "ffffffff", name)
end

local function GetDefaultRoleForClass(classId)
  return CLASS_DEFAULT_ROLE[tonumber(classId or 0)] or "DPS"
end

local function CleanRoleLabelForClass(bot, label)
  bot = bot or {}
  local classId = tonumber(bot.classId or 0) or 0
  label = tostring(label or "")
  label = label:gsub("^Spec%s+%d+%s*", "")
  label = label:gsub("/+$", "")

  if label == "" then
    return GetDefaultRoleForClass(classId)
  end

  local lower = string.lower(label)
  if CLASS_NAMES[classId] and lower == string.lower(CLASS_NAMES[classId]) then
    return GetDefaultRoleForClass(classId)
  end

  -- Some NPCBot databases store capability/flag values instead of current role.
  -- If the server sends an impossible role, fix the display and the upgrade logic here.
  if string.find(lower, "heal", 1, true) and not CLASS_CAN_HEAL[classId] then
    return GetDefaultRoleForClass(classId)
  end

  if string.find(lower, "tank", 1, true) and not CLASS_CAN_TANK[classId] then
    return GetDefaultRoleForClass(classId)
  end

  return label
end

local function GetBotRoleLabel(bot)
  if not bot then return "Bot" end
  local spec = tostring(bot.spec or "")
  if spec ~= "" and spec ~= tostring(bot.className or "") then
    return CleanRoleLabelForClass(bot, spec)
  end
  if bot.roles and bot.roles ~= "" then
    return CleanRoleLabelForClass(bot, bot.roles)
  end
  return CleanRoleLabelForClass(bot, spec ~= "" and spec or bot.className or "Bot")
end

local function Print(msg)
  DEFAULT_CHAT_FRAME:AddMessage("|cff66ccffAshenBotUpgrade:|r " .. tostring(msg))
end

local function Debug(msg)
  if DB.debug then
    Print("|cffaaaaaa" .. tostring(msg) .. "|r")
  end
end

local function Split(str, sep)
  local out = {}
  if not str or str == "" then return out end
  sep = sep or "|"
  local pattern = "([^" .. sep .. "]*)" .. sep .. "?"
  local n = 0
  for part in string.gmatch(str, pattern) do
    if part == "" and n > 0 and string.sub(str, -1) ~= sep then break end
    n = n + 1
    out[n] = part
  end
  return out
end

local function Trim(s)
  if not s then return "" end
  return (s:gsub("^%s+", ""):gsub("%s+$", ""))
end

local function ToNum(v, default)
  v = tonumber(v)
  if v == nil then return default or 0 end
  return v
end

local function SafeLower(s)
  if not s then return "" end
  return string.lower(tostring(s))
end

local function GetItemIdFromLink(link)
  if not link then return nil end
  local id = string.match(link, "item:(%d+)")
  return tonumber(id)
end

local EQUIP_TO_SLOTS = {
  INVTYPE_HEAD = {"HEAD"},
  INVTYPE_NECK = {"NECK"},
  INVTYPE_SHOULDER = {"SHOULDER"},
  INVTYPE_BODY = {"SHIRT"},
  INVTYPE_CHEST = {"CHEST"},
  INVTYPE_ROBE = {"CHEST"},
  INVTYPE_WAIST = {"WAIST"},
  INVTYPE_LEGS = {"LEGS"},
  INVTYPE_FEET = {"FEET"},
  INVTYPE_WRIST = {"WRIST"},
  INVTYPE_HAND = {"HANDS"},
  INVTYPE_CLOAK = {"BACK"},
  INVTYPE_FINGER = {"FINGER1", "FINGER2"},
  INVTYPE_TRINKET = {"TRINKET1", "TRINKET2"},
  INVTYPE_WEAPON = {"MAINHAND", "OFFHAND"},
  INVTYPE_WEAPONMAINHAND = {"MAINHAND"},
  INVTYPE_WEAPONOFFHAND = {"OFFHAND"},
  INVTYPE_2HWEAPON = {"MAINHAND"},
  INVTYPE_HOLDABLE = {"OFFHAND"},
  INVTYPE_SHIELD = {"OFFHAND"},
  INVTYPE_RANGED = {"RANGED"},
  INVTYPE_RANGEDRIGHT = {"RANGED"},
  INVTYPE_THROWN = {"RANGED"},
  INVTYPE_RELIC = {"RANGED"},
}

local SLOT_LABEL = {
  HEAD = "Head", NECK = "Neck", SHOULDER = "Shoulder", SHIRT = "Shirt", CHEST = "Chest",
  WAIST = "Waist", LEGS = "Legs", FEET = "Feet", WRIST = "Wrist", HANDS = "Hands",
  BACK = "Back", FINGER1 = "Finger 1", FINGER2 = "Finger 2", TRINKET1 = "Trinket 1", TRINKET2 = "Trinket 2",
  MAINHAND = "Main Hand", OFFHAND = "Off Hand", RANGED = "Ranged",
}

-- Slot tokens understood by the NPCBotPaperdoll server bridge command:
-- .botdoll equip <botEntry> <slotToken> <bag> <slot>
local BOTDOLL_SLOT_TOKEN = {
  HEAD = "head",
  NECK = "neck",
  SHOULDER = "shoulders",
  SHIRT = "body",
  CHEST = "chest",
  WAIST = "waist",
  LEGS = "legs",
  FEET = "feet",
  WRIST = "wrist",
  HANDS = "hands",
  BACK = "back",
  FINGER1 = "finger1",
  FINGER2 = "finger2",
  TRINKET1 = "trinket1",
  TRINKET2 = "trinket2",
  MAINHAND = "mainhand",
  OFFHAND = "offhand",
  RANGED = "ranged",
}

local ARMOR_SLOT = {
  HEAD=true, SHOULDER=true, CHEST=true, WAIST=true, LEGS=true, FEET=true, WRIST=true, HANDS=true,
}

local CLASS_ARMOR = {
  [1] = "Plate",      -- Warrior
  [2] = "Plate",      -- Paladin
  [3] = "Mail",       -- Hunter
  [4] = "Leather",    -- Rogue
  [5] = "Cloth",      -- Priest
  [6] = "Plate",      -- Death Knight
  [7] = "Mail",       -- Shaman
  [8] = "Cloth",      -- Mage
  [9] = "Cloth",      -- Warlock
  [11] = "Leather",   -- Druid
  [12] = "Plate",     -- Blademaster, custom fallback
  [13] = "Plate",
  [14] = "Cloth",
  [15] = "Plate",
  [16] = "Plate",
  [17] = "Leather",
  [18] = "Cloth",
  [19] = "Cloth",
  [20] = "Plate",
}

local WEAPON_ALLOW = {
  [1]  = { ["Daggers"]=true, ["Fist Weapons"]=true, ["One-Handed Axes"]=true, ["One-Handed Maces"]=true, ["One-Handed Swords"]=true, ["Two-Handed Axes"]=true, ["Two-Handed Maces"]=true, ["Two-Handed Swords"]=true, ["Polearms"]=true, ["Staves"]=true, ["Shields"]=true, ["Bows"]=true, ["Crossbows"]=true, ["Guns"]=true, ["Thrown"]=true },
  [2]  = { ["Daggers"]=true, ["Fist Weapons"]=true, ["One-Handed Axes"]=true, ["One-Handed Maces"]=true, ["One-Handed Swords"]=true, ["Two-Handed Axes"]=true, ["Two-Handed Maces"]=true, ["Two-Handed Swords"]=true, ["Polearms"]=true, ["Staves"]=true, ["Shields"]=true },
  [3]  = { ["Daggers"]=true, ["Fist Weapons"]=true, ["One-Handed Axes"]=true, ["One-Handed Maces"]=true, ["One-Handed Swords"]=true, ["Two-Handed Axes"]=true, ["Two-Handed Maces"]=true, ["Two-Handed Swords"]=true, ["Polearms"]=true, ["Staves"]=true, ["Bows"]=true, ["Crossbows"]=true, ["Guns"]=true },
  [4]  = { ["Daggers"]=true, ["Fist Weapons"]=true, ["One-Handed Axes"]=true, ["One-Handed Maces"]=true, ["One-Handed Swords"]=true, ["Two-Handed Axes"]=true, ["Two-Handed Maces"]=true, ["Two-Handed Swords"]=true, ["Polearms"]=true, ["Staves"]=true, ["Bows"]=true, ["Crossbows"]=true, ["Guns"]=true, ["Thrown"]=true },
  [5]  = { ["Daggers"]=true, ["Fist Weapons"]=true, ["One-Handed Axes"]=true, ["One-Handed Maces"]=true, ["One-Handed Swords"]=true, ["Staves"]=true, ["Wands"]=true, ["Held In Off-hand"]=true },
  [6]  = { ["Daggers"]=true, ["Fist Weapons"]=true, ["One-Handed Axes"]=true, ["One-Handed Maces"]=true, ["One-Handed Swords"]=true, ["Two-Handed Axes"]=true, ["Two-Handed Maces"]=true, ["Two-Handed Swords"]=true, ["Polearms"]=true, ["Staves"]=true },
  [7]  = { ["Daggers"]=true, ["Fist Weapons"]=true, ["One-Handed Axes"]=true, ["One-Handed Maces"]=true, ["One-Handed Swords"]=true, ["Two-Handed Axes"]=true, ["Two-Handed Maces"]=true, ["Two-Handed Swords"]=true, ["Polearms"]=true, ["Staves"]=true, ["Shields"]=true, ["Held In Off-hand"]=true },
  [8]  = { ["Daggers"]=true, ["Fist Weapons"]=true, ["One-Handed Axes"]=true, ["One-Handed Maces"]=true, ["One-Handed Swords"]=true, ["Staves"]=true, ["Wands"]=true, ["Held In Off-hand"]=true },
  [9]  = { ["Daggers"]=true, ["Fist Weapons"]=true, ["One-Handed Axes"]=true, ["One-Handed Maces"]=true, ["One-Handed Swords"]=true, ["Staves"]=true, ["Wands"]=true, ["Held In Off-hand"]=true },
  [11] = { ["Daggers"]=true, ["Fist Weapons"]=true, ["One-Handed Axes"]=true, ["One-Handed Maces"]=true, ["One-Handed Swords"]=true, ["Two-Handed Maces"]=true, ["Polearms"]=true, ["Staves"]=true, ["Held In Off-hand"]=true },
  [12] = { ["Two-Handed Axes"]=true, ["Two-Handed Swords"]=true, ["Polearms"]=true },
  [13] = { ["Wands"]=true },
  [14] = { ["Staves"]=true },
  [15] = { ["Daggers"]=true, ["Fist Weapons"]=true, ["One-Handed Axes"]=true, ["One-Handed Maces"]=true, ["One-Handed Swords"]=true, ["Two-Handed Axes"]=true, ["Two-Handed Maces"]=true, ["Two-Handed Swords"]=true, ["Polearms"]=true, ["Staves"]=true },
  [16] = { ["Daggers"]=true, ["Fist Weapons"]=true, ["One-Handed Axes"]=true, ["One-Handed Maces"]=true, ["One-Handed Swords"]=true },
  [17] = { ["Daggers"]=true, ["One-Handed Swords"]=true, ["Bows"]=true },
  [18] = { ["Staves"]=true },
  [19] = { ["Daggers"]=true, ["Bows"]=true },
  [20] = { ["Daggers"]=true, ["Fist Weapons"]=true, ["One-Handed Axes"]=true, ["One-Handed Maces"]=true, ["One-Handed Swords"]=true, ["Two-Handed Axes"]=true, ["Two-Handed Maces"]=true, ["Two-Handed Swords"]=true, ["Polearms"]=true, ["Staves"]=true },
}

local EQUIPMENT_CLASS_ID = {
  [12] = 1,  -- Blademaster -> Warrior
  [13] = 2,  -- Sphynx -> Paladin
  [14] = 8,  -- Archmage -> Mage
  [15] = 2,  -- Dreadlord -> Paladin
  [16] = 2,  -- Spellbreaker -> Paladin
  [17] = 3,  -- Dark Ranger -> Hunter
  [18] = 2,  -- Necromancer -> Paladin
  [19] = 8,  -- Sea Witch -> Mage
  [20] = 1,  -- Crypt Lord -> Warrior
}

local ARMOR_ALLOW = {
  [1]  = { ["Cloth"]=true, ["Leather"]=true, ["Mail"]=true, ["Plate"]=true },
  [2]  = { ["Cloth"]=true, ["Leather"]=true, ["Mail"]=true, ["Plate"]=true },
  [3]  = { ["Cloth"]=true, ["Leather"]=true, ["Mail"]=true },
  [4]  = { ["Cloth"]=true, ["Leather"]=true },
  [5]  = { ["Cloth"]=true },
  [6]  = { ["Cloth"]=true, ["Leather"]=true, ["Mail"]=true, ["Plate"]=true },
  [7]  = { ["Cloth"]=true, ["Leather"]=true, ["Mail"]=true },
  [8]  = { ["Cloth"]=true },
  [9]  = { ["Cloth"]=true },
  [11] = { ["Cloth"]=true, ["Leather"]=true },
  [17] = { ["Leather"]=true, ["Cloth"]=true },
}

local ARMOR_RANK = { ["Cloth"]=1, ["Leather"]=2, ["Mail"]=3, ["Plate"]=4 }

local function GetBotEquipmentClassId(bot)
  local classId = tonumber(bot and bot.classId or 0) or 0
  return EQUIPMENT_CLASS_ID[classId] or classId
end

local function IsHunterLikeBot(bot)
  return GetBotEquipmentClassId(bot) == 3
end

local function RoleMaskHas(mask, flag)
  mask = tonumber(mask or 0) or 0
  flag = tonumber(flag or 0) or 0
  if flag <= 0 then return false end
  return math.floor(mask / flag) % 2 >= 1
end

local function RoleTextFromMask(mask)
  mask = tonumber(mask or 0) or 0
  local t = {}
  if RoleMaskHas(mask, 1) or RoleMaskHas(mask, 2) then table.insert(t, "Tank") end
  if RoleMaskHas(mask, 4) then table.insert(t, "DPS") end
  if RoleMaskHas(mask, 8) then table.insert(t, "Heal") end
  if RoleMaskHas(mask, 16) then table.insert(t, "Ranged") end
  return table.concat(t, "/")
end

local function GetBotRoleMask(bot)
  return tonumber(bot and (bot.paperdollRoleMask or bot.serverRoleMask or bot.roleMask) or 0) or 0
end

local function GetRoleKindFromMask(mask)
  mask = tonumber(mask or 0) or 0
  if mask <= 0 then return nil end
  if RoleMaskHas(mask, 1) or RoleMaskHas(mask, 2) then return "tank" end
  if RoleMaskHas(mask, 8) then return "heal" end
  if RoleMaskHas(mask, 16) then return "ranged" end
  if RoleMaskHas(mask, 4) then return "dps" end
  return nil
end

local function GetRoleKind(bot)
  bot = bot or {}
  local maskRole = GetRoleKindFromMask(GetBotRoleMask(bot))
  if maskRole then return maskRole end

  local label = SafeLower(GetBotRoleLabel(bot))
  if string.find(label, "tank", 1, true) then return "tank" end
  if string.find(label, "heal", 1, true) then return "heal" end
  if string.find(label, "melee", 1, true) then return "melee" end
  if IsHunterLikeBot(bot) or CLASS_DEFAULT_ROLE[tonumber(bot.classId or 0)] == "Ranged" or string.find(label, "ranged", 1, true) then return "ranged" end
  return "dps"
end

local scanTip = CreateFrame("GameTooltip", "AshenBotUpgradeScanTooltip", nil, "GameTooltipTemplate")
scanTip:SetOwner(UIParent, "ANCHOR_NONE")

local function ScanItemTooltip(link)
  local data = {
    text = "",
    classLimited = nil,
    hasStr=false, hasAgi=false, hasInt=false, hasSpi=false, hasSta=false,
    hasDefense=false, hasDodge=false, hasParry=false, hasBlock=false, hasExpertise=false,
    hasSpell=false, hasHealing=false, hasAP=false, hasRangedAP=false,
    hasHit=false, hasCrit=false, hasHaste=false, hasArp=false, hasMp5=false,
    socketCount=0, metaSocketCount=0, setBonusCount=0, hasItemEffect=false,
    stats={},
    baseArmor=0, weaponMin=0, weaponMax=0, weaponSpeed=0, weaponDps=0,
  }

  local function cleanNumber(value)
    if not value then return 0 end
    return tonumber((tostring(value):gsub(",", ""))) or 0
  end

  local function addScannedStat(key, value)
    value = cleanNumber(value)
    if value <= 0 then return end
    data.stats[key] = (tonumber(data.stats[key] or 0) or 0) + value
  end

  local function scanNumericStats(line)
    line = SafeLower(line or "")
    if line == "" then return end

    local function grab(pattern, key)
      for value in string.gmatch(line, pattern) do
        addScannedStat(key, value)
      end
    end

    grab("%+([%d,]+)%s+strength", "str")
    grab("%+([%d,]+)%s+agility", "agi")
    grab("%+([%d,]+)%s+stamina", "sta")
    grab("%+([%d,]+)%s+intellect", "int")
    grab("%+([%d,]+)%s+spirit", "spi")
    grab("%+([%d,]+)%s+spell power", "spell")
    grab("%+([%d,]+)%s+healing", "healing")
    grab("%+([%d,]+)%s+hit rating", "hit")
    grab("%+([%d,]+)%s+critical strike rating", "crit")
    grab("%+([%d,]+)%s+crit rating", "crit")
    grab("%+([%d,]+)%s+haste rating", "haste")
    grab("%+([%d,]+)%s+armor penetration rating", "arp")
    grab("%+([%d,]+)%s+expertise rating", "expertise")
    grab("%+([%d,]+)%s+defense rating", "defense")
    grab("%+([%d,]+)%s+dodge rating", "dodge")
    grab("%+([%d,]+)%s+parry rating", "parry")
    grab("%+([%d,]+)%s+block rating", "block")
    grab("%+([%d,]+)%s+block value", "blockValue")
    grab("%+([%d,]+)%s+mana every 5 seconds", "mp5")
    grab("%+([%d,]+)%s+mana per 5", "mp5")

    local spell = line:match("increases damage done by magical spells and effects by up to%s+([%d,]+)")
        or line:match("increases damage and healing done by magical spells and effects by up to%s+([%d,]+)")
    if spell then addScannedStat("spell", spell) end

    local healing = line:match("increases healing done by magical spells and effects by up to%s+([%d,]+)")
        or line:match("increases healing done by up to%s+([%d,]+)")
    if healing then addScannedStat("healing", healing) end

    local mp5 = line:match("restores%s+([%d,]+)%s+mana per 5")
        or line:match("restores%s+([%d,]+)%s+mana every 5")
    if mp5 then addScannedStat("mp5", mp5) end

    local expertise = line:match("increases your expertise rating by%s+([%d,]+)")
    if expertise then addScannedStat("expertise", expertise) end
  end

  if not link then return data end
  scanTip:ClearLines()
  scanTip:SetHyperlink(link)

  local all = {}
  for i = 1, scanTip:NumLines() do
    local left = _G["AshenBotUpgradeScanTooltipTextLeft" .. i]
    local right = _G["AshenBotUpgradeScanTooltipTextRight" .. i]
    local lt = left and left:GetText() or ""
    local rt = right and right:GetText() or ""
    if lt ~= "" then table.insert(all, lt) end
    if rt ~= "" then table.insert(all, rt) end

    local l = SafeLower(lt)
    local both = SafeLower(tostring(lt or "") .. " " .. tostring(rt or ""))
    scanNumericStats(lt)
    scanNumericStats(rt)
    if string.find(l, "^equip:") or string.find(l, "^use:") then
      data.hasItemEffect = true
    end
    if string.find(l, "%(%d+%)%s*set:") or string.find(l, "^set:") then
      data.setBonusCount = (data.setBonusCount or 0) + 1
    end
    if string.find(l, "^classes:%s*") then
      data.classLimited = l
    end

    if string.find(l, "socket", 1, true) and not string.find(l, "socket bonus", 1, true) then
      if string.find(l, "meta socket", 1, true) then
        data.metaSocketCount = (data.metaSocketCount or 0) + 1
      elseif string.find(l, "red socket", 1, true)
          or string.find(l, "yellow socket", 1, true)
          or string.find(l, "blue socket", 1, true)
          or string.find(l, "prismatic socket", 1, true) then
        data.socketCount = (data.socketCount or 0) + 1
      end
    end

    -- Base armor is not reliably exposed by GetItemStats on 3.3.5 clients,
    -- but shield armor and bear/tank armor decisions need it. Keep this strict
    -- so we do not confuse proc text with the actual armor line.
    local armor = tostring(lt or ""):match("^%s*([%d,]+)%s+[Aa]rmor%s*$")
    if armor then
      data.baseArmor = math.max(data.baseArmor or 0, cleanNumber(armor))
    end

    local minDamage, maxDamage = both:match("([%d,]+)%s*%-%s*([%d,]+)%s+damage")
    if not minDamage then
      minDamage, maxDamage = both:match("([%d,]+)%s+to%s+([%d,]+)%s+damage")
    end
    if minDamage and maxDamage then
      data.weaponMin = math.max(data.weaponMin or 0, cleanNumber(minDamage))
      data.weaponMax = math.max(data.weaponMax or 0, cleanNumber(maxDamage))
    else
      local singleDamage = both:match("([%d,]+)%s+damage")
      if singleDamage and not string.find(both, "spell", 1, true) then
        local value = cleanNumber(singleDamage)
        data.weaponMin = math.max(data.weaponMin or 0, value)
        data.weaponMax = math.max(data.weaponMax or 0, value)
      end
    end

    local speed = both:match("speed%s*([%d%.]+)")
    if speed then
      data.weaponSpeed = tonumber(speed) or data.weaponSpeed or 0
    end
  end

  if (data.weaponMin or 0) > 0 and (data.weaponMax or 0) > 0 and (data.weaponSpeed or 0) > 0 then
    data.weaponDps = ((data.weaponMin + data.weaponMax) / 2) / data.weaponSpeed
  end

  local text = SafeLower(table.concat(all, "\n"))
  data.text = text

  data.hasStr = string.find(text, "strength") ~= nil
  data.hasAgi = string.find(text, "agility") ~= nil
  data.hasInt = string.find(text, "intellect") ~= nil
  data.hasSpi = string.find(text, "spirit") ~= nil
  data.hasSta = string.find(text, "stamina") ~= nil
  data.hasDefense = string.find(text, "defense") ~= nil
  data.hasDodge = string.find(text, "dodge") ~= nil
  data.hasParry = string.find(text, "parry") ~= nil
  -- A shield's plain "Block" line is base shield block, not a tank stat. Only
  -- treat explicit rating/value bonuses as tank block stats.
  data.hasBlock = string.find(text, "block rating") ~= nil
      or string.find(text, "block value") ~= nil
      or string.find(text, "shield block") ~= nil
  data.hasSpell = string.find(text, "spell power") ~= nil
      or string.find(text, "spell damage") ~= nil
      or string.find(text, "damage and healing done by magical spells") ~= nil
      or string.find(text, "healing and damage done by magical spells") ~= nil
      or string.find(text, "damage done by magical spells") ~= nil
  data.hasHealing = string.find(text, "healing") ~= nil

  -- Important: "ranged attack power" contains the words "attack power".
  -- Strip that phrase before detecting regular melee/physical AP, or rogues/warriors
  -- can accidentally accept hunter-only ranged AP pieces.
  data.hasRangedAP = string.find(text, "ranged attack power") ~= nil
  local meleeApText = text:gsub("ranged attack power", "")
  data.hasAP = string.find(meleeApText, "attack power") ~= nil

  data.hasHit = string.find(text, "hit rating") ~= nil
  data.hasCrit = string.find(text, "critical strike") ~= nil or string.find(text, "crit rating") ~= nil
  data.hasHaste = string.find(text, "haste") ~= nil
  data.hasArp = string.find(text, "armor penetration") ~= nil
  data.hasExpertise = string.find(text, "expertise") ~= nil
  data.hasMp5 = string.find(text, "mana per 5") ~= nil or string.find(text, "mp5") ~= nil

  return data
end


-- -----------------------------------------------------------------------------
-- Smarter class/spec scoring
-- -----------------------------------------------------------------------------
-- The server snapshot gives us compact class/role/ilvl data, but NPCBotPaperdoll
-- often has the better live identity cache because the C++ bridge asks the bot AI
-- for real class/spec tokens. Prefer that cache when it is available, then fall
-- back to the ABU snapshot.

local CLASS_ID_TO_TOKEN = {
  [1] = "WARRIOR", [2] = "PALADIN", [3] = "HUNTER", [4] = "ROGUE", [5] = "PRIEST",
  [6] = "DEATHKNIGHT", [7] = "SHAMAN", [8] = "MAGE", [9] = "WARLOCK", [11] = "DRUID",
  [12] = "BM", [13] = "SPHYNX", [14] = "ARCHMAGE", [15] = "DREADLORD", [16] = "SPELLBREAKER",
  [17] = "DARK_RANGER", [18] = "NECROMANCER", [19] = "SEA_WITCH", [20] = "CRYPT_LORD",
}

local CLASS_TOKEN_TO_ID = {}
for id, token in pairs(CLASS_ID_TO_TOKEN) do
  CLASS_TOKEN_TO_ID[token] = id
end
CLASS_TOKEN_TO_ID.DEATH_KNIGHT = 6
CLASS_TOKEN_TO_ID.BLADEMASTER = 12
CLASS_TOKEN_TO_ID.BLADE_MASTER = 12

local SPEC_TOKEN_ALIAS = {
  BEAST_MASTERY = "BEASTMASTERY",
  MARKS = "MARKSMANSHIP",
  MM = "MARKSMANSHIP",
  ASSASSIN = "ASSASSINATION",
  DISC = "DISCIPLINE",
  RET = "RETRIBUTION",
  RESTO = "RESTORATION",
  AFF = "AFFLICTION",
  AFFLI = "AFFLICTION",
  DEMO = "DEMONOLOGY",
  DESTRO = "DESTRUCTION",
  ASSASINATION = "ASSASSINATION",
}

local SPEC_DISPLAY = {
  ARMS="Arms", FURY="Fury", PROTECTION="Protection", HOLY="Holy", RETRIBUTION="Retribution",
  BEASTMASTERY="Beast Mastery", MARKSMANSHIP="Marksmanship", SURVIVAL="Survival",
  ASSASSINATION="Assassination", COMBAT="Combat", SUBTLETY="Subtlety",
  DISCIPLINE="Discipline", SHADOW="Shadow", BLOOD="Blood", FROST="Frost", UNHOLY="Unholy",
  ELEMENTAL="Elemental", ENHANCEMENT="Enhancement", RESTORATION="Restoration",
  ARCANE="Arcane", FIRE="Fire", AFFLICTION="Affliction", DEMONOLOGY="Demonology", DESTRUCTION="Destruction",
  BALANCE="Balance", FERAL="Feral",
}

local function NormalizeProfileToken(value)
  if not value or value == "" then return nil end
  value = tostring(value):gsub("^%s+", ""):gsub("%s+$", "")
  value = value:gsub("%s+", "_"):gsub("%-", "_"):upper()
  return SPEC_TOKEN_ALIAS[value] or value
end

local function GetPlayerPaperdollDB()
  local root = _G.NPCBotPaperdollDB
  if type(root) ~= "table" then return nil end
  local named = root[UnitName("player")]
  if type(named) == "table" then return named end
  return nil
end

local function EnrichBotFromPaperdoll(bot)
  if not bot then return bot end
  local pdb = GetPlayerPaperdollDB()
  local pbots = pdb and pdb.bots
  if type(pbots) ~= "table" then return bot end

  local botId = tostring(bot.id or bot.entry or "")
  local botName = bot.name and tostring(bot.name) or nil
  local found = nil

  for _, pbot in pairs(pbots) do
    if type(pbot) == "table" then
      if botId ~= "" and tostring(pbot.entry or "") == botId then
        found = pbot
        break
      end
      if botName and pbot.name and tostring(pbot.name) == botName then
        found = pbot
      end
    end
  end

  if not found then return bot end

  if found.classToken and found.classToken ~= "" then
    bot.classToken = NormalizeProfileToken(found.classToken)
    if CLASS_TOKEN_TO_ID[bot.classToken] then
      bot.classId = CLASS_TOKEN_TO_ID[bot.classToken]
      bot.className = CLASS_NAMES[bot.classId] or bot.className
    end
  end

  if found.specToken and found.specToken ~= "" then
    bot.specToken = NormalizeProfileToken(found.specToken)
    local specName = SPEC_DISPLAY[bot.specToken] or found.specToken
    local className = bot.className or CLASS_NAMES[tonumber(bot.classId or 0)] or found.classToken or "Bot"
    bot.spec = specName .. " " .. className
  end

  if found.name and found.name ~= "" then
    bot.name = found.name
  end

  bot.paperdollLinked = true
  return bot
end

local function EnrichAllBotsFromPaperdoll()
  for _, botId in ipairs(ABU.botOrder or {}) do
    EnrichBotFromPaperdoll(ABU.bots[botId])
  end
end

local function GetBotClassToken(bot)
  EnrichBotFromPaperdoll(bot)
  if bot and bot.classToken then return NormalizeProfileToken(bot.classToken) end
  return CLASS_ID_TO_TOKEN[tonumber(bot and bot.classId or 0)] or "UNKNOWN"
end

local function GuessSpecFromLabel(bot)
  local label = SafeLower((bot and bot.spec) or "")
  if string.find(label, "arms", 1, true) then return "ARMS" end
  if string.find(label, "fury", 1, true) then return "FURY" end
  if string.find(label, "protection", 1, true) or string.find(label, "prot", 1, true) then return "PROTECTION" end
  if string.find(label, "unholy", 1, true) then return "UNHOLY" end
  if string.find(label, "holy", 1, true) then return "HOLY" end
  if string.find(label, "retribution", 1, true) or string.find(label, "ret", 1, true) then return "RETRIBUTION" end
  if string.find(label, "beast", 1, true) then return "BEASTMASTERY" end
  if string.find(label, "marks", 1, true) then return "MARKSMANSHIP" end
  if string.find(label, "survival", 1, true) then return "SURVIVAL" end
  if string.find(label, "assass", 1, true) then return "ASSASSINATION" end
  if string.find(label, "combat", 1, true) then return "COMBAT" end
  if string.find(label, "subtle", 1, true) then return "SUBTLETY" end
  if string.find(label, "discipline", 1, true) or string.find(label, "disc", 1, true) then return "DISCIPLINE" end
  if string.find(label, "shadow", 1, true) then return "SHADOW" end
  if string.find(label, "blood", 1, true) then return "BLOOD" end
  if string.find(label, "frost", 1, true) then return "FROST" end
  if string.find(label, "elemental", 1, true) then return "ELEMENTAL" end
  if string.find(label, "enhancement", 1, true) or string.find(label, "enh", 1, true) then return "ENHANCEMENT" end
  if string.find(label, "restoration", 1, true) or string.find(label, "resto", 1, true) then return "RESTORATION" end
  if string.find(label, "arcane", 1, true) then return "ARCANE" end
  if string.find(label, "fire", 1, true) then return "FIRE" end
  if string.find(label, "affliction", 1, true) or string.find(label, "aff", 1, true) then return "AFFLICTION" end
  if string.find(label, "demonology", 1, true) or string.find(label, "demo", 1, true) then return "DEMONOLOGY" end
  if string.find(label, "destruction", 1, true) or string.find(label, "destro", 1, true) then return "DESTRUCTION" end
  if string.find(label, "balance", 1, true) then return "BALANCE" end
  if string.find(label, "feral", 1, true) then return "FERAL" end
  return nil
end

local function GetBotSpecToken(bot)
  EnrichBotFromPaperdoll(bot)
  if bot and bot.specToken then return NormalizeProfileToken(bot.specToken) end
  return GuessSpecFromLabel(bot) or "DEFAULT"
end

local function IsTankBot(bot)
  local label = SafeLower(GetBotRoleLabel(bot))
  if string.find(label, "tank", 1, true) then return true end
  local classToken = GetBotClassToken(bot)
  local spec = GetBotSpecToken(bot)
  return spec == "PROTECTION" or classToken == "CRYPT_LORD"
end

local function GetBotProfileLabel(bot)
  local className = bot and (bot.className or CLASS_NAMES[tonumber(bot.classId or 0)]) or "Bot"
  local spec = GetBotSpecToken(bot)
  local specName = SPEC_DISPLAY[spec]
  if specName then return specName .. " " .. tostring(className or "Bot") end
  return tostring(className or "Bot")
end

local function MakeProfile(kind, weights, reject, note, options)
  local profile = { kind = kind, weights = weights or {}, reject = reject or {}, note = note }
  if options then
    for key, value in pairs(options) do
      profile[key] = value
    end
  end
  return profile
end

local TANK_PROFILE = MakeProfile("tank", {
  sta=1.15, defense=1.00, dodge=0.85, parry=0.75, block=0.35, blockValue=0.22,
  armor=0.075, shieldArmor=0.070, str=0.18, agi=0.12, hit=0.12, expertise=0.20, crit=0.05, haste=0.03,
  weaponDpsMH=0.10, gearScore=0.010, ilvl=0.004,
}, { caster=true, healer=true }, "tank: survival first; shield armor matters", { hitCap=8, expertiseCap=26, expertiseHardCap=56, expertisePostCapFactor=0.25, defenseCap=540, defensePostCapFactor=0.25 })

local BEAR_PROFILE = MakeProfile("bear", {
  sta=1.15, agi=0.92, armor=0.145, dodge=0.82, defense=0.18, str=0.22, hit=0.14, expertise=0.34, crit=0.16, haste=0.08, ap=0.10,
  gearScore=0.009, ilvl=0.003,
}, { caster=true, healer=true, block=true, parry=true }, "bear: armor/stam/agi; weapon DPS is not the prize", { hitCap=8, expertiseCap=26 })

local HEAL_PROFILE = MakeProfile("healer", {
  healing=1.00, spell=0.82, int=0.60, spi=0.55, mp5=0.70, haste=0.50, crit=0.35, sta=0.04,
  gearScore=0.008, ilvl=0.003,
}, { physical=true, tank=true, hit=true, arp=true }, "healer throughput")

local HOLY_PAL_PROFILE = MakeProfile("healer", {
  spell=0.72, healing=0.78, int=1.00, crit=0.46, haste=0.70, mp5=0.66, spi=0.04, sta=0.03,
  gearScore=0.008, ilvl=0.003,
}, { physical=true, tank=true, hit=true, arp=true }, "holy paladin: int/crit/mp5; spirit is weak")

local RESTO_DRUID_PROFILE = MakeProfile("healer", {
  spell=0.88, healing=0.95, spi=0.88, int=0.55, haste=0.58, crit=0.25, mp5=0.30, sta=0.03,
  gearScore=0.008, ilvl=0.003,
}, { physical=true, tank=true, hit=true, arp=true }, "resto druid: spirit is strong")

local PRIEST_HEAL_PROFILE = MakeProfile("healer", {
  spell=0.86, healing=0.95, spi=0.82, int=0.58, haste=0.52, crit=0.34, mp5=0.42, sta=0.03,
  gearScore=0.008, ilvl=0.003,
}, { physical=true, tank=true, hit=true, arp=true }, "priest healer: spirit matters")

local SHAMAN_HEAL_PROFILE = MakeProfile("healer", {
  spell=0.96, healing=1.00, int=0.62, haste=0.76, mp5=0.74, crit=0.48, spi=0.04, sta=0.03,
  shieldArmor=0.010, gearScore=0.008, ilvl=0.003,
}, { physical=true, tank=true, hit=true, arp=true }, "resto shaman: int/mp5/haste/crit")

local CASTER_PROFILE = MakeProfile("caster", {
  spell=1.00, hit=0.92, haste=0.62, crit=0.42, int=0.25, spi=0.10, mp5=0.02, sta=0.02,
  gearScore=0.008, ilvl=0.003,
}, { physical=true, tank=true, arp=true }, "caster DPS", { hitCap=17 })

local FIRE_MAGE_PROFILE = MakeProfile("caster", {
  spell=1.00, hit=0.92, haste=0.62, crit=0.58, int=0.25, spi=0.32, sta=0.02,
  gearScore=0.008, ilvl=0.003,
}, { physical=true, tank=true, arp=true }, "fire mage: spirit helps via Molten Armor", { hitCap=17 })

local ARCANE_MAGE_PROFILE = MakeProfile("caster", {
  spell=1.00, hit=0.90, haste=0.64, crit=0.36, int=0.45, spi=0.20, sta=0.02,
  gearScore=0.008, ilvl=0.003,
}, { physical=true, tank=true, arp=true }, "arcane mage: intellect is better than usual", { hitCap=17 })

local SHADOW_PROFILE = MakeProfile("caster", {
  spell=1.00, hit=0.92, haste=0.58, spi=0.58, crit=0.30, int=0.26, sta=0.02,
  gearScore=0.008, ilvl=0.003,
}, { physical=true, tank=true, arp=true }, "shadow: spirit has real value", { hitCap=17 })

local BALANCE_PROFILE = MakeProfile("caster", {
  spell=1.00, hit=0.92, haste=0.60, crit=0.45, spi=0.48, int=0.30, sta=0.02,
  gearScore=0.008, ilvl=0.003,
}, { physical=true, tank=true, arp=true }, "balance: spirit is useful", { hitCap=17, hasteSoftCap=30, hastePostSoftFactor=0.55 })

local WARLOCK_PROFILE = MakeProfile("caster", {
  spell=1.00, hit=0.92, haste=0.60, crit=0.38, spi=0.28, int=0.22, sta=0.03,
  gearScore=0.008, ilvl=0.003,
}, { physical=true, tank=true, arp=true }, "warlock: spirit has Fel Armor value", { hitCap=17 })

local ELEMENTAL_PROFILE = MakeProfile("caster", {
  spell=1.00, hit=0.92, haste=0.60, crit=0.45, int=0.34, mp5=0.12, spi=0.02, sta=0.02, shieldArmor=0.006,
  gearScore=0.008, ilvl=0.003,
}, { physical=true, tank=true, arp=true }, "elemental shaman", { hitCap=17 })

local HUNTER_PROFILE = MakeProfile("hunter", {
  rangedWeaponDps=2.65, agi=1.35, rangedAP=0.24, ap=0.18, hit=0.90, expertise=0.00, crit=0.62, arp=0.48, haste=0.36, int=0.08, sta=0.03,
  weaponDpsMH=0.10, weaponDpsOH=0.05, gearScore=0.008, ilvl=0.003,
}, { caster=true, healer=true, tank=true }, "hunter: agility/ranged weapon DPS first", { hitCap=8 })

local HUNTER_BM_PROFILE = MakeProfile("hunter", {
  rangedWeaponDps=2.65, agi=1.15, rangedAP=0.34, ap=0.28, hit=0.84, expertise=0.00, crit=0.52, arp=0.36, haste=0.42, int=0.08, sta=0.03,
  weaponDpsMH=0.10, weaponDpsOH=0.05, gearScore=0.008, ilvl=0.003,
}, { caster=true, healer=true, tank=true }, "beast mastery hunter: AP matters, agility still wins", { hitCap=8 })

local MELEE_AGI_PROFILE = MakeProfile("melee", {
  weaponDpsMH=1.85, weaponDpsOH=1.10, agi=1.00, ap=0.48, hit=0.82, expertise=0.70, crit=0.56, arp=0.50, haste=0.34, str=0.08, sta=0.03,
  gearScore=0.008, ilvl=0.003,
}, { caster=true, healer=true, tank=true, rangedOnly=true }, "agility melee: weapon DPS and agility", { hitCap=8, expertiseCap=26 })

local MELEE_STR_PROFILE = MakeProfile("melee", {
  weaponDpsMH=2.05, weaponDpsOH=1.05, str=1.00, ap=0.46, hit=0.82, expertise=0.70, crit=0.52, arp=0.45, haste=0.32, agi=0.14, sta=0.03,
  gearScore=0.008, ilvl=0.003,
}, { caster=true, healer=true, tank=true, rangedOnly=true }, "strength melee: weapon DPS and strength", { hitCap=8, expertiseCap=26, speedMH="slow", speedWeightMH=2.0 })

local RET_PROFILE = MakeProfile("melee", {
  weaponDpsMH=2.50, str=1.00, hit=0.84, expertise=0.72, crit=0.56, haste=0.42, ap=0.42, arp=0.12, int=0.06, spell=0.015, sta=0.03,
  gearScore=0.008, ilvl=0.003,
}, { healer=true, tank=true, rangedOnly=true }, "ret: weapon DPS/str; do not chase spell power gear", { hitCap=8, expertiseCap=26, speedMH="slow", speedWeightMH=3.0 })

local ENH_PROFILE = MakeProfile("melee", {
  weaponDpsMH=1.55, weaponDpsOH=1.35, hit=0.92, expertise=0.78, haste=0.66, agi=0.68, ap=0.56, str=0.45, crit=0.48, spell=0.08, int=0.10, arp=0.16, sta=0.03,
  gearScore=0.008, ilvl=0.003,
}, { healer=true, tank=true, rangedOnly=true }, "enhancement: hit/haste/weapons, physical first", { hitSoftCap=8, hitCap=17, hitPostSoftFactor=0.55, expertiseCap=26, speedMH="slow", speedOH="slow", speedWeightMH=3.0, speedWeightOH=3.0 })

local FERAL_CAT_PROFILE = MakeProfile("melee", {
  agi=0.82, str=1.00, ap=0.46, hit=0.78, expertise=0.72, crit=0.55, arp=0.55, haste=0.28, sta=0.03,
  gearScore=0.008, ilvl=0.003,
}, { caster=true, healer=true, tank=true, rangedOnly=true }, "feral cat: stats beat weapon DPS", { hitCap=8, expertiseCap=26, arpScale=true })

-- Keep the main chunk under WoW Lua 5.1's local-variable ceiling by storing all
-- additional WotLK profiles in one namespace table.
local SPECIFIC_PROFILES = {}

SPECIFIC_PROFILES.ARMS = MakeProfile("melee", {
  weaponDpsMH=2.55, str=1.00, ap=0.44, hit=0.92, expertise=0.62, crit=0.58, arp=0.74, haste=0.16, agi=0.12, sta=0.03, gearScore=0.007, ilvl=0.002,
}, { caster=true, healer=true, tank=true, rangedOnly=true }, "arms: hit first; ArP scales sharply near cap", { hitCap=8, expertiseCap=26, arpScale=true, speedMH="slow", speedWeightMH=4.0 })

SPECIFIC_PROFILES.FURY = MakeProfile("melee", {
  weaponDpsMH=2.25, weaponDpsOH=1.55, str=1.00, ap=0.44, hit=0.88, expertise=0.72, crit=0.64, arp=0.68, haste=0.30, agi=0.14, sta=0.03, gearScore=0.007, ilvl=0.002,
}, { caster=true, healer=true, tank=true, rangedOnly=true }, "fury: both weapons, expertise, crit and scaling ArP", { hitSoftCap=8, hitCap=27, hitPostSoftFactor=0.22, expertiseCap=26, arpScale=true, speedMH="slow", speedOH="slow", speedWeightMH=3.0, speedWeightOH=2.0 })

SPECIFIC_PROFILES.MM = MakeProfile("hunter", {
  rangedWeaponDps=2.80, agi=1.42, rangedAP=0.24, ap=0.18, hit=0.92, crit=0.60, arp=0.72, haste=0.26, int=0.06, sta=0.03, gearScore=0.007, ilvl=0.002,
}, { caster=true, healer=true, tank=true }, "marksmanship: ranged weapon, hit and scaling ArP", { hitCap=8, arpScale=true })

SPECIFIC_PROFILES.SV = MakeProfile("hunter", {
  rangedWeaponDps=2.75, agi=1.58, rangedAP=0.20, ap=0.16, hit=0.92, crit=0.68, arp=0.24, haste=0.30, int=0.12, sta=0.03, gearScore=0.007, ilvl=0.002,
}, { caster=true, healer=true, tank=true }, "survival: agility and crit; ArP is secondary", { hitCap=8 })

SPECIFIC_PROFILES.ASSASSINATION = MakeProfile("melee", {
  weaponDpsMH=1.75, weaponDpsOH=1.30, agi=1.02, ap=0.54, hit=0.94, expertise=0.76, crit=0.48, haste=0.58, arp=0.10, str=0.08, sta=0.03, gearScore=0.007, ilvl=0.002,
}, { caster=true, healer=true, tank=true, rangedOnly=true }, "assassination: poison hit, expertise, AP and haste", { hitSoftCap=8, hitCap=17, hitPostSoftFactor=0.55, expertiseCap=26, speedMH="slow", speedOH="fast", speedWeightMH=2.0, speedWeightOH=3.0 })

SPECIFIC_PROFILES.COMBAT = MakeProfile("melee", {
  weaponDpsMH=2.05, weaponDpsOH=1.18, agi=1.00, ap=0.48, hit=0.86, expertise=0.76, crit=0.54, haste=0.46, arp=0.62, str=0.08, sta=0.03, gearScore=0.007, ilvl=0.002,
}, { caster=true, healer=true, tank=true, rangedOnly=true }, "combat: weapon setup, expertise and scaling ArP", { hitSoftCap=8, hitCap=17, hitPostSoftFactor=0.35, expertiseCap=26, arpScale=true, speedMH="slow", speedOH="fast", speedWeightMH=3.0, speedWeightOH=3.0 })

SPECIFIC_PROFILES.SUBTLETY = MakeProfile("melee", {
  weaponDpsMH=2.00, weaponDpsOH=1.05, agi=1.02, ap=0.46, hit=0.84, expertise=0.68, crit=0.58, haste=0.26, arp=0.60, str=0.08, sta=0.03, gearScore=0.007, ilvl=0.002,
}, { caster=true, healer=true, tank=true, rangedOnly=true }, "subtlety: weapon damage, agility and ArP", { hitCap=8, expertiseCap=26, arpScale=true, speedMH="slow", speedOH="fast", speedWeightMH=2.5, speedWeightOH=2.0 })

SPECIFIC_PROFILES.DISC = MakeProfile("healer", {
  spell=1.00, healing=1.00, haste=0.72, crit=0.58, int=0.62, spi=0.24, mp5=0.22, sta=0.03, gearScore=0.007, ilvl=0.002,
}, { physical=true, tank=true, hit=true, arp=true }, "discipline: haste to soft cap, spell power and crit", { hasteSoftCap=20, hastePostSoftFactor=0.30 })

SPECIFIC_PROFILES.HOLY_PRIEST = MakeProfile("healer", {
  haste=0.72, int=0.68, spell=0.94, healing=1.00, spi=0.60, crit=0.30, mp5=0.24, sta=0.03, gearScore=0.007, ilvl=0.002,
}, { physical=true, tank=true, hit=true, arp=true }, "holy priest: haste, intellect, spell power and spirit")

SPECIFIC_PROFILES.DK_BLOOD = MakeProfile("melee", {
  weaponDpsMH=2.40, str=1.00, ap=0.44, hit=0.86, expertise=0.74, crit=0.48, arp=0.66, haste=0.22, agi=0.10, sta=0.03, gearScore=0.007, ilvl=0.002,
}, { caster=true, healer=true, tank=true, rangedOnly=true }, "blood: two-hander, strength and scaling ArP", { hitCap=8, expertiseCap=26, arpScale=true, speedMH="slow", speedWeightMH=3.5 })

SPECIFIC_PROFILES.DK_FROST = MakeProfile("melee", {
  weaponDpsMH=2.00, weaponDpsOH=1.50, str=1.00, ap=0.44, hit=0.88, expertise=0.74, crit=0.54, arp=0.46, haste=0.38, agi=0.10, sta=0.03, gearScore=0.007, ilvl=0.002,
}, { caster=true, healer=true, tank=true, rangedOnly=true }, "frost: dual weapons, strength, expertise and haste", { hitCap=8, expertiseCap=26, speedMH="slow", speedOH="slow", speedWeightMH=2.5, speedWeightOH=2.5 })

SPECIFIC_PROFILES.DK_UNHOLY = MakeProfile("melee", {
  weaponDpsMH=2.30, str=1.00, ap=0.44, hit=0.88, expertise=0.64, crit=0.42, arp=0.14, haste=0.54, agi=0.08, sta=0.03, gearScore=0.007, ilvl=0.002,
}, { caster=true, healer=true, tank=true, rangedOnly=true }, "unholy: strength and haste; ArP is weak", { hitCap=8, expertiseCap=26, speedMH="slow", speedWeightMH=3.0 })

SPECIFIC_PROFILES.FROST_MAGE = MakeProfile("caster", {
  spell=1.00, hit=0.94, haste=0.68, crit=0.46, spi=0.14, int=0.22, sta=0.02, gearScore=0.007, ilvl=0.002,
}, { physical=true, tank=true, arp=true }, "frost mage: hit, spell power and haste", { hitCap=17 })

SPECIFIC_PROFILES.AFFLICTION = MakeProfile("caster", {
  spell=1.00, hit=0.94, haste=0.70, crit=0.28, spi=0.34, int=0.20, sta=0.03, gearScore=0.007, ilvl=0.002,
}, { physical=true, tank=true, arp=true }, "affliction: hit, spell power and haste", { hitCap=17 })

SPECIFIC_PROFILES.DEMONOLOGY = MakeProfile("caster", {
  spell=1.10, hit=0.94, haste=0.62, crit=0.42, spi=0.30, int=0.22, sta=0.03, gearScore=0.007, ilvl=0.002,
}, { physical=true, tank=true, arp=true }, "demonology: spell power also strengthens Demonic Pact", { hitCap=17 })

SPECIFIC_PROFILES.DESTRUCTION = MakeProfile("caster", {
  spell=1.00, hit=0.94, haste=0.66, crit=0.50, spi=0.24, int=0.20, sta=0.03, gearScore=0.007, ilvl=0.002,
}, { physical=true, tank=true, arp=true }, "destruction: hit, spell power, haste and crit", { hitCap=17 })

local SPEC_PROFILES = {
  ["WARRIOR:ARMS"] = SPECIFIC_PROFILES.ARMS, ["WARRIOR:FURY"] = SPECIFIC_PROFILES.FURY, ["WARRIOR:PROTECTION"] = TANK_PROFILE,
  ["PALADIN:HOLY"] = HOLY_PAL_PROFILE, ["PALADIN:PROTECTION"] = TANK_PROFILE, ["PALADIN:RETRIBUTION"] = RET_PROFILE,
  ["HUNTER:BEASTMASTERY"] = HUNTER_BM_PROFILE, ["HUNTER:MARKSMANSHIP"] = SPECIFIC_PROFILES.MM, ["HUNTER:SURVIVAL"] = SPECIFIC_PROFILES.SV,
  ["ROGUE:ASSASSINATION"] = SPECIFIC_PROFILES.ASSASSINATION, ["ROGUE:COMBAT"] = SPECIFIC_PROFILES.COMBAT, ["ROGUE:SUBTLETY"] = SPECIFIC_PROFILES.SUBTLETY,
  ["PRIEST:DISCIPLINE"] = SPECIFIC_PROFILES.DISC, ["PRIEST:HOLY"] = SPECIFIC_PROFILES.HOLY_PRIEST, ["PRIEST:SHADOW"] = SHADOW_PROFILE,
  ["DEATHKNIGHT:BLOOD"] = SPECIFIC_PROFILES.DK_BLOOD, ["DEATHKNIGHT:FROST"] = SPECIFIC_PROFILES.DK_FROST, ["DEATHKNIGHT:UNHOLY"] = SPECIFIC_PROFILES.DK_UNHOLY,
  ["SHAMAN:ELEMENTAL"] = ELEMENTAL_PROFILE, ["SHAMAN:ENHANCEMENT"] = ENH_PROFILE, ["SHAMAN:RESTORATION"] = SHAMAN_HEAL_PROFILE,
  ["MAGE:ARCANE"] = ARCANE_MAGE_PROFILE, ["MAGE:FIRE"] = FIRE_MAGE_PROFILE, ["MAGE:FROST"] = SPECIFIC_PROFILES.FROST_MAGE,
  ["WARLOCK:AFFLICTION"] = SPECIFIC_PROFILES.AFFLICTION, ["WARLOCK:DEMONOLOGY"] = SPECIFIC_PROFILES.DEMONOLOGY, ["WARLOCK:DESTRUCTION"] = SPECIFIC_PROFILES.DESTRUCTION,
  ["DRUID:BALANCE"] = BALANCE_PROFILE, ["DRUID:FERAL"] = FERAL_CAT_PROFILE, ["DRUID:RESTORATION"] = RESTO_DRUID_PROFILE,
  ["ARCHMAGE:DEFAULT"] = CASTER_PROFILE, ["NECROMANCER:DEFAULT"] = WARLOCK_PROFILE, ["SEA_WITCH:DEFAULT"] = ELEMENTAL_PROFILE,
  ["DARK_RANGER:DEFAULT"] = HUNTER_PROFILE, ["BM:DEFAULT"] = MELEE_STR_PROFILE, ["SPELLBREAKER:DEFAULT"] = MELEE_STR_PROFILE,
  ["CRYPT_LORD:DEFAULT"] = TANK_PROFILE, ["SPHYNX:DEFAULT"] = CASTER_PROFILE, ["DREADLORD:DEFAULT"] = WARLOCK_PROFILE,
}

local ROLE_PROFILES = {
  ["WARRIOR:tank"] = { profile = TANK_PROFILE, label = "Protection Warrior" },
  ["WARRIOR:dps"] = { profile = MELEE_STR_PROFILE, label = "DPS Warrior" },
  ["WARRIOR:melee"] = { profile = MELEE_STR_PROFILE, label = "DPS Warrior" },

  ["PALADIN:tank"] = { profile = TANK_PROFILE, label = "Protection Paladin" },
  ["PALADIN:heal"] = { profile = HOLY_PAL_PROFILE, label = "Holy Paladin" },
  ["PALADIN:dps"] = { profile = RET_PROFILE, label = "Retribution Paladin" },
  ["PALADIN:melee"] = { profile = RET_PROFILE, label = "Retribution Paladin" },

  ["HUNTER:ranged"] = { profile = HUNTER_PROFILE, label = "Hunter" },
  ["HUNTER:dps"] = { profile = HUNTER_PROFILE, label = "Hunter" },

  ["ROGUE:dps"] = { profile = MELEE_AGI_PROFILE, label = "Rogue" },
  ["ROGUE:melee"] = { profile = MELEE_AGI_PROFILE, label = "Rogue" },

  ["PRIEST:heal"] = { profile = PRIEST_HEAL_PROFILE, label = "Priest Healer" },
  ["PRIEST:ranged"] = { profile = SHADOW_PROFILE, label = "Shadow Priest" },
  ["PRIEST:dps"] = { profile = SHADOW_PROFILE, label = "Shadow Priest" },

  ["DEATHKNIGHT:tank"] = { profile = TANK_PROFILE, label = "Death Knight Tank" },
  ["DEATHKNIGHT:dps"] = { profile = MELEE_STR_PROFILE, label = "Death Knight DPS" },
  ["DEATHKNIGHT:melee"] = { profile = MELEE_STR_PROFILE, label = "Death Knight DPS" },

  ["SHAMAN:heal"] = { profile = SHAMAN_HEAL_PROFILE, label = "Restoration Shaman" },
  ["SHAMAN:ranged"] = { profile = ELEMENTAL_PROFILE, label = "Elemental Shaman" },
  ["SHAMAN:dps"] = { profile = ENH_PROFILE, label = "Enhancement Shaman" },
  ["SHAMAN:melee"] = { profile = ENH_PROFILE, label = "Enhancement Shaman" },

  ["MAGE:ranged"] = { profile = CASTER_PROFILE, label = "Mage" },
  ["MAGE:dps"] = { profile = CASTER_PROFILE, label = "Mage" },
  ["WARLOCK:ranged"] = { profile = WARLOCK_PROFILE, label = "Warlock" },
  ["WARLOCK:dps"] = { profile = WARLOCK_PROFILE, label = "Warlock" },

  ["DRUID:tank"] = { profile = BEAR_PROFILE, label = "Feral Bear" },
  ["DRUID:heal"] = { profile = RESTO_DRUID_PROFILE, label = "Restoration Druid" },
  ["DRUID:ranged"] = { profile = BALANCE_PROFILE, label = "Balance Druid" },
  ["DRUID:dps"] = { profile = FERAL_CAT_PROFILE, label = "Feral Cat" },
  ["DRUID:melee"] = { profile = FERAL_CAT_PROFILE, label = "Feral Cat" },
}

local function GetProfileForBot(bot)
  EnrichBotFromPaperdoll(bot)
  local classToken = GetBotClassToken(bot)
  local specToken = GetBotSpecToken(bot)

  if classToken == "DRUID" and specToken == "FERAL" and IsTankBot(bot) then
    return BEAR_PROFILE, "Feral Bear"
  end

  if classToken == "DEATHKNIGHT" and IsTankBot(bot) then
    return TANK_PROFILE, (SPEC_DISPLAY[specToken] or "Death Knight") .. " Tank"
  end

  local profile = SPEC_PROFILES[classToken .. ":" .. specToken]
      or SPEC_PROFILES[classToken .. ":DEFAULT"]

  if profile then
    local label = (SPEC_DISPLAY[specToken] and (SPEC_DISPLAY[specToken] .. " ") or "") .. (bot.className or CLASS_NAMES[tonumber(bot.classId or 0)] or classToken)
    return profile, label
  end

  local role = GetRoleKind(bot)
  local roleProfile = ROLE_PROFILES[classToken .. ":" .. role]
  if roleProfile then
    return roleProfile.profile, roleProfile.label
  end

  if role == "tank" then return TANK_PROFILE, GetBotProfileLabel(bot) end
  if role == "heal" then return HEAL_PROFILE, GetBotProfileLabel(bot) end
  if role == "ranged" then return CASTER_PROFILE, GetBotProfileLabel(bot) end
  return MELEE_STR_PROFILE, GetBotProfileLabel(bot)
end

local ITEM_ANALYSIS_CACHE = {}

local ITEM_STAT_ID_TO_ABU = {
  [3] = "agi", [4] = "str", [5] = "int", [6] = "spi", [7] = "sta",
  [12] = "defense", [13] = "dodge", [14] = "parry", [15] = "block",
  [16] = "hit", [17] = "hit", [18] = "hit", [19] = "crit", [20] = "crit", [21] = "crit",
  [28] = "haste", [29] = "haste", [30] = "haste", [31] = "hit", [32] = "crit", [36] = "haste",
  [37] = "expertise", [38] = "ap", [39] = "rangedAP", [41] = "healing", [42] = "spell", [43] = "mp5", [44] = "arp", [45] = "spell", [48] = "blockValue",
}

local function AddStatValue(data, key, value)
  value = tonumber(value) or 0
  if value == 0 then return end

  local statId = tonumber(key)
  local mapped = statId and ITEM_STAT_ID_TO_ABU[statId]
  if mapped and data[mapped] ~= nil then
    data[mapped] = data[mapped] + value
    return
  end

  key = SafeLower(key or "")

  if string.find(key, "strength", 1, true) then data.str = data.str + value
  elseif string.find(key, "agility", 1, true) then data.agi = data.agi + value
  elseif string.find(key, "stamina", 1, true) then data.sta = data.sta + value
  elseif string.find(key, "intellect", 1, true) then data.int = data.int + value
  elseif string.find(key, "spirit", 1, true) then data.spi = data.spi + value
  elseif string.find(key, "ranged_attack_power", 1, true) or string.find(key, "ranged attack power", 1, true) then data.rangedAP = data.rangedAP + value
  elseif string.find(key, "attack_power", 1, true) or string.find(key, "attack power", 1, true) then data.ap = data.ap + value
  elseif string.find(key, "spell_power", 1, true) or string.find(key, "spell damage", 1, true) or string.find(key, "spellpower", 1, true) then data.spell = data.spell + value
  elseif string.find(key, "healing", 1, true) then data.healing = data.healing + value
  elseif string.find(key, "hit_rating", 1, true) or string.find(key, "hit rating", 1, true) then data.hit = data.hit + value
  elseif string.find(key, "crit_rating", 1, true) or string.find(key, "critical", 1, true) then data.crit = data.crit + value
  elseif string.find(key, "haste", 1, true) then data.haste = data.haste + value
  elseif string.find(key, "expertise", 1, true) then data.expertise = data.expertise + value
  elseif string.find(key, "armor_penetration", 1, true) or string.find(key, "armor penetration", 1, true) then data.arp = data.arp + value
  elseif string.find(key, "defense", 1, true) then data.defense = data.defense + value
  elseif string.find(key, "dodge", 1, true) then data.dodge = data.dodge + value
  elseif string.find(key, "parry", 1, true) then data.parry = data.parry + value
  elseif string.find(key, "block_value", 1, true) or string.find(key, "block value", 1, true) then data.blockValue = data.blockValue + value
  elseif string.find(key, "block", 1, true) then data.block = data.block + value
  elseif string.find(key, "mana_regeneration", 1, true) or string.find(key, "mana per 5", 1, true) or string.find(key, "mp5", 1, true) then data.mp5 = data.mp5 + value
  elseif string.find(key, "empty_socket_meta", 1, true) then data.metaSocketCount = data.metaSocketCount + value
  elseif string.find(key, "empty_socket", 1, true) then data.socketCount = data.socketCount + value
  elseif key == "armor" or string.find(key, "bonus_armor", 1, true) then data.armor = data.armor + value
  end
end

local function ApplyTextStatFallback(data, scanData)
  if not scanData then return end
  if scanData.hasStr and data.str == 0 then data.str = 1 end
  if scanData.hasAgi and data.agi == 0 then data.agi = 1 end
  if scanData.hasSta and data.sta == 0 then data.sta = 1 end
  if scanData.hasInt and data.int == 0 then data.int = 1 end
  if scanData.hasSpi and data.spi == 0 then data.spi = 1 end
  if scanData.hasDefense and data.defense == 0 then data.defense = 1 end
  if scanData.hasDodge and data.dodge == 0 then data.dodge = 1 end
  if scanData.hasParry and data.parry == 0 then data.parry = 1 end
  if scanData.hasBlock and data.block == 0 then data.block = 1 end
  if scanData.hasSpell and data.spell == 0 then data.spell = 1 end
  if scanData.hasHealing and data.healing == 0 then data.healing = 1 end
  if scanData.hasAP and data.ap == 0 then data.ap = 1 end
  if scanData.hasRangedAP and data.rangedAP == 0 then data.rangedAP = 1 end
  if scanData.hasHit and data.hit == 0 then data.hit = 1 end
  if scanData.hasCrit and data.crit == 0 then data.crit = 1 end
  if scanData.hasHaste and data.haste == 0 then data.haste = 1 end
  if scanData.hasExpertise and data.expertise == 0 then data.expertise = 1 end
  if scanData.hasArp and data.arp == 0 then data.arp = 1 end
  if scanData.hasMp5 and data.mp5 == 0 then data.mp5 = 1 end
end


-- GearScoreLite-compatible item score tables and formula.
-- This intentionally mirrors the old WotLK GearScoreLite calculation instead of
-- using a rough ilvl * quality estimate. ABU then uses the exact item GS as a
-- light tie-breaker inside its class/spec score.
local ABU_GS_ITEM_TYPES = {
  INVTYPE_RELIC = { SlotMOD = 0.3164, ItemSlot = 18, Enchantable = false },
  INVTYPE_TRINKET = { SlotMOD = 0.5625, ItemSlot = 33, Enchantable = false },
  INVTYPE_2HWEAPON = { SlotMOD = 2.0000, ItemSlot = 16, Enchantable = true },
  INVTYPE_WEAPONMAINHAND = { SlotMOD = 1.0000, ItemSlot = 16, Enchantable = true },
  INVTYPE_WEAPONOFFHAND = { SlotMOD = 1.0000, ItemSlot = 17, Enchantable = true },
  INVTYPE_RANGED = { SlotMOD = 0.3164, ItemSlot = 18, Enchantable = true },
  INVTYPE_THROWN = { SlotMOD = 0.3164, ItemSlot = 18, Enchantable = false },
  INVTYPE_RANGEDRIGHT = { SlotMOD = 0.3164, ItemSlot = 18, Enchantable = false },
  INVTYPE_SHIELD = { SlotMOD = 1.0000, ItemSlot = 17, Enchantable = true },
  INVTYPE_WEAPON = { SlotMOD = 1.0000, ItemSlot = 36, Enchantable = true },
  INVTYPE_HOLDABLE = { SlotMOD = 1.0000, ItemSlot = 17, Enchantable = false },
  INVTYPE_HEAD = { SlotMOD = 1.0000, ItemSlot = 1, Enchantable = true },
  INVTYPE_NECK = { SlotMOD = 0.5625, ItemSlot = 2, Enchantable = false },
  INVTYPE_SHOULDER = { SlotMOD = 0.7500, ItemSlot = 3, Enchantable = true },
  INVTYPE_CHEST = { SlotMOD = 1.0000, ItemSlot = 5, Enchantable = true },
  INVTYPE_ROBE = { SlotMOD = 1.0000, ItemSlot = 5, Enchantable = true },
  INVTYPE_WAIST = { SlotMOD = 0.7500, ItemSlot = 6, Enchantable = false },
  INVTYPE_LEGS = { SlotMOD = 1.0000, ItemSlot = 7, Enchantable = true },
  INVTYPE_FEET = { SlotMOD = 0.7500, ItemSlot = 8, Enchantable = true },
  INVTYPE_WRIST = { SlotMOD = 0.5625, ItemSlot = 9, Enchantable = true },
  INVTYPE_HAND = { SlotMOD = 0.7500, ItemSlot = 10, Enchantable = true },
  INVTYPE_FINGER = { SlotMOD = 0.5625, ItemSlot = 31, Enchantable = false },
  INVTYPE_CLOAK = { SlotMOD = 0.5625, ItemSlot = 15, Enchantable = true },
  INVTYPE_BODY = { SlotMOD = 0.0000, ItemSlot = 4, Enchantable = false },
}

local ABU_GS_FORMULA = {
  A = {
    [4] = { A = 91.4500, B = 0.6500 },
    [3] = { A = 81.3750, B = 0.8125 },
    [2] = { A = 73.0000, B = 1.0000 },
  },
  B = {
    [4] = { A = 26.0000, B = 1.2000 },
    [3] = { A = 0.7500, B = 1.8000 },
    [2] = { A = 8.0000, B = 2.0000 },
    [1] = { A = 0.0000, B = 2.2500 },
  },
}

local function ABU_GearScoreGetItemString(link)
  if not link then return nil end
  return string.match(link, "|H(item:[^|]+)|h") or string.match(link, "(item:[^|]+)")
end

local function ABU_GearScoreGetEnchantPercent(itemLink, itemEquipLoc)
  local itemType = ABU_GS_ITEM_TYPES[itemEquipLoc]
  if not itemType or not itemType.Enchantable then return 1 end

  local itemString = ABU_GearScoreGetItemString(itemLink)
  if not itemString then return 1 end

  local fields = {}
  for value in string.gmatch(itemString .. ":", "([^:]*):") do
    table.insert(fields, value)
  end

  -- fields[1] = "item", fields[2] = entry, fields[3] = enchant id.
  -- If the link is only "item:12345" we do not know its enchant state, so do
  -- not punish it. Full bag/paperdoll links still get the GearScoreLite penalty.
  if not fields[3] or fields[3] == "" then return 1 end

  local enchantId = tonumber(fields[3]) or 0
  if enchantId == 0 then
    local percent = math.floor((-2 * itemType.SlotMOD) * 100) / 100
    return 1 + (percent / 100)
  end

  return 1
end

local function GearScoreLiteItemScore(itemLink, fallbackQuality, fallbackItemLevel, fallbackEquipLoc)
  if not itemLink or itemLink == "" then return 0, 0, 50, 1, fallbackEquipLoc, 1 end

  local _, resolvedLink, itemRarity, itemLevel, _, _, _, _, itemEquipLoc = GetItemInfo(itemLink)
  itemRarity = tonumber(itemRarity or fallbackQuality or 0) or 0
  itemLevel = tonumber(itemLevel or fallbackItemLevel or 0) or 0
  itemEquipLoc = itemEquipLoc or fallbackEquipLoc

  if not itemEquipLoc or not ABU_GS_ITEM_TYPES[itemEquipLoc] then
    return -1, itemLevel, 50, itemEquipLoc, 1
  end

  local qualityScale = 1
  if itemRarity == 5 then
    qualityScale = 1.3
    itemRarity = 4
  elseif itemRarity == 1 or itemRarity == 0 then
    qualityScale = 0.005
    itemRarity = 2
  end

  local heirloomLevel = false
  if itemRarity == 7 then
    itemRarity = 3
    itemLevel = 187.05
    heirloomLevel = true
  end

  local formulaTable = itemLevel > 120 and ABU_GS_FORMULA.A or ABU_GS_FORMULA.B
  local rarityFormula = formulaTable[itemRarity]
  if itemRarity < 2 or itemRarity > 4 or not rarityFormula then
    return -1, itemLevel, 50, itemEquipLoc, 1
  end

  local scale = 1.8618
  local itemType = ABU_GS_ITEM_TYPES[itemEquipLoc]
  local gearScore = math.floor(((itemLevel - rarityFormula.A) / rarityFormula.B) * itemType.SlotMOD * scale * qualityScale)
  if gearScore < 0 then gearScore = 0 end

  local enchantPercent = ABU_GearScoreGetEnchantPercent(resolvedLink or itemLink, itemEquipLoc) or 1
  gearScore = math.floor(gearScore * enchantPercent)

  if heirloomLevel then itemLevel = 0 end
  return gearScore, itemLevel, itemType.ItemSlot or 50, itemEquipLoc, enchantPercent
end

local function GetBotAdjustedGearScore(profile, item, slot)
  local gearScore = tonumber(item and item.gearScore or 0) or 0
  if gearScore <= 0 then return 0 end

  -- GearScoreLite gives hunters special treatment: ranged weapons count far
  -- more, while melee weapons count far less. Use that as the bot-specific GS
  -- tie-breaker while keeping item.gearScore itself as the base item score.
  if profile and profile.kind == "hunter" then
    if slot == "RANGED" then return math.floor(gearScore * 5.3224 + 0.5) end
    if slot == "MAINHAND" or slot == "OFFHAND" then return math.floor(gearScore * 0.3164 + 0.5) end
  end

  return gearScore
end

local function EstimateItemGearScore(item)
  if not item then return 0 end
  local score = GearScoreLiteItemScore(item.link, item.quality, item.itemLevel, item.equipLoc)
  return tonumber(score or 0) or 0
end

local function BuildItemAnalysis(query)
  local itemId = tonumber(query)
  if not itemId and type(query) == "string" then
    itemId = GetItemIdFromLink(query)
  end
  local cacheKey
  if type(query) == "string" and query ~= "" then
    -- Preserve suffix/gems/enchant info for linked or item-string queries.
    cacheKey = tostring(query)
  else
    cacheKey = itemId and ("id:" .. tostring(itemId)) or tostring(query or "")
  end
  if ITEM_ANALYSIS_CACHE[cacheKey] then return ITEM_ANALYSIS_CACHE[cacheKey] end

  local name, itemLink, quality, itemLevel, reqLevel, itemType, itemSubType, stackCount, equipLoc = GetItemInfo(query)
  if not name and itemId then
    name, itemLink, quality, itemLevel, reqLevel, itemType, itemSubType, stackCount, equipLoc = GetItemInfo(itemId)
  end

  local link = itemLink or (type(query) == "string" and query) or (itemId and ("item:" .. tostring(itemId)))
  local scanData = ScanItemTooltip(link)
  local data = {
    id = itemId or GetItemIdFromLink(link), name = name, link = link, quality = quality or 0,
    itemLevel = tonumber(itemLevel) or 0, reqLevel = tonumber(reqLevel) or 0,
    itemType = itemType, itemSubType = itemSubType, equipLoc = equipLoc,
    classLimited = scanData.classLimited, text = scanData.text or "", ready = name ~= nil,
    str=0, agi=0, sta=0, int=0, spi=0, defense=0, dodge=0, parry=0, block=0, blockValue=0,
    spell=0, healing=0, ap=0, rangedAP=0, hit=0, expertise=0, crit=0, haste=0, arp=0, mp5=0, armor=0,
    baseArmor=0, shieldArmor=0, weaponDps=0, weaponSpeed=0, gearScore=0, socketCount=0, metaSocketCount=0,
    setBonusCount=tonumber(scanData.setBonusCount or 0) or 0, hasItemEffect=scanData.hasItemEffect and true or false,
  }

  if type(GetItemStats) == "function" and link then
    local stats = GetItemStats(link)
    if stats then
      for key, value in pairs(stats) do
        AddStatValue(data, key, value)
      end
    end
  end

  if type(scanData.stats) == "table" then
    for key, value in pairs(scanData.stats) do
      if data[key] ~= nil then
        data[key] = math.max(tonumber(data[key] or 0) or 0, tonumber(value or 0) or 0)
      end
    end
  end

  ApplyTextStatFallback(data, scanData)

  data.socketCount = math.max(tonumber(data.socketCount or 0) or 0, tonumber(scanData.socketCount or 0) or 0)
  data.metaSocketCount = math.max(tonumber(data.metaSocketCount or 0) or 0, tonumber(scanData.metaSocketCount or 0) or 0)

  -- GetItemStats already includes inserted gem stats. Only assign theoretical
  -- gem value to genuinely empty sockets so a filled socket is not counted twice.
  local itemString = ABU_GearScoreGetItemString(link)
  if itemString then
    local fields = {}
    for value in string.gmatch(itemString .. ":", "([^:]*):") do
      table.insert(fields, value)
    end
    local filledSockets = 0
    for fieldIndex = 4, 7 do
      if tonumber(fields[fieldIndex] or 0) and tonumber(fields[fieldIndex] or 0) > 0 then
        filledSockets = filledSockets + 1
      end
    end
    local metaFilled = math.min(filledSockets, data.metaSocketCount)
    data.metaSocketCount = math.max(0, data.metaSocketCount - metaFilled)
    filledSockets = filledSockets - metaFilled
    data.socketCount = math.max(0, data.socketCount - math.min(filledSockets, data.socketCount))
  end

  data.baseArmor = tonumber(scanData.baseArmor or 0) or 0
  if data.baseArmor > 0 and data.armor <= 0 then
    data.armor = data.baseArmor
  end
  if itemSubType == "Shields" then
    data.shieldArmor = data.baseArmor
    data.armor = math.max(0, data.armor - data.baseArmor)
  end

  data.weaponDps = tonumber(scanData.weaponDps or 0) or 0
  data.weaponSpeed = tonumber(scanData.weaponSpeed or 0) or 0
  data.gearScore, data.gearScoreItemLevel, data.gearScoreSlot, data.gearScoreEquipLoc, data.gearScoreEnchantPercent = GearScoreLiteItemScore(data.link, data.quality, data.itemLevel, data.equipLoc)
  data.gearScore = tonumber(data.gearScore or 0) or 0
  data.gearScoreItemLevel = tonumber(data.gearScoreItemLevel or data.itemLevel or 0) or 0
  data.gearScoreEnchantPercent = tonumber(data.gearScoreEnchantPercent or 1) or 1

  data.hasStr = data.str > 0
  data.hasAgi = data.agi > 0
  data.hasSta = data.sta > 0
  data.hasInt = data.int > 0
  data.hasSpi = data.spi > 0
  data.hasDefense = data.defense > 0
  data.hasDodge = data.dodge > 0
  data.hasParry = data.parry > 0
  data.hasBlock = data.block > 0 or data.blockValue > 0
  data.hasSpell = data.spell > 0
  data.hasHealing = data.healing > 0
  data.hasAP = data.ap > 0
  data.hasRangedAP = data.rangedAP > 0
  data.hasHit = data.hit > 0
  data.hasExpertise = data.expertise > 0
  data.hasCrit = data.crit > 0
  data.hasHaste = data.haste > 0
  data.hasArp = data.arp > 0
  data.hasMp5 = data.mp5 > 0
  data.hasSockets = (tonumber(data.socketCount or 0) or 0) + (tonumber(data.metaSocketCount or 0) or 0) > 0
  data.hasSetBonus = (tonumber(data.setBonusCount or 0) or 0) > 0

  ITEM_ANALYSIS_CACHE[cacheKey] = data
  return data
end

local function AnalysisHasPhysical(data)
  return data and (data.str > 0 or data.agi > 0 or data.ap > 0 or data.rangedAP > 0 or data.arp > 0 or data.expertise > 0)
end

local function AnalysisHasMeleePhysical(data)
  return data and (data.str > 0 or data.agi > 0 or data.ap > 0 or data.arp > 0 or data.expertise > 0)
end

local function AnalysisHasTank(data)
  return data and (data.defense > 0 or data.dodge > 0 or data.parry > 0 or data.block > 0 or data.blockValue > 0)
end

local function AnalysisHasCasterHealing(data)
  return data and (data.spell > 0 or data.healing > 0 or data.int > 0 or data.spi > 0 or data.mp5 > 0)
end

local function HasScorableStats(data)
  return data and (data.str + data.agi + data.sta + data.int + data.spi + data.defense + data.dodge + data.parry + data.block + data.blockValue + data.spell + data.healing + data.ap + data.rangedAP + data.hit + data.expertise + data.crit + data.haste + data.arp + data.mp5 + data.armor + data.shieldArmor + data.weaponDps + data.gearScore + (tonumber(data.socketCount or 0) or 0) + (tonumber(data.metaSocketCount or 0) or 0) + (tonumber(data.setBonusCount or 0) or 0)) > 0
end

local function HasRoleScorableStats(data)
  return data and (data.str + data.agi + data.sta + data.int + data.spi + data.defense + data.dodge + data.parry + data.block + data.blockValue + data.spell + data.healing + data.ap + data.rangedAP + data.hit + data.expertise + data.crit + data.haste + data.arp + data.mp5 + data.armor + data.shieldArmor + data.weaponDps + (tonumber(data.socketCount or 0) or 0) + (tonumber(data.metaSocketCount or 0) or 0)) > 0
end

local function RejectByProfile(profile, bot, slot, item, equipLoc)
  if not profile or not item then return false, nil end
  local kind = profile.kind or "dps"
  local classId = tonumber(bot and bot.classId or 0) or 0

  if item.itemSubType == "Idols" then return classId ~= 11, "wrong class relic" end
  if item.itemSubType == "Totems" then return classId ~= 7, "wrong class relic" end
  if item.itemSubType == "Librams" then return classId ~= 2, "wrong class relic" end
  if item.itemSubType == "Sigils" then return classId ~= 6, "wrong class relic" end

  if kind == "healer" then
    if AnalysisHasPhysical(item) or AnalysisHasTank(item) or item.arp > 0 then
      return true, "wrong stats for healer"
    end
    return false, nil
  end

  if kind == "caster" then
    if AnalysisHasPhysical(item) or AnalysisHasTank(item) or item.arp > 0 then
      return true, "physical/tank stats on caster"
    end
    return false, nil
  end

  if kind == "hunter" then
    if item.spell > 0 or item.healing > 0 or item.mp5 > 0 or AnalysisHasTank(item) then
      return true, "caster/tank stats on hunter"
    end
    if item.str > 0 and item.agi == 0 and item.ap == 0 and item.rangedAP == 0 then
      return true, "strength-only hunter item"
    end
    return false, nil
  end

  if kind == "tank" or kind == "bear" then
    if kind == "tank" and (item.spell > 0 or item.healing > 0 or item.mp5 > 0 or item.int > 0 or item.spi > 0) and not AnalysisHasTank(item) and item.str == 0 and item.agi == 0 and item.sta == 0 then
      return true, "caster/healer stats on tank"
    end
    if kind == "bear" then
      if item.block > 0 or item.blockValue > 0 or item.parry > 0 then return true, "block/parry does not help bear" end
      if (item.spell > 0 or item.healing > 0 or item.mp5 > 0 or item.int > 0 or item.spi > 0) and item.agi == 0 and item.sta == 0 then return true, "caster/healer stats on bear" end
    end
    return false, nil
  end

  -- Physical melee. Ret/Enh can technically interact with spells, but a caster item
  -- still should not be suggested unless it also has real physical stats.
  if kind == "melee" then
    if item.healing > 0 or item.mp5 > 0 then return true, "healer stats on melee" end
    if item.spell > 0 and not AnalysisHasMeleePhysical(item) then return true, "caster stats on melee" end
    if (item.int > 0 or item.spi > 0) and not AnalysisHasMeleePhysical(item) then return true, "pure caster stats on melee" end
    if item.rangedAP > 0 and classId ~= 3 and not AnalysisHasMeleePhysical(item) then return true, "ranged AP item" end
    if AnalysisHasTank(item) and not AnalysisHasMeleePhysical(item) then return true, "tank stats on melee" end
  end

  return false, nil
end

local function GetSocketScoreValue(profile)
  local weights = (profile and profile.weights) or {}
  local best = 0

  local function consider(key, amount)
    local weight = tonumber(weights[key] or 0) or 0
    if amount > 0 and weight > 0 then
      best = math.max(best, amount * weight)
    end
  end

  consider("str", 20)
  consider("agi", 20)
  consider("sta", 30)
  consider("int", 20)
  consider("spi", 20)
  consider("defense", 20)
  consider("dodge", 20)
  consider("parry", 20)
  consider("block", 20)
  consider("blockValue", 20)
  consider("spell", 23)
  consider("healing", 23)
  consider("ap", 40)
  consider("rangedAP", 40)
  consider("hit", 20)
  consider("expertise", 20)
  consider("crit", 20)
  consider("haste", 20)
  consider("arp", 20)
  consider("mp5", 10)

  return best
end

local function GetArmorPreferencePenalty(bot, item, slot)
  if not bot or not item or not ARMOR_SLOT[slot] or item.itemType ~= "Armor" then return 0 end
  local preferred = CLASS_ARMOR[GetBotEquipmentClassId(bot)]
  local preferredRank = ARMOR_RANK[preferred]
  local itemRank = ARMOR_RANK[item.itemSubType]
  if not preferredRank or not itemRank or itemRank >= preferredRank then return 0 end
  return (preferredRank - itemRank) * 0.75
end

local function ScoreAnalysis(profile, item, slot, bot)
  if not profile or not item then return 0, {} end
  local weights = profile.weights or {}
  local total = 0
  local details = {}

  local function add(key, label)
    local stat = tonumber(item[key] or 0) or 0
    local weight = tonumber(weights[key] or 0) or 0
    if stat > 0 and weight ~= 0 then
      local value = stat * weight
      total = total + value
      table.insert(details, { label = label, value = value })
    end
  end

  add("str", "Str")
  add("agi", "Agi")
  add("sta", "Sta")
  add("int", "Int")
  add("spi", "Spirit")
  add("defense", "Defense")
  add("dodge", "Dodge")
  add("parry", "Parry")
  add("block", "Block")
  add("blockValue", "Block Value")
  add("spell", "Spell Power")
  add("healing", "Healing")
  add("ap", "AP")
  add("rangedAP", "Ranged AP")
  add("hit", "Hit")
  add("expertise", "Expertise")
  add("crit", "Crit")
  add("haste", "Haste")
  add("arp", "ArP")
  add("mp5", "MP5")
  add("armor", "Armor")

  local socketCount = tonumber(item.socketCount or 0) or 0
  local metaSocketCount = tonumber(item.metaSocketCount or 0) or 0
  local socketValue = GetSocketScoreValue(profile)
  if socketCount > 0 and socketValue > 0 then
    local value = socketCount * socketValue
    total = total + value
    table.insert(details, { label = "Sockets", value = value })
  end
  if metaSocketCount > 0 then
    local value = metaSocketCount * (tonumber(weights.metaSocket or 4.0) or 4.0)
    total = total + value
    table.insert(details, { label = "Meta Socket", value = value })
  end

  local setBonusCount = tonumber(item.setBonusCount or 0) or 0
  if setBonusCount > 0 then
    local value = math.min(setBonusCount, 1) * (tonumber(weights.setBonus or 1.5) or 1.5)
    total = total + value
    table.insert(details, { label = "Set Bonus", value = value })
  end

  local weaponDps = tonumber(item.weaponDps or 0) or 0
  if weaponDps > 0 then
    local weaponWeight = tonumber(weights.weaponDps or 0) or 0
    if slot == "MAINHAND" then
      weaponWeight = tonumber(weights.weaponDpsMH or weights.weaponDps2H or weaponWeight) or 0
    elseif slot == "OFFHAND" then
      weaponWeight = tonumber(weights.weaponDpsOH or weaponWeight) or 0
    elseif slot == "RANGED" then
      weaponWeight = tonumber(weights.rangedWeaponDps or weaponWeight) or 0
    end

    if weaponWeight ~= 0 then
      local value = weaponDps * weaponWeight
      total = total + value
      table.insert(details, { label = "Weapon DPS", value = value })
    end
  end

  local weaponSpeed = tonumber(item.weaponSpeed or 0) or 0
  if weaponSpeed > 0 and (slot == "MAINHAND" or slot == "OFFHAND") then
    local preference = slot == "MAINHAND" and profile.speedMH or profile.speedOH
    local speedWeight = tonumber(slot == "MAINHAND" and profile.speedWeightMH or profile.speedWeightOH) or 0
    if preference and speedWeight > 0 then
      local value = 0
      if preference == "slow" then
        value = (weaponSpeed - 1.50) * speedWeight
      elseif preference == "fast" then
        value = (2.00 - weaponSpeed) * speedWeight
      end
      total = total + value
      if value > 0 then
        table.insert(details, { label = preference == "slow" and "Slow Weapon" or "Fast Weapon", value = value })
      end
    end
  end

  local shieldArmor = tonumber(item.shieldArmor or 0) or 0
  local shieldWeight = tonumber(weights.shieldArmor or 0) or 0
  if shieldArmor > 0 and shieldWeight ~= 0 then
    local value = shieldArmor * shieldWeight
    total = total + value
    table.insert(details, { label = "Shield Armor", value = value })
  end

  local gearScore = GetBotAdjustedGearScore(profile, item, slot)
  local gearScoreWeight = tonumber(weights.gearScore or 0) or 0
  if gearScore > 0 and gearScoreWeight ~= 0 then
    local value = gearScore * gearScoreWeight
    total = total + value
    local label = "GearScore"
    if profile and profile.kind == "hunter" and (slot == "RANGED" or slot == "MAINHAND" or slot == "OFFHAND") then
      label = "HunterScore"
    end
    total = total + 0 -- keep luacheck quiet in editors that dislike side-effect-only branches
    table.insert(details, { label = label, value = value })
  end

  local ilvlWeight = tonumber(weights.ilvl or 0.003) or 0.003
  if item.itemLevel and item.itemLevel > 0 and ilvlWeight > 0 then
    local value = item.itemLevel * ilvlWeight
    total = total + value
    table.insert(details, { label = "Item Level", value = value })
  end

  local armorPenalty = GetArmorPreferencePenalty(bot, item, slot)
  if armorPenalty > 0 then
    total = total - armorPenalty
  end

  table.sort(details, function(a, b) return (a.value or 0) > (b.value or 0) end)
  return total, details
end


local function ScoreComparison(profile, newItem, oldItem, displacedItem, slot, bot)
  local newScore, details = ScoreAnalysis(profile, newItem, slot, bot)
  local oldScore = 0
  if oldItem then oldScore = ScoreAnalysis(profile, oldItem, slot, bot) end
  if displacedItem then oldScore = oldScore + ScoreAnalysis(profile, displacedItem, "OFFHAND", bot) end

  local delta = newScore - oldScore
  local weights = profile.weights or {}
  local live = bot and bot.liveStats
  if not live then return newScore, oldScore, delta, details end

  local function oldValue(key)
    return (tonumber(oldItem and oldItem[key] or 0) or 0) + (tonumber(displacedItem and displacedItem[key] or 0) or 0)
  end

  local function replaceCappedContribution(key, label, before, ratingPerPoint, softCap, hardCap, postSoftFactor)
    local weight = tonumber(weights[key] or 0) or 0
    if weight == 0 or not before or not softCap then return end

    local statDelta = (tonumber(newItem and newItem[key] or 0) or 0) - oldValue(key)
    if statDelta == 0 then return end

    local after = before + (statDelta / ratingPerPoint)
    local hard = hardCap or softCap
    local post = tonumber(postSoftFactor or 0) or 0
    local function utility(value)
      value = math.max(0, math.min(value, hard))
      if value <= softCap then return value end
      return softCap + ((value - softCap) * post)
    end

    local adjusted = (utility(after) - utility(before)) * ratingPerPoint * weight
    local linear = statDelta * weight
    delta = delta + adjusted - linear
    if adjusted > 0.20 then
      table.insert(details, { label = label, value = adjusted })
    end
  end

  replaceCappedContribution("hit", "Useful Hit", tonumber(live.hit), 32.5,
    tonumber(profile.hitSoftCap or profile.hitCap), tonumber(profile.hitCap), tonumber(profile.hitPostSoftFactor or 0))
  replaceCappedContribution("expertise", "Useful Expertise", tonumber(live.expertise), 8.0,
    tonumber(profile.expertiseCap), tonumber(profile.expertiseHardCap or profile.expertiseCap), tonumber(profile.expertisePostCapFactor or 0))
  replaceCappedContribution("defense", "Defense to Cap", tonumber(live.defense), 4.92,
    tonumber(profile.defenseCap), 999, tonumber(profile.defensePostCapFactor or 0.25))
  replaceCappedContribution("haste", "Useful Haste", tonumber(live.haste), 25.5,
    tonumber(profile.hasteSoftCap), 100, tonumber(profile.hastePostSoftFactor or 0.50))

  if profile.arpScale and tonumber(live.arp) then
    local weight = tonumber(weights.arp or 0) or 0
    local statDelta = (tonumber(newItem and newItem.arp or 0) or 0) - oldValue("arp")
    if weight ~= 0 and statDelta ~= 0 then
      local before = math.max(0, math.min(100, tonumber(live.arp) or 0))
      local after = math.max(0, math.min(100, before + (statDelta / 14.0)))
      local effectiveRatingDelta = (after - before) * 14.0
      local midpoint = math.max(0, math.min(100, (before + after) * 0.5))
      local scale = 0.55 + (midpoint / 100) * 0.90
      local adjusted = effectiveRatingDelta * weight * scale
      delta = delta + adjusted - (statDelta * weight)
      if adjusted > 0.20 then
        table.insert(details, { label = "Scaling ArP", value = adjusted })
      end
    end
  end

  table.sort(details, function(a, b) return (a.value or 0) > (b.value or 0) end)
  return newScore, oldScore, delta, details
end

local function BuildReason(profile, details, scoreDelta, ilvlDelta)
  local parts = {}
  for i = 1, math.min(3, #details) do
    if details[i].value and details[i].value > 0.20 then
      table.insert(parts, details[i].label)
    end
  end

  local reason = "better weighted stats"
  if #parts > 0 then
    reason = table.concat(parts, ", ")
  end
  if profile and profile.note then
    reason = reason .. " |cff888888(" .. profile.note .. ")|r"
  end
  return reason
end

local function ItemClassLineAllowsBot(data, bot)
  if not data.classLimited then return true end
  local classId = tonumber(bot and bot.classId or 0) or 0
  local token = CLASS_TOKEN[classId]
  if token and string.find(data.classLimited, token, 1, true) then
    return true
  end

  local equipmentToken = CLASS_TOKEN[GetBotEquipmentClassId(bot)]
  if equipmentToken and string.find(data.classLimited, equipmentToken, 1, true) then
    return true
  end

  return not token and not equipmentToken
end

local function IsArmorSubtypeUsable(bot, slot, itemType, itemSubType, itemQuality)
  if not itemType or not itemSubType then return true end
  if itemType ~= "Armor" then return true end
  local classId = tonumber(bot and bot.classId or 0) or 0

  if itemSubType == "Idols" or itemSubType == "Totems" or itemSubType == "Librams" or itemSubType == "Sigils" then
    if itemSubType == "Idols" then return bot.classId == 11 end
    if itemSubType == "Totems" then return bot.classId == 7 end
    if itemSubType == "Librams" then return bot.classId == 2 end
    if itemSubType == "Sigils" then return bot.classId == 6 end
  end

  -- Jewelry, cloak, shield, relics, held-offhand are handled separately and are not armor-family checks.
  if slot == "NECK" or slot == "BACK" or slot == "FINGER1" or slot == "FINGER2"
      or slot == "TRINKET1" or slot == "TRINKET2" or slot == "RANGED" then
    return true
  end
  if itemSubType == "Shields" then
    return classId == 1 or classId == 2 or classId == 7 or classId == 16
  end

  if not ARMOR_SLOT[slot] then return true end
  local botLevel = tonumber(bot and bot.level)
  if itemSubType == "Mail" and (classId == 3 or classId == 7)
      and botLevel and botLevel > 0 and botLevel < 40 and tonumber(itemQuality or 0) ~= 7 then
    return false
  end
  local allowed = ARMOR_ALLOW[classId]
  if allowed then
    return allowed[itemSubType] == true
  end

  local preferred = CLASS_ARMOR[classId]
  if not preferred then return true end
  return itemSubType == preferred
end

local function IsWeaponUsable(bot, itemType, itemSubType, equipLoc)
  if itemType ~= "Weapon" then return true end
  if not itemSubType then return true end
  local classId = tonumber(bot and bot.classId or 0) or 0

  if equipLoc == "INVTYPE_RANGED" or equipLoc == "INVTYPE_RANGEDRIGHT" or equipLoc == "INVTYPE_THROWN" then
    if classId == 17 or classId == 19 then
      return itemSubType == "Bows"
    end
    if classId == 13 then
      return itemSubType == "Wands"
    end
    if classId == 3 then
      return itemSubType == "Bows" or itemSubType == "Guns" or itemSubType == "Crossbows"
    end
    if classId == 4 or classId == 1 then
      return itemSubType == "Thrown" or itemSubType == "Bows" or itemSubType == "Guns" or itemSubType == "Crossbows"
    end
    if classId == 5 or classId == 8 or classId == 9 then
      return itemSubType == "Wands"
    end
  end

  local allowed = WEAPON_ALLOW[classId]
  if not allowed then return true end
  return allowed[itemSubType] == true
end

local function HasTankStats(data)
  return data.hasDefense or data.hasDodge or data.hasParry or data.hasBlock
end

local function HasMeleePhysicalStats(data)
  return data.hasStr or data.hasAgi or data.hasAP or data.hasArp or data.hasExpertise
end

local function HasAnyPhysicalStats(data)
  return HasMeleePhysicalStats(data) or data.hasRangedAP
end

local function HasCasterOrHealerStats(data)
  return data.hasSpell or data.hasHealing or data.hasInt or data.hasSpi or data.hasMp5
end

local function HasAnyUsefulStat(data)
  return data.hasStr or data.hasAgi or data.hasInt or data.hasSpi or data.hasSta
      or data.hasDefense or data.hasDodge or data.hasParry or data.hasBlock
      or data.hasSpell or data.hasHealing or data.hasAP or data.hasRangedAP
      or data.hasHit or data.hasExpertise or data.hasCrit or data.hasHaste or data.hasArp or data.hasMp5
end

local function IsBadForHealer(data)
  -- Healers should not get Strength/Agility/AP/ranged AP/tank/armor pen pieces.
  -- Spell hit has no healer score, but it does not invalidate a strong hybrid caster shield/ring by itself.
  return data.hasStr or data.hasAgi or data.hasAP or data.hasRangedAP
      or data.hasDefense or data.hasDodge or data.hasParry or data.hasBlock
      or data.hasArp
end

local function IsBadForCasterDps(data)
  -- Caster/ranged spell DPS should not get physical DPS or tank pieces.
  return data.hasStr or data.hasAgi or data.hasAP or data.hasRangedAP
      or data.hasDefense or data.hasDodge or data.hasParry or data.hasBlock
      or data.hasArp
end

local function IsBadForMeleeDps(data, classId)
  -- Melee/physical DPS should not get spell/healing/mp5 pieces.
  if data.hasSpell or data.hasHealing or data.hasMp5 then return true end

  -- Pure Intellect/Spirit pieces are caster/healer gear. If the item also has real
  -- melee stats, let hybrids/hunters use it; otherwise reject it for melee.
  if (data.hasInt or data.hasSpi) and not HasMeleePhysicalStats(data) then return true end

  -- Ranged AP without melee stats is hunter/ranged gear, not rogue/warrior/DK/ret gear.
  if data.hasRangedAP and classId ~= 3 and not HasMeleePhysicalStats(data) then return true end

  return false
end

local function LooksGoodForRole(bot, slot, itemType, itemSubType, equipLoc, data)
  local role = GetRoleKind(bot)
  local classId = tonumber(bot.classId or 0) or 0

  -- Do not reject empty/plain/proc-only items too aggressively. If the tooltip scan
  -- finds no recognizable stats, fall back to ilvl + class/slot checks.
  if not HasAnyUsefulStat(data) then return true, "ilvl" end

  -- Class-specific relics.
  if itemSubType == "Idols" then return classId == 11, "druid idol" end
  if itemSubType == "Totems" then return classId == 7, "shaman totem" end
  if itemSubType == "Librams" then return classId == 2, "paladin libram" end
  if itemSubType == "Sigils" then return classId == 6, "death knight sigil" end

  if role == "tank" then
    -- Block pure caster/healer pieces for tanks unless they also have real tank stats.
    if HasCasterOrHealerStats(data) and not HasTankStats(data) and not data.hasStr and not data.hasAgi then
      return false, "caster/healer stats on tank"
    end

    if equipLoc == "INVTYPE_SHIELD" then return true, "tank shield" end
    if HasTankStats(data) then return true, "tank stats" end
    if classId == 11 and (data.hasAgi or data.hasSta) then return true, "bear stats" end
    if (classId == 1 or classId == 2 or classId == 6) and (data.hasStr and data.hasSta) then return true, "tank-ish ilvl" end
    return false, "not tank stats"
  end

  if role == "heal" then
    -- This is the main healer safety rule: no Strength/physical/tank/hit gear for healers.
    if IsBadForHealer(data) then
      return false, "wrong stats for healer"
    end

    if data.hasHealing or data.hasSpell or data.hasInt or data.hasSpi or data.hasMp5 or data.hasCrit or data.hasHaste then
      return true, "healer stats"
    end

    return false, "not healer stats"
  end

  if IsHunterLikeBot(bot) then -- Hunter / Dark Ranger physical ranged
    -- Physical ranged bots use Agility/AP/Ranged AP and common DPS ratings. Do not feed them caster/healer/tank gear.
    if data.hasSpell or data.hasHealing or data.hasMp5 or HasTankStats(data) then
      return false, "caster/tank stats on physical ranged"
    end
    if data.hasStr and not (data.hasAgi or data.hasAP or data.hasRangedAP) then
      return false, "strength-only physical ranged item"
    end
    if data.hasAgi or data.hasAP or data.hasRangedAP or data.hasHit or data.hasCrit or data.hasHaste or data.hasArp then
      return true, "physical ranged stats"
    end
    return false, "not physical ranged stats"
  end

  if role == "ranged" or classId == 5 or classId == 8 or classId == 9 or classId == 14 or classId == 18 then -- caster DPS
    -- This blocks melee/physical pieces from being suggested to ranged spell DPS.
    if IsBadForCasterDps(data) then
      return false, "physical/tank stats on caster"
    end

    if data.hasSpell or data.hasInt or data.hasSpi or data.hasHit or data.hasCrit or data.hasHaste or data.hasMp5 then
      return true, "caster stats"
    end

    return false, "not caster stats"
  end

  -- Melee/physical DPS, including rogue/warrior/DK/ret/enhancement/feral-style bots.
  -- This blocks spell power, healing, MP5, and pure caster Intellect/Spirit gear from melee.
  if IsBadForMeleeDps(data, classId) then
    return false, "caster/healer stats on melee"
  end

  if data.hasStr or data.hasAgi or data.hasAP or data.hasHit or data.hasCrit or data.hasHaste or data.hasArp then
    return true, "melee stats"
  end

  -- Some jewelry/trinkets only show generic ratings. If they reached here and do not have caster/healer stats,
  -- they are acceptable for physical DPS.
  if (data.hasHit or data.hasCrit or data.hasHaste) and not HasCasterOrHealerStats(data) then
    return true, "physical dps rating"
  end

  return false, "not melee stats"
end

local function FindBestSlot(bot, slots, itemLevel)
  local bestSlot, bestCurrent, bestDelta = nil, nil, nil
  for _, slot in ipairs(slots) do
    local current = 0
    if bot.slots and bot.slots[slot] then
      current = tonumber(bot.slots[slot].ilvl) or 0
    end
    local delta = (tonumber(itemLevel) or 0) - current
    if not bestDelta or delta > bestDelta then
      bestSlot, bestCurrent, bestDelta = slot, current, delta
    end
  end
  return bestSlot, bestCurrent or 0, bestDelta or 0
end

local function FindBestScoredSlot(bot, slots, itemAnalysis, itemLevel, itemType, itemSubType, equipLoc, profile)
  local best = nil
  for _, slot in ipairs(slots) do
    local currentEntry = 0
    local currentIlvl = 0
    local currentSlot = bot.slots and bot.slots[slot]
    if currentSlot then
      currentEntry = tonumber(currentSlot.entry or 0) or 0
      currentIlvl = tonumber(currentSlot.ilvl or 0) or 0
    end

    if currentEntry ~= tonumber(itemAnalysis.id or 0) or currentEntry == 0 then
      local currentAnalysis = nil
      if currentEntry and currentEntry > 0 then
        currentAnalysis = BuildItemAnalysis((currentSlot and currentSlot.link) or currentEntry)
      end

      local displacedAnalysis = nil
      local isFury = GetBotClassToken(bot) == "WARRIOR" and GetBotSpecToken(bot) == "FURY"
      if slot == "MAINHAND" and equipLoc == "INVTYPE_2HWEAPON" and not isFury then
        local offhandSlot = bot.slots and bot.slots.OFFHAND
        local offhandEntry = offhandSlot and (tonumber(offhandSlot.entry or 0) or 0) or 0
        if offhandEntry > 0 then
          displacedAnalysis = BuildItemAnalysis(offhandSlot.link or offhandEntry)
        end
      end

      local newScore, currentScore, scoreDelta, newDetails = ScoreComparison(profile, itemAnalysis, currentAnalysis, displacedAnalysis, slot, bot)
      if currentEntry > 0 and (not currentAnalysis or not currentAnalysis.ready) then
        currentScore = currentIlvl * ((profile.weights and profile.weights.ilvl) or 0.025)
        scoreDelta = newScore - currentScore
      end
      local ilvlDelta = (tonumber(itemLevel) or 0) - currentIlvl
      local auth = ABU.GetCachedEvaluation and ABU:GetCachedEvaluation(itemAnalysis.link, tonumber(bot.id or bot.entry or 0), slot) or nil

      local row = {
        slot = slot,
        current = currentIlvl,
        new = itemLevel or 0,
        delta = ilvlDelta,
        currentScore = currentScore,
        score = newScore,
        scoreDelta = scoreDelta,
        details = newDetails,
        gearScore = GetBotAdjustedGearScore(profile, itemAnalysis, slot),
        baseGearScore = tonumber(itemAnalysis.gearScore or 0) or 0,
        currentGearScore = currentAnalysis and GetBotAdjustedGearScore(profile, currentAnalysis, slot) or 0,
        currentBaseGearScore = currentAnalysis and (tonumber(currentAnalysis.gearScore or 0) or 0) or 0,
        weaponDps = tonumber(itemAnalysis.weaponDps or 0) or 0,
        shieldArmor = tonumber(itemAnalysis.shieldArmor or 0) or 0,
        currentHasRoleStats = HasRoleScorableStats(currentAnalysis),
        displacedOffhand = displacedAnalysis ~= nil,
        authoritative = auth,
      }

      if auth then
        row.serverValidated = auth.usable and true or false
        row.coreCurrentScore = tonumber(auth.currentScore or 0) or 0
        row.coreCandidateScore = tonumber(auth.candidateScore or 0) or 0
        row.coreDelta = row.coreCandidateScore - row.coreCurrentScore
      end

      if (not auth or auth.usable) and (not best or row.scoreDelta > best.scoreDelta or (row.scoreDelta == best.scoreDelta and row.delta > best.delta)) then
        best = row
      end
    end
  end
  return best
end

local function GetUpgradeMatches(link)
  local itemId = GetItemIdFromLink(link)
  if not itemId then return {} end

  local name, itemLink, quality, itemLevel, reqLevel, itemType, itemSubType, stackCount, equipLoc = GetItemInfo(link)
  if not equipLoc or equipLoc == "" then return {} end
  if not itemLevel or itemLevel <= 0 then return {} end

  local slots = EQUIP_TO_SLOTS[equipLoc]
  if not slots then return {} end

  EnrichAllBotsFromPaperdoll()

  local data = BuildItemAnalysis(link)
  local matches = {}
  local minIlvlDelta = tonumber(DB.minDelta) or 1
  local minScoreDelta = tonumber(DB.minScoreDelta) or 3

  for _, botId in ipairs(ABU.botOrder) do
    local bot = ABU.bots[botId]
    if bot then
      EnrichBotFromPaperdoll(bot)
      local profile, profileLabel = GetProfileForBot(bot)
      local best = FindBestScoredSlot(bot, slots, data, itemLevel, itemType, itemSubType, equipLoc, profile)

      if best then
        local classOk = ItemClassLineAllowsBot(data, bot)
        local armorOk = IsArmorSubtypeUsable(bot, best.slot, itemType, itemSubType, quality)
        local weaponOk = IsWeaponUsable(bot, itemType, itemSubType, equipLoc)
        local botLevel = tonumber(bot.level)
        local levelOk = not botLevel or botLevel <= 0 or (tonumber(reqLevel) or 0) <= botLevel
        local rejected, rejectReason = RejectByProfile(profile, bot, best.slot, data, equipLoc)

        local unknownEffect = data.hasItemEffect and (equipLoc == "INVTYPE_TRINKET" or not HasRoleScorableStats(data))
        local usefulByScore = best.scoreDelta >= minScoreDelta and best.delta >= -10
        local usefulByIlvl = not unknownEffect and best.delta >= minIlvlDelta and not HasRoleScorableStats(data) and not best.currentHasRoleStats
        local uncertainByEffect = unknownEffect and best.delta >= minIlvlDelta
        local emptySlot = (best.current or 0) <= 0
        local serverConflict = best.authoritative and (tonumber(best.coreDelta or 0) or 0) < -1 and usefulByScore
        local uncertain = uncertainByEffect or serverConflict

        if classOk and armorOk and weaponOk and levelOk and not rejected
            and (emptySlot or usefulByScore or usefulByIlvl or uncertainByEffect) then
          local reason = BuildReason(profile, best.details or {}, best.scoreDelta, best.delta)
          if uncertainByEffect then reason = "unknown proc/use effect; item level only" end
          if serverConflict then reason = reason .. " |cffffcc00(server score disagrees)|r" end
          table.insert(matches, {
            bot = bot,
            slot = best.slot,
            current = best.current,
            new = best.new,
            delta = best.delta,
            score = best.score,
            currentScore = best.currentScore,
            scoreDelta = best.scoreDelta,
            gearScore = best.gearScore,
            currentGearScore = best.currentGearScore,
            weaponDps = best.weaponDps,
            shieldArmor = best.shieldArmor,
            profile = profileLabel,
            reason = reason,
            uncertain = uncertain,
            serverValidated = best.serverValidated,
            coreDelta = best.coreDelta,
            displacedOffhand = best.displacedOffhand,
          })
        elseif DB.debug then
          Debug(string.format(
            "Rejected %s for %s: class=%s armor=%s weapon=%s rejected=%s reason=%s scoreDelta=%.1f ilvlDelta=%d profile=%s",
            tostring(name), tostring(bot.name), tostring(classOk), tostring(armorOk), tostring(weaponOk), tostring(rejected), tostring(rejectReason), tonumber(best.scoreDelta or 0), tonumber(best.delta or 0), tostring(profileLabel)
          ))
        end
      end
    end
  end

  table.sort(matches, function(a, b)
    if (a.uncertain and not b.uncertain) then return false end
    if (b.uncertain and not a.uncertain) then return true end
    local sa = tonumber(a.scoreDelta or 0) or 0
    local sb = tonumber(b.scoreDelta or 0) or 0
    if math.floor(sa * 10 + 0.5) == math.floor(sb * 10 + 0.5) then
      if a.delta == b.delta then return (a.bot.name or "") < (b.bot.name or "") end
      return (a.delta or 0) > (b.delta or 0)
    end
    return sa > sb
  end)

  if ABU.RequestAuthoritativeEvaluations then
    ABU:RequestAuthoritativeEvaluations(link, matches)
  end

  return matches
end

-- Public helper for other addons/modules. Returns the same match rows used by tooltips:
-- { bot = <bot snapshot>, slot = "HEAD", current = 200, new = 213, delta = 13, reason = "..." }
function ABU.GetUpgradeMatches(selfOrLink, maybeLink)
  local link = maybeLink or selfOrLink
  return GetUpgradeMatches(link)
end

local function AddTooltipInfo(tooltip)
  if ABU.tooltipBusy or not DB.enabled then return end
  ABU.tooltipBusy = true

  local ok, err = pcall(function()
    local _, link = tooltip:GetItem()
    if not link then return end

    local matches = GetUpgradeMatches(link)
    if #matches == 0 then
      if DB.showEmpty and ABU.syncCount > 0 then
        tooltip:AddLine(" ")
        tooltip:AddLine("|cff66ccffAshen Bot Upgrade:|r No bot upgrade found")
        tooltip:Show()
      end
      return
    end

    tooltip:AddLine(" ")
    local hasCertain = false
    for _, match in ipairs(matches) do
      if not match.uncertain then hasCertain = true break end
    end
    tooltip:AddLine(hasCertain and "|cff66ccffAshen Bot Upgrade:|r |cff00ff00YES|r" or "|cff66ccffAshen Bot Upgrade:|r |cffffcc00POSSIBLE|r")

    local maxLines = tonumber(DB.maxLines) or 6
    for i = 1, math.min(#matches, maxLines) do
      local m = matches[i]
      local bot = m.bot
      local left = string.format("%s |cffffffff%s|r", GetBotNameColored(bot), m.profile or GetBotRoleLabel(bot))
      local gearScore = tonumber(m.gearScore or 0) or 0
      local gsText = ""
      if gearScore > 0 then
        gsText = string.format("  |cffd7b46aGS %d|r", gearScore)
      end
      local right
      if m.uncertain then
        right = string.format("%s  |cffffcc00%+d ilvl, uncertain|r%s", SLOT_LABEL[m.slot] or m.slot, m.delta or 0, gsText)
      else
        local validated = m.serverValidated and "  |cff55ddffserver checked|r" or ""
        right = string.format("%s  |cff00ff00%+d ilvl|r  |cff66ff66%+0.1f score|r%s%s", SLOT_LABEL[m.slot] or m.slot, m.delta or 0, m.scoreDelta or 0, gsText, validated)
      end
      tooltip:AddDoubleLine(left, right, 1.0, 1.0, 1.0, m.uncertain and 1.0 or 0.1, m.uncertain and 0.82 or 1.0, m.uncertain and 0.1 or 0.1)
    end

    -- Extra matches are intentionally hidden without an extra gray note to keep the tooltip clean.
    tooltip:Show()
  end)

  if not ok then
    Debug("Tooltip error: " .. tostring(err))
  end

  ABU.tooltipBusy = false
end

local bagDropDown = CreateFrame("Frame", "AshenBotUpgradeBotDropDown", UIParent, "UIDropDownMenuTemplate")
local bagDropDownContext = {}

local delayedRefresh = CreateFrame("Frame", "AshenBotUpgradeDelayedRefreshFrame")
delayedRefresh:Hide()
delayedRefresh.elapsed = 0
delayedRefresh.delay = 0.65
delayedRefresh:SetScript("OnUpdate", function(self, elapsed)
  self.elapsed = self.elapsed + (elapsed or 0)
  if self.elapsed < self.delay then return end

  self.elapsed = 0
  self:Hide()

  -- Ask both snapshot sources to refresh after the paperdoll bridge has had
  -- a moment to process the equip.
  if ABU.RequestFreshSnapshots then
    ABU:RequestFreshSnapshots()
  else
    SendChatMessage(".abu refresh", "SAY")
    SendChatMessage(".botdoll syncall", "WHISPER", nil, UnitName("player"))
  end
end)

local function QueueUpgradeSnapshotRefresh()
  delayedRefresh.elapsed = 0
  delayedRefresh:Show()
end

local function SendBotDollEquip(match, item)
  if not match or not match.bot or not item then return end

  local botId = tonumber(match.bot.id or match.bot.entry or 0)
  local slotToken = BOTDOLL_SLOT_TOKEN[match.slot]
  if not botId or botId <= 0 or not slotToken then
    Print("cannot equip: missing bot id or slot token")
    return
  end

  local currentLink = GetContainerItemLink(item.bag, item.slot)
  if not currentLink then
    Print("cannot equip: that bag slot is empty now")
    return
  end

  local command = string.format(".botdoll equip %d %s %d %d", botId, slotToken, item.bag, item.slot)
  SendChatMessage(command, "WHISPER", nil, UnitName("player"))

  local botName = match.bot.name or ("Bot " .. tostring(botId))
  local slotName = SLOT_LABEL[match.slot] or match.slot or slotToken
  Print(string.format("equipping %s to %s (%s)", item.link or currentLink, botName, slotName))

  QueueUpgradeSnapshotRefresh()
end

function ABU:EquipBagUpgrade(match, bag, slot, link)
  bag = tonumber(bag)
  slot = tonumber(slot)

  if not bag or not slot then
    Print("cannot equip: missing bag slot")
    return false
  end

  local item = {
    bag = bag,
    slot = slot,
    link = link or (GetContainerItemLink and GetContainerItemLink(bag, slot)) or nil,
  }

  SendBotDollEquip(match, item)
  return true
end

local function BagDropDown_OnClick(selfOrMatch, maybeMatch, maybeItem)
  -- 3.3.5-era UIDropDownMenu builds call this as func(button, arg1, arg2, checked),
  -- but this also tolerates older/custom dropdown wrappers that omit the button.
  local match = maybeMatch
  local item = maybeItem
  if selfOrMatch and selfOrMatch.bot and not maybeItem then
    match = selfOrMatch
    item = maybeMatch
  end
  SendBotDollEquip(match, item)
end

local function BagDropDown_Initialize(self, level)
  if level ~= 1 then return end

  local info = UIDropDownMenu_CreateInfo()
  info.text = "|cff66ccffNPCBot upgrade target|r"
  info.isTitle = 1
  info.notCheckable = 1
  ABU:SetBagMenuInfoSize(info)
  UIDropDownMenu_AddButton(info, level)

  local item = bagDropDownContext.item or {}
  local matches = bagDropDownContext.matches or {}
  for i = 1, #matches do
    local match = matches[i]
    local bot = match and match.bot
    if bot then
      local classId = tonumber(bot.classId or 0) or 0
      local classHex = CLASS_HEX[classId] or "ffffffff"
      local className = match.profile or bot.className or CLASS_NAMES[classId] or "Bot"
      local slotName = SLOT_LABEL[match.slot] or match.slot or "?"
      local delta = tonumber(match.delta or 0) or 0
      local scoreDelta = tonumber(match.scoreDelta or 0) or 0
      local gearScore = tonumber(match.gearScore or 0) or 0

      info = UIDropDownMenu_CreateInfo()
      info.text = string.format(
        "|c%s%s|r  |cffffffff%s|r  |cffffffff%s|r  |cff00ff00%+d ilvl|r  |cff66ff66%+0.1f score|r  |cffd7b46aGS %d|r",
        classHex,
        bot.name or ("Bot " .. tostring(bot.id or "")),
        className,
        slotName,
        delta,
        scoreDelta,
        gearScore
      )
      info.notCheckable = 1
      info.arg1 = match
      info.arg2 = bagDropDownContext.item
      info.func = BagDropDown_OnClick
      ABU:SetBagMenuInfoSize(info)
      UIDropDownMenu_AddButton(info, level)
    end
  end

  info = UIDropDownMenu_CreateInfo()
  info.text = "|cffff8888Cancel|r"
  info.notCheckable = 1
  info.func = function() CloseDropDownMenus() end
  ABU:SetBagMenuInfoSize(info)
  UIDropDownMenu_AddButton(info, level)
end

function ABU:GetBagMenuSizeSettings()
  local scale = tonumber(DB.bagMenuScale) or 1.00
  if scale < 0.75 then scale = 0.75 end
  if scale > 1.70 then scale = 1.70 end

  -- These are the actual baseline dimensions. In v1.0.6 the math accidentally
  -- treated 1.18 as the baseline, so /abu bagmenuscale 1.18 produced no visible change.
  local fontSize = math.floor(13 * scale + 0.5)
  local rowHeight = math.floor(22 * scale + 0.5)
  local minWidth = math.floor(345 * scale + 0.5)

  if fontSize < 10 then fontSize = 10 end
  if fontSize > 22 then fontSize = 22 end
  if rowHeight < 18 then rowHeight = 18 end
  if rowHeight > 40 then rowHeight = 40 end
  if minWidth < 275 then minWidth = 275 end
  if minWidth > 650 then minWidth = 650 end

  return scale, minWidth, rowHeight, fontSize
end

function ABU:SetBagMenuInfoSize(info)
  if not info then return end
  local scale, minWidth, rowHeight = ABU:GetBagMenuSizeSettings()
  info.minWidth = minWidth
  info.textHeight = rowHeight
  info.padding = math.floor(24 * scale + 0.5)
end

function ABU:StyleBagUpgradeDropDown()
  local listFrame = _G["DropDownList1"]
  if not listFrame then return end

  local scale, minWidth, rowHeight, fontSize = ABU:GetBagMenuSizeSettings()
  local fontFile = STANDARD_TEXT_FONT or "Fonts\\FRIZQT__.TTF"

  -- Use real dimensions instead of relying on DropDownList1:SetScale(). The
  -- Blizzard dropdown code can reset the list scale while opening the menu.
  listFrame:SetScale(1)
  listFrame:SetWidth(minWidth + 32)

  local maxButtons = UIDROPDOWNMENU_MAXBUTTONS or 32
  for i = 1, maxButtons do
    local button = _G["DropDownList1Button" .. i]
    if button and button:IsShown() then
      button:SetWidth(minWidth)
      button:SetHeight(rowHeight)

      local normalText = _G[button:GetName() .. "NormalText"] or (button.GetFontString and button:GetFontString())
      local highlightText = _G[button:GetName() .. "HighlightText"]
      if normalText and normalText.SetFont then
        normalText:SetFont(fontFile, fontSize, "")
      end
      if highlightText and highlightText.SetFont then
        highlightText:SetFont(fontFile, fontSize, "")
      end
    end
  end
end

local function IsSameBagItemLink(linkA, linkB)
  if not linkA or not linkB then return false end
  if linkA == linkB then return true end

  -- Linked instances can differ by suffix/gems/unique IDs. For fallback matching,
  -- compare item IDs only.
  local idA = GetItemIdFromLink(linkA)
  local idB = GetItemIdFromLink(linkB)
  return idA and idB and idA == idB
end

local function FindBagSlotForLink(link, preferredBag, preferredSlot)
  if preferredBag and preferredSlot then
    local preferredLink = GetContainerItemLink(preferredBag, preferredSlot)
    if IsSameBagItemLink(link, preferredLink) then
      return preferredBag, preferredSlot
    end
  end

  for bag = 0, NUM_BAG_SLOTS do
    local slotCount = GetContainerNumSlots(bag)
    if slotCount and slotCount > 0 then
      for slot = 1, slotCount do
        local bagLink = GetContainerItemLink(bag, slot)
        if IsSameBagItemLink(link, bagLink) then
          return bag, slot
        end
      end
    end
  end

  return nil, nil
end

function ABU:MakeEvaluationKey(link, botId, slotToken)
  local itemString = ABU_GearScoreGetItemString(link) or tostring(link or "")
  return table.concat({ itemString, tostring(botId or 0), tostring(slotToken or "") }, "|")
end

function ABU:GetCachedEvaluation(link, botId, slotToken)
  local key = self:MakeEvaluationKey(link, botId, slotToken)
  local cached = self.evalCache[key]
  if cached and (GetTime() - (tonumber(cached.at or 0) or 0)) <= 60 then
    return cached
  end
  self.evalCache[key] = nil
  return nil
end

function ABU:RequestAuthoritativeEvaluations(link, matches, preferredBag, preferredSlot)
  if not link or not matches or #matches == 0 then return end
  local bag, slot = FindBagSlotForLink(link, preferredBag, preferredSlot)
  if bag == nil or slot == nil then return end

  local limit = math.min(#matches, tonumber(DB.maxLines) or 6, 8)
  for index = 1, limit do
    local match = matches[index]
    local botId = match and match.bot and tonumber(match.bot.id or match.bot.entry or 0) or 0
    local slotToken = match and BOTDOLL_SLOT_TOKEN[match.slot]
    if botId > 0 and slotToken then
      local key = self:MakeEvaluationKey(link, botId, match.slot)
      local cached = self.evalCache[key]
      local fresh = cached and (GetTime() - (tonumber(cached.at or 0) or 0)) <= 60
      local pendingId = self.evalPendingKeys[key]
      local pending = pendingId and self.evalPending[pendingId]
      if pending and (GetTime() - (tonumber(pending.at or 0) or 0)) > 5 then
        self.evalPending[pendingId] = nil
        self.evalPendingKeys[key] = nil
        pending = nil
      end
      if not fresh and not pending then
        local requestId = tonumber(self.evalNextRequestId or 1) or 1
        self.evalNextRequestId = requestId + 1
        if self.evalNextRequestId > 2000000000 then self.evalNextRequestId = 1 end
        self.evalPending[requestId] = {
          key = key,
          link = link,
          botId = botId,
          slot = match.slot,
          itemId = GetItemIdFromLink(link),
          at = GetTime(),
        }
        self.evalPendingKeys[key] = requestId
        SendChatMessage(string.format(".botdoll evaluate %d %s %d %d %d", botId, slotToken, bag, slot, requestId), "WHISPER", nil, UnitName("player"))
        match.serverValidationPending = true
      elseif pending then
        match.serverValidationPending = true
      elseif fresh then
        match.serverValidationPending = false
      end
    end
  end
end

function ABU:OpenUpgradeDropDownForBagItem(bag, slot, anchor)
  if not DB.enabled then return false end
  if not DB.bagMenu then return false end

  bag = tonumber(bag)
  slot = tonumber(slot)
  if not bag or not slot then return false end

  local link = GetContainerItemLink(bag, slot)
  if not link then return false end

  local resolvedBag, resolvedSlot = FindBagSlotForLink(link, bag, slot)
  if not resolvedBag or not resolvedSlot then
    Print("could not resolve that bag item")
    return false
  end

  local matches = GetUpgradeMatches(link)
  if not matches or #matches == 0 then
    Print("no cached NPCBot upgrade target for " .. tostring(link))
    return false
  end

  bagDropDownContext.item = {
    bag = resolvedBag,
    slot = resolvedSlot,
    link = link,
  }
  bagDropDownContext.matches = matches

  local scale, minWidth = ABU:GetBagMenuSizeSettings()
  if UIDropDownMenu_SetWidth then
    UIDropDownMenu_SetWidth(bagDropDown, minWidth)
  end
  if UIDropDownMenu_SetButtonWidth then
    UIDropDownMenu_SetButtonWidth(bagDropDown, minWidth)
  end

  UIDropDownMenu_Initialize(bagDropDown, BagDropDown_Initialize, "MENU")
  ToggleDropDownMenu(1, nil, bagDropDown, anchor or UIParent, 0, 0)

  if ABU.StyleBagUpgradeDropDown then
    ABU:StyleBagUpgradeDropDown()
  end

  return true
end

-- Hard override for the bag upgrade menu.
-- UIDropDownMenu in the 3.3.5 client owns its button template sizing, so the
-- /abu bagmenuscale command could save correctly but still look unchanged.
-- This popup is plain Frame/Button code, so size settings are applied directly.
ABU.bagMenuFrame = CreateFrame("Frame", "AshenBotUpgradeBagMenuFrame", UIParent)
ABU.bagMenuFrame:SetFrameStrata("TOOLTIP")
ABU.bagMenuFrame:SetToplevel(true)
ABU.bagMenuFrame:SetClampedToScreen(true)
ABU.bagMenuFrame:EnableMouse(true)
ABU.bagMenuFrame:SetMovable(true)
ABU.bagMenuFrame:RegisterForDrag("LeftButton")
ABU.bagMenuFrame:SetScript("OnDragStart", function(this)
  this:StartMoving()
end)
ABU.bagMenuFrame:SetScript("OnDragStop", function(this)
  this:StopMovingOrSizing()
  ABU:SaveBagMenuPosition()
end)
ABU.bagMenuFrame:SetBackdrop({
  bgFile = "Interface\\Tooltips\\UI-Tooltip-Background",
  edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border",
  tile = true,
  tileSize = 16,
  edgeSize = 16,
  insets = { left = 4, right = 4, top = 4, bottom = 4 },
})
ABU.bagMenuFrame:SetBackdropColor(0.05, 0.05, 0.05, 0.95)
ABU.bagMenuFrame:SetBackdropBorderColor(0.45, 0.45, 0.45, 1.0)
ABU.bagMenuFrame.buttons = {}
ABU.bagMenuFrame.dragHandle = CreateFrame("Frame", "AshenBotUpgradeBagMenuDragHandle", ABU.bagMenuFrame)
ABU.bagMenuFrame.dragHandle:SetFrameLevel(ABU.bagMenuFrame:GetFrameLevel() + 3)
ABU.bagMenuFrame.dragHandle:EnableMouse(true)
ABU.bagMenuFrame.dragHandle:RegisterForDrag("LeftButton")
ABU.bagMenuFrame.dragHandle:SetScript("OnDragStart", function(this)
  this:GetParent():StartMoving()
end)
ABU.bagMenuFrame.dragHandle:SetScript("OnDragStop", function(this)
  this:GetParent():StopMovingOrSizing()
  ABU:SaveBagMenuPosition()
end)
ABU.bagMenuFrame:Hide()
table.insert(UISpecialFrames, "AshenBotUpgradeBagMenuFrame")

function ABU:HideBagUpgradeMenu()
  if self.bagMenuFrame then
    self.bagMenuFrame:Hide()
  end
end

function ABU:SaveBagMenuPosition()
  local frame = self.bagMenuFrame
  if not frame then return end

  local left = frame:GetLeft()
  local top = frame:GetTop()
  if not left or not top then return end

  DB.bagMenuPoint = {
    x = math.floor(left + 0.5),
    y = math.floor(top + 0.5),
  }
end

function ABU:PositionBagUpgradeMenu(anchor)
  local frame = self.bagMenuFrame
  if not frame then return end

  frame:ClearAllPoints()

  if type(DB.bagMenuPoint) == "table" and DB.bagMenuPoint.x and DB.bagMenuPoint.y then
    frame:SetPoint("TOPLEFT", UIParent, "BOTTOMLEFT", tonumber(DB.bagMenuPoint.x) or 0, tonumber(DB.bagMenuPoint.y) or 0)
    return
  end

  if anchor and anchor.GetLeft then
    frame:SetPoint("TOPLEFT", anchor, "BOTTOMLEFT", 0, -4)
    return
  end

  local uiScale = UIParent:GetEffectiveScale()
  local x, y = GetCursorPosition()
  frame:SetPoint("TOPLEFT", UIParent, "BOTTOMLEFT", (x / uiScale) + 12, (y / uiScale) - 12)
end

function ABU:AcquireBagMenuButton(index)
  local frame = self.bagMenuFrame
  if not frame.buttons[index] then
    local button = CreateFrame("Button", "AshenBotUpgradeBagMenuButton" .. tostring(index), frame)
    button:SetFrameLevel(frame:GetFrameLevel() + 1)
    button.text = button:CreateFontString(nil, "OVERLAY", "GameFontNormal")
    button.text:SetPoint("LEFT", button, "LEFT", 8, 0)
    button.text:SetPoint("RIGHT", button, "RIGHT", -8, 0)
    button.text:SetJustifyH("LEFT")
    button.text:SetJustifyV("MIDDLE")

    button.highlight = button:CreateTexture(nil, "HIGHLIGHT")
    button.highlight:SetAllPoints(button)
    button.highlight:SetTexture("Interface\\QuestFrame\\UI-QuestTitleHighlight")
    button.highlight:SetBlendMode("ADD")

    button:SetScript("OnClick", function(this)
      if this.match and this.item then
        SendBotDollEquip(this.match, this.item)
      end
      ABU:HideBagUpgradeMenu()
    end)

    frame.buttons[index] = button
  end
  return frame.buttons[index]
end

function ABU:SetBagMenuRow(index, text, enabled, match, item)
  local frame = self.bagMenuFrame
  local scale, width, rowHeight, fontSize = self:GetBagMenuSizeSettings()
  local button = self:AcquireBagMenuButton(index)
  local fontFile = STANDARD_TEXT_FONT or "Fonts\\FRIZQT__.TTF"

  button:ClearAllPoints()
  button:SetPoint("TOPLEFT", frame, "TOPLEFT", 8, -8 - ((index - 1) * rowHeight))
  button:SetWidth(width)
  button:SetHeight(rowHeight)
  button.text:SetFont(fontFile, fontSize, "")
  button.text:SetText(tostring(text or ""))
  button.match = match
  button.item = item
  button:EnableMouse(enabled and true or false)
  button:Show()
end

function ABU:ShowBagUpgradeMenu(anchor)
  local frame = self.bagMenuFrame
  if not frame then return false end

  local scale, width, rowHeight, fontSize = self:GetBagMenuSizeSettings()
  local item = bagDropDownContext.item or {}
  local matches = bagDropDownContext.matches or {}
  local row = 1

  frame.anchor = anchor

  self:SetBagMenuRow(row, "|cff66ccffNPCBot upgrade target|r", false, nil, nil)
  row = row + 1

  for i = 1, #matches do
    local match = matches[i]
    local bot = match and match.bot
    if bot then
      local classId = tonumber(bot.classId or 0) or 0
      local classHex = CLASS_HEX[classId] or "ffffffff"
      local className = match.profile or bot.className or CLASS_NAMES[classId] or "Bot"
      local slotName = SLOT_LABEL[match.slot] or match.slot or "?"
      local delta = tonumber(match.delta or 0) or 0
      local scoreDelta = tonumber(match.scoreDelta or 0) or 0
      local gearScore = tonumber(match.gearScore or 0) or 0
      local text
      if match.uncertain then
        text = string.format(
          "|c%s%s|r  |cffffffff%s|r  |cffffffff%s|r  |cffffcc00%+d ilvl, uncertain proc|r  |cffd7b46aGS %d|r",
          classHex, bot.name or ("Bot " .. tostring(bot.id or "")), className, slotName, delta, gearScore)
      else
        local checked = match.serverValidated and "  |cff55ddffserver checked|r" or ""
        text = string.format(
          "|c%s%s|r  |cffffffff%s|r  |cffffffff%s|r  |cff00ff00%+d ilvl|r  |cff66ff66%+0.1f score|r  |cffd7b46aGS %d|r%s",
          classHex, bot.name or ("Bot " .. tostring(bot.id or "")), className, slotName, delta, scoreDelta, gearScore, checked)
      end
      self:SetBagMenuRow(row, text, true, match, item)
      row = row + 1
    end
  end

  self:SetBagMenuRow(row, "|cffff8888Cancel|r", true, nil, nil)

  for i = row + 1, #(frame.buttons) do
    frame.buttons[i]:Hide()
  end

  frame:SetWidth(width + 16)
  frame:SetHeight((row * rowHeight) + 16)

  if frame.dragHandle then
    frame.dragHandle:ClearAllPoints()
    frame.dragHandle:SetPoint("TOPLEFT", frame, "TOPLEFT", 0, 0)
    frame.dragHandle:SetPoint("TOPRIGHT", frame, "TOPRIGHT", 0, 0)
    frame.dragHandle:SetHeight(rowHeight + 8)
  end

  self:PositionBagUpgradeMenu(anchor)

  frame:Show()
  return true
end

function ABU:StyleBagUpgradeDropDown()
  if self.bagMenuFrame and self.bagMenuFrame:IsShown() then
    return self:ShowBagUpgradeMenu(self.bagMenuFrame.anchor)
  end
  return false
end

function ABU:OpenUpgradeDropDownForBagItem(bag, slot, anchor)
  if not DB.enabled then return false end
  if not DB.bagMenu then return false end

  bag = tonumber(bag)
  slot = tonumber(slot)
  if not bag or not slot then return false end

  local link = GetContainerItemLink(bag, slot)
  if not link then return false end

  local resolvedBag, resolvedSlot = FindBagSlotForLink(link, bag, slot)
  if not resolvedBag or not resolvedSlot then
    Print("could not resolve that bag item")
    return false
  end

  local matches = GetUpgradeMatches(link)
  if not matches or #matches == 0 then
    Print("no cached NPCBot upgrade target for " .. tostring(link))
    return false
  end

  bagDropDownContext.item = {
    bag = resolvedBag,
    slot = resolvedSlot,
    link = link,
  }
  bagDropDownContext.matches = matches

  if CloseDropDownMenus then
    CloseDropDownMenus()
  end

  return self:ShowBagUpgradeMenu(anchor)
end

local function GetBagAndSlotFromContainerButton(button)
  if not button or not button.GetID then return nil, nil end

  local slot = button:GetID()
  local parent = button:GetParent()
  local bag = parent and parent.GetID and parent:GetID() or nil

  if type(bag) ~= "number" or type(slot) ~= "number" then
    return nil, nil
  end

  return bag, slot
end

local function MaybeOpenBagUpgradeDropDown(button, mouseButton)
  if not DB.enabled or not DB.bagMenu then return end
  if mouseButton and mouseButton ~= "LeftButton" then return end
  if not IsShiftKeyDown() or IsControlKeyDown() or IsAltKeyDown() then return end

  -- Some clients call both ContainerFrameItemButton_OnModifiedClick and
  -- ContainerFrameItemButton_OnClick for the same click path. Avoid double-opening.
  local now = GetTime()
  if ABU.lastBagMenuButton == button and ABU.lastBagMenuTime and (now - ABU.lastBagMenuTime) < 0.10 then
    return
  end
  ABU.lastBagMenuButton = button
  ABU.lastBagMenuTime = now

  local bag, slot = GetBagAndSlotFromContainerButton(button)
  if not bag or not slot then return end

  ABU:OpenUpgradeDropDownForBagItem(bag, slot, button)
end

local function HookBagClickFunctions()
  if hooksecurefunc then
    if type(ContainerFrameItemButton_OnModifiedClick) == "function" then
      hooksecurefunc("ContainerFrameItemButton_OnModifiedClick", function(button, mouseButton)
        MaybeOpenBagUpgradeDropDown(button, mouseButton or "LeftButton")
      end)
    end

    if type(ContainerFrameItemButton_OnClick) == "function" then
      hooksecurefunc("ContainerFrameItemButton_OnClick", function(button, mouseButton)
        MaybeOpenBagUpgradeDropDown(button, mouseButton)
      end)
    end
  end
end

local PAPERDOLL_IDENTITY_CACHE = {}

local function CachePaperdollIdentity(bot)
  if not bot then return end
  local id = tostring(bot.entry or bot.id or "")
  if id == "" then return end

  local cached = PAPERDOLL_IDENTITY_CACHE[id] or {}
  cached.classToken = bot.paperdollClassToken or cached.classToken
  cached.specToken = bot.paperdollSpecToken or cached.specToken
  cached.roleMask = bot.paperdollRoleMask or cached.roleMask
  cached.roleLabel = bot.paperdollRoleLabel or cached.roleLabel
  cached.className = bot.className or cached.className
  cached.liveStats = bot.liveStats or cached.liveStats
  PAPERDOLL_IDENTITY_CACHE[id] = cached
end

local function RestorePaperdollIdentity(bot, cached)
  if not bot or not cached then return end

  if cached.classToken and cached.classToken ~= "" then
    bot.classToken = cached.classToken
    bot.paperdollClassToken = cached.classToken
    local classId = CLASS_TOKEN_TO_ID[cached.classToken]
    if classId then
      bot.classId = classId
      bot.className = CLASS_NAMES[classId] or cached.className or bot.className
    elseif cached.className then
      bot.className = cached.className
    end
  end

  if cached.specToken and cached.specToken ~= "" then
    bot.specToken = cached.specToken
    bot.paperdollSpecToken = cached.specToken
    local specName = SPEC_DISPLAY[cached.specToken] or cached.specToken
    local className = bot.className or CLASS_NAMES[tonumber(bot.classId or 0)] or "Bot"
    bot.spec = specName .. " " .. className
    bot.roles = bot.spec
  end

  if cached.roleMask and tonumber(cached.roleMask or 0) and tonumber(cached.roleMask or 0) > 0 then
    bot.paperdollRoleMask = tonumber(cached.roleMask) or bot.paperdollRoleMask
    bot.roleMask = bot.paperdollRoleMask
    bot.paperdollRoleLabel = cached.roleLabel or RoleTextFromMask(bot.paperdollRoleMask)
  end
  if cached.liveStats then
    bot.liveStats = cached.liveStats
  end
end

local function ClearSnapshot()
  for _, bot in pairs(ABU.bots or {}) do
    CachePaperdollIdentity(bot)
  end

  ABU.bots = {}
  ABU.botOrder = {}
  ABU.syncCount = 0
end

local function EnsureBot(id)
  id = tostring(id or "")
  if id == "" then return nil end
  if not ABU.bots[id] then
    ABU.bots[id] = { id = id, slots = {} }
    table.insert(ABU.botOrder, id)
  end
  return ABU.bots[id]
end

local function ParseAddonMessage(msg)
  if not msg or msg == "" then return end
  local p = Split(msg, "|")
  local kind = p[1]

  if kind == "S" then
    ClearSnapshot()
    ABU.lastSync = GetTime()
    return
  end

  if kind == "B" then
    local id = p[2]
    local bot = EnsureBot(id)
    if not bot then return end
    local cachedIdentity = PAPERDOLL_IDENTITY_CACHE[tostring(id or "")]
    local preservedClassToken = bot.paperdollClassToken or (cachedIdentity and cachedIdentity.classToken)
    local preservedSpecToken = bot.paperdollSpecToken or (cachedIdentity and cachedIdentity.specToken)
    local preservedRoleMask = bot.paperdollRoleMask or (cachedIdentity and cachedIdentity.roleMask)
    bot.name = p[3] or ("Bot " .. tostring(id))
    bot.classId = ToNum(p[4], 0)
    bot.className = p[5] or CLASS_NAMES[bot.classId] or "Bot"
    bot.spec = p[6] or ""
    bot.roles = p[7] or ""
    bot.serverRoleMask = ToNum(p[8], 0)
    if bot.serverRoleMask and bot.serverRoleMask > 0 then
      bot.roleMask = bot.serverRoleMask
    end
    local serverClassToken = NormalizeProfileToken(p[9])
    if serverClassToken and serverClassToken ~= "" and serverClassToken ~= "UNKNOWN" then
      bot.serverClassToken = serverClassToken
    end
    local serverSpecToken = NormalizeProfileToken(p[10])
    if serverSpecToken and serverSpecToken ~= "" and serverSpecToken ~= "DEFAULT" then
      bot.serverSpecToken = serverSpecToken
    end
    -- If the C++ paperdoll bridge has already given us real bot AI identity,
    -- preserve it over the weaker Eluna/DB role labels. This block deliberately
    -- does not call the later bridge helper because ParseAddonMessage is defined
    -- before that helper in this 3.3.5-safe single-file addon.
    local preferredClassToken = preservedClassToken or bot.serverClassToken
    if preferredClassToken then
      bot.classToken = preferredClassToken
      if preservedClassToken then
        bot.paperdollClassToken = preservedClassToken
      end
      if CLASS_TOKEN_TO_ID[preferredClassToken] then
        bot.classId = CLASS_TOKEN_TO_ID[preferredClassToken]
        bot.className = CLASS_NAMES[bot.classId] or bot.className
      end
    end
    local preferredSpecToken = preservedSpecToken or bot.serverSpecToken
    if preferredSpecToken then
      bot.specToken = preferredSpecToken
      if preservedSpecToken then
        bot.paperdollSpecToken = preservedSpecToken
      end
      local specName = SPEC_DISPLAY[preferredSpecToken] or preferredSpecToken
      local className = bot.className or CLASS_NAMES[tonumber(bot.classId or 0)] or "Bot"
      bot.spec = specName .. " " .. className
      bot.roles = bot.spec
    end
    if preservedRoleMask and tonumber(preservedRoleMask or 0) and tonumber(preservedRoleMask or 0) > 0 then
      bot.paperdollRoleMask = tonumber(preservedRoleMask) or bot.paperdollRoleMask
      bot.roleMask = bot.paperdollRoleMask
      bot.paperdollRoleLabel = RoleTextFromMask(bot.paperdollRoleMask)
    end
    if cachedIdentity then
      RestorePaperdollIdentity(bot, cachedIdentity)
    end
    return
  end

  if kind == "G" then
    local id, slot, entry, ilvl = p[2], p[3], p[4], p[5]
    local bot = EnsureBot(id)
    if not bot or not slot then return end
    bot.slots[slot] = { entry = ToNum(entry, 0), ilvl = ToNum(ilvl, 0) }
    return
  end

  if kind == "E" then
    ABU.syncCount = ToNum(p[2], #ABU.botOrder)
    ABU.lastSync = GetTime()
    Debug("Snapshot received: " .. tostring(ABU.syncCount) .. " bot(s)")
    return
  end
end

-- -----------------------------------------------------------------------------
-- NPCBotPaperdoll bridge identity sync
-- -----------------------------------------------------------------------------
-- ABU's Eluna snapshot is useful for broad, offline-ish gear data, but its role
-- labels are inferred from database fields. NPCBotPaperdollBridge already asks the
-- live bot AI for class/spec and emits BOTDOLL_SYNC/BOTDOLL_ROSTER/BOTDOLL_SLOT
-- whispers. Listen to those messages directly and let them override fuzzy DB role
-- crumbs whenever they appear.

local BOTDOLL_SLOT_TO_ABU = {
  mainhand = "MAINHAND",
  offhand = "OFFHAND",
  ranged = "RANGED",
  head = "HEAD",
  neck = "NECK",
  shoulders = "SHOULDER",
  shoulder = "SHOULDER",
  back = "BACK",
  chest = "CHEST",
  body = "SHIRT",
  shirt = "SHIRT",
  waist = "WAIST",
  legs = "LEGS",
  feet = "FEET",
  wrist = "WRIST",
  hands = "HANDS",
  finger1 = "FINGER1",
  ring1 = "FINGER1",
  finger2 = "FINGER2",
  ring2 = "FINGER2",
  trinket1 = "TRINKET1",
  trinket2 = "TRINKET2",
}

local function GetClassNameFromToken(classToken, fallbackId)
  classToken = NormalizeProfileToken(classToken)
  local id = classToken and CLASS_TOKEN_TO_ID[classToken]
  if id and CLASS_NAMES[id] then
    return CLASS_NAMES[id], id
  end
  fallbackId = tonumber(fallbackId or 0) or 0
  return CLASS_NAMES[fallbackId] or tostring(classToken or "Bot"), fallbackId
end

local function FormatPaperdollSpecLabel(classToken, specToken)
  local className = GetClassNameFromToken(classToken)
  specToken = NormalizeProfileToken(specToken)
  local specName = specToken and SPEC_DISPLAY[specToken]
  if specName then
    return specName .. " " .. tostring(className or "Bot")
  end
  return tostring(className or "Bot")
end

local function ApplyPaperdollIdentity(bot, sender, entry, gearScore, classToken, specToken, roleMask)
  if not bot then return nil end

  entry = tonumber(entry or bot.id or bot.entry or 0) or 0
  if entry > 0 then
    bot.id = tostring(entry)
    bot.entry = entry
  end

  if sender and sender ~= "" then
    bot.name = sender
  end

  if gearScore and tostring(gearScore) ~= "" then
    bot.gearScore = ToNum(gearScore, bot.gearScore or 0)
  end

  roleMask = ToNum(roleMask, 0)
  if roleMask and roleMask > 0 then
    bot.paperdollRoleMask = roleMask
    bot.roleMask = roleMask
    bot.paperdollRoleLabel = RoleTextFromMask(roleMask)
  end

  classToken = NormalizeProfileToken(classToken)
  if classToken and classToken ~= "" and classToken ~= "UNKNOWN" then
    bot.classToken = classToken
    bot.paperdollClassToken = classToken
    local className, classId = GetClassNameFromToken(classToken, bot.classId)
    if classId and classId > 0 then
      bot.classId = classId
    end
    bot.className = className or bot.className
  end

  specToken = NormalizeProfileToken(specToken)
  if specToken and specToken ~= "" and specToken ~= "DEFAULT" then
    bot.specToken = specToken
    bot.paperdollSpecToken = specToken
    bot.spec = FormatPaperdollSpecLabel(bot.classToken or classToken, specToken)
    bot.roles = bot.spec
  elseif bot.classToken then
    bot.spec = bot.className or bot.spec
  end

  bot.paperdollLinked = true
  bot.paperdollSeenAt = GetTime()
  CachePaperdollIdentity(bot)
  return bot
end

local function FindBotByName(name)
  if not name or name == "" then return nil end
  for _, botId in ipairs(ABU.botOrder or {}) do
    local bot = ABU.bots[botId]
    if bot and bot.name == name then
      return bot
    end
  end
  return nil
end

local function FindOrCreateBotByPaperdoll(sender, entry)
  entry = tonumber(entry or 0) or 0
  if entry > 0 then
    local bot = EnsureBot(tostring(entry))
    if bot then
      bot.entry = entry
      if sender and sender ~= "" then bot.name = sender end
    end
    return bot
  end
  return FindBotByName(sender)
end

local function UpdateBotDollSlot(sender, entry, slotToken, link)
  if not slotToken or not link then return end
  local bot = FindOrCreateBotByPaperdoll(sender, entry)
  if not bot then return end

  local slot = BOTDOLL_SLOT_TO_ABU[SafeLower(slotToken)]
  if not slot then return end

  local itemId = GetItemIdFromLink(link) or 0
  local _, _, _, itemLevel = GetItemInfo(link)
  bot.slots = bot.slots or {}
  local targetSlots = bot.paperdollSyncOpen and bot.paperdollPendingSlots or bot.slots
  if not targetSlots then
    targetSlots = {}
    bot.paperdollPendingSlots = targetSlots
  end
  targetSlots[slot] = {
    entry = ToNum(itemId, 0),
    ilvl = ToNum(itemLevel, targetSlots[slot] and targetSlots[slot].ilvl or 0),
    link = link,
    source = "botdoll",
  }
  bot.paperdollGearSeenAt = GetTime()
end

function ABU:ParsePaperdollSummary(message, expectedPrefix)
  local fields = {}
  for token in string.gmatch(message or "", "%S+") do
    table.insert(fields, token)
  end
  if fields[1] ~= expectedPrefix or not fields[2] then return nil end
  return fields
end

function ABU:ApplyPaperdollLiveStats(bot, fields)
  if not bot or not fields then return end
  local fieldCount = #fields
  if fieldCount >= 16 then
    bot.liveStats = bot.liveStats or {}
    bot.liveStats.hit = tonumber(fields[8])
    bot.liveStats.expertise = tonumber(fields[9])
    bot.liveStats.defense = tonumber(fields[10])
    bot.liveStats.haste = tonumber(fields[11])
    bot.liveStats.arp = tonumber(fields[12])
    bot.liveStats.crit = tonumber(fields[13])
    bot.liveStats.meleeAP = tonumber(fields[14])
    bot.liveStats.rangedAP = tonumber(fields[15])
    bot.liveStats.spellPower = tonumber(fields[16])
    bot.liveStats.at = GetTime()
  end
end

local function ParseBotDollWhisper(message, sender)
  if not message or message == "" then return false end
  if not sender or sender == "" then sender = nil end

  local levelEntry, levelValue = string.match(message, "^BOTDOLL_LEVEL%s+(%d+)%s+(%d+)$")
  if levelEntry then
    local bot = FindOrCreateBotByPaperdoll(sender, levelEntry)
    if bot then bot.level = tonumber(levelValue) or bot.level end
    return true
  end

  local altEntry, altLevel = string.match(message, "^BOTDOLL_ALTBOT_XP%s+(%d+)%s+(%d+)%s+")
  if altEntry then
    local bot = FindOrCreateBotByPaperdoll(sender, altEntry)
    if bot then bot.level = tonumber(altLevel) or bot.level end
    return true
  end

  local bulkBeginCount = string.match(message, "^BOTDOLL_BULK_BEGIN%s+(%d+)$")
  if bulkBeginCount then
    ABU.paperdollBulkSync = { expected = tonumber(bulkBeginCount) or 0, at = GetTime() }
    return true
  end

  local bulkEndCount = string.match(message, "^BOTDOLL_BULK_END%s+(%d+)$")
  if bulkEndCount then
    ABU.paperdollBulkSync = nil
    ABU.lastSync = GetTime()
    return true
  end

  local syncFields = ABU:ParsePaperdollSummary(message, "BOTDOLL_SYNC")
  if syncFields then
    local syncEntry, syncGearScore, syncClass, syncSpec, syncInGroup, syncRoles = syncFields[2], syncFields[3], syncFields[4], syncFields[5], syncFields[6], syncFields[7]
    local bot = FindOrCreateBotByPaperdoll(sender, syncEntry)
    if bot then
      ApplyPaperdollIdentity(bot, sender, syncEntry, syncGearScore, syncClass, syncSpec, syncRoles)
      ABU:ApplyPaperdollLiveStats(bot, syncFields)
      bot.paperdollSyncOpen = true
      bot.paperdollPendingSlots = {}
      bot.paperdollSlotCount = 0
      ABU.syncCount = math.max(ABU.syncCount or 0, #ABU.botOrder)
      ABU.lastSync = GetTime()
      Debug("Paperdoll sync: " .. tostring(bot.name or sender or syncEntry) .. " " .. tostring(bot.spec or ""))
    end
    return true
  end

  local rosterFields = ABU:ParsePaperdollSummary(message, "BOTDOLL_ROSTER")
  if rosterFields then
    local rosterEntry, rosterGearScore, rosterClass, rosterSpec, rosterInGroup, rosterRoles = rosterFields[2], rosterFields[3], rosterFields[4], rosterFields[5], rosterFields[6], rosterFields[7]
    local bot = FindOrCreateBotByPaperdoll(sender, rosterEntry)
    if bot then
      ApplyPaperdollIdentity(bot, sender, rosterEntry, rosterGearScore, rosterClass, rosterSpec, rosterRoles)
      ABU:ApplyPaperdollLiveStats(bot, rosterFields)
      ABU.syncCount = math.max(ABU.syncCount or 0, #ABU.botOrder)
      ABU.lastSync = GetTime()
      Debug("Paperdoll roster: " .. tostring(bot.name or sender or rosterEntry) .. " " .. tostring(bot.spec or ""))
    end
    return true
  end

  local evalRequest, evalEntry, evalSlot, evalItem, evalUsable, evalCurrent, evalCandidate, evalDisplaced = string.match(message, "^BOTDOLL_EVAL%s+(%d+)%s+(%d+)%s+(%S+)%s+(%d+)%s+(%d+)%s+(%S+)%s+(%S+)%s+(%S+)$")
  if evalRequest then
    local requestId = tonumber(evalRequest)
    local pending = requestId and ABU.evalPending[requestId]
    if pending and tonumber(evalEntry) == tonumber(pending.botId) and tonumber(evalItem) == tonumber(pending.itemId) then
      ABU.evalCache[pending.key] = {
        usable = tonumber(evalUsable or 0) == 1,
        currentScore = tonumber(evalCurrent or 0) or 0,
        candidateScore = tonumber(evalCandidate or 0) or 0,
        displacedScore = tonumber(evalDisplaced or 0) or 0,
        at = GetTime(),
      }
      ABU.evalPendingKeys[pending.key] = nil
      ABU.evalPending[requestId] = nil

      if ABU.bagMenuFrame and ABU.bagMenuFrame:IsShown() and bagDropDownContext.item and bagDropDownContext.item.link then
        bagDropDownContext.matches = GetUpgradeMatches(bagDropDownContext.item.link)
        ABU:ShowBagUpgradeMenu(ABU.bagMenuFrame.anchor)
      end
    end
    return true
  end

  local slotEntry, entrySlotToken, entrySlotMessage = string.match(message, "^BOTDOLL_SLOT_ENTRY%s+(%d+)%s+(%S+)%s+(.+)$")
  if slotEntry and entrySlotToken and entrySlotMessage then
    UpdateBotDollSlot(sender, slotEntry, entrySlotToken, entrySlotMessage)
    return true
  end

  local slotToken, slotMessage = string.match(message, "^BOTDOLL_SLOT%s+(%S+)%s+(.+)$")
  if slotToken and slotMessage then
    UpdateBotDollSlot(sender, nil, slotToken, slotMessage)
    return true
  end

  local endEntry, endSlotCount = string.match(message, "^BOTDOLL_END%s+(%d+)%s+(%d+)$")
  if endEntry then
    local bot = FindOrCreateBotByPaperdoll(sender, endEntry)
    if bot then
      if bot.paperdollSyncOpen and bot.paperdollPendingSlots then
        bot.slots = bot.paperdollPendingSlots
      end
      bot.paperdollPendingSlots = nil
      bot.paperdollSyncOpen = nil
      bot.paperdollSlotCount = ToNum(endSlotCount, bot.paperdollSlotCount or 0)
      bot.paperdollGearSeenAt = GetTime()
    end
    return true
  end

  return false
end

local paperdollRefreshFrame = CreateFrame("Frame", "AshenBotUpgradePaperdollRefreshFrame")
paperdollRefreshFrame:Hide()
paperdollRefreshFrame.elapsed = 0
paperdollRefreshFrame.delay = 0
paperdollRefreshFrame:SetScript("OnUpdate", function(self, elapsed)
  self.elapsed = self.elapsed + (elapsed or 0)
  if self.elapsed < self.delay then return end
  self:Hide()
  self.elapsed = 0
  if type(_G.NPCBotPaperdoll_RequestFullSync) == "function" then
    local ok, requested = pcall(_G.NPCBotPaperdoll_RequestFullSync)
    if ok and requested then return end
  end
  SendChatMessage(".botdoll syncall", "WHISPER", nil, UnitName("player"))
end)

function ABU:QueuePaperdollBridgeRefresh(delay)
  paperdollRefreshFrame.elapsed = 0
  paperdollRefreshFrame.delay = tonumber(delay) or 0.10
  paperdollRefreshFrame:Show()
end

function ABU:RequestFreshSnapshots()
  -- Eluna ABU snapshot: current cached item levels, including group-owned bots if enabled.
  SendChatMessage(".abu refresh", "SAY")

  -- C++ NPCBotPaperdoll bridge: live bot AI class/spec tokens and actual item links.
  if self.QueuePaperdollBridgeRefresh then
    self:QueuePaperdollBridgeRefresh(0.15)
  end
end

ABU:SetScript("OnEvent", function(self, event, ...)
  if event == "PLAYER_LOGIN" then
    if RegisterAddonMessagePrefix then
      pcall(RegisterAddonMessagePrefix, PREFIX)
    end
    HookBagClickFunctions()
    if ABU.QueuePaperdollBridgeRefresh then
      ABU:QueuePaperdollBridgeRefresh(2.00)
    end
    Print("loaded. Waiting for server bot snapshot. Use |cffffff00/abu refresh|r after logging in. Shift+LeftClick a bag item for bot equip targets.")
    return
  end

  if event == "CHAT_MSG_ADDON" then
    local prefix, msg = ...
    if prefix == PREFIX then
      ParseAddonMessage(msg)
    end
    return
  end

  if event == "CHAT_MSG_MONSTER_WHISPER" then
    local message, sender = ...
    ParseBotDollWhisper(message, sender)
    return
  end
end)

ABU:RegisterEvent("PLAYER_LOGIN")
ABU:RegisterEvent("CHAT_MSG_ADDON")
ABU:RegisterEvent("CHAT_MSG_MONSTER_WHISPER")

GameTooltip:HookScript("OnTooltipSetItem", AddTooltipInfo)
ItemRefTooltip:HookScript("OnTooltipSetItem", AddTooltipInfo)

SLASH_ASHENBOTUPGRADE1 = "/abu"
SLASH_ASHENBOTUPGRADE2 = "/ashenbotupgrade"
SlashCmdList["ASHENBOTUPGRADE"] = function(msg)
  msg = Trim(msg or "")
  local lower = SafeLower(msg)

  if lower == "" then
    Print("enabled=" .. tostring(DB.enabled) .. ", bots cached=" .. tostring(#ABU.botOrder) .. ", min ilvl delta=" .. tostring(DB.minDelta) .. ", min score delta=" .. tostring(DB.minScoreDelta) .. ", bagmenu=" .. tostring(DB.bagMenu) .. ", bagmenuscale=" .. tostring(DB.bagMenuScale) .. ", debug=" .. tostring(DB.debug))
    Print("commands: /abu on, /abu off, /abu refresh, /abu debug, /abu showempty, /abu bagmenu, /abu bagmenuscale 1.18, /abu bagmenureset, /abu delta 1, /abu scoredelta 3, /abu maxlines 8")
    return
  end

  if lower == "on" then
    DB.enabled = true
    Print("enabled")
    return
  end

  if lower == "off" then
    DB.enabled = false
    Print("disabled")
    return
  end

  if lower == "debug" then
    DB.debug = not DB.debug
    Print("debug=" .. tostring(DB.debug))
    return
  end

  if lower == "showempty" then
    DB.showEmpty = not DB.showEmpty
    Print("show empty tooltip result=" .. tostring(DB.showEmpty))
    return
  end

  if lower == "bagmenu" then
    DB.bagMenu = not DB.bagMenu
    Print("Shift+LeftClick bag item menu=" .. tostring(DB.bagMenu))
    return
  end

  if string.find(lower, "^bagmenuscale%s+") then
    local scale = tonumber(string.match(lower, "^bagmenuscale%s+([%d%.]+)$"))
    if scale and scale >= 0.75 and scale <= 1.70 then
      DB.bagMenuScale = scale
      local appliedScale, minWidth, rowHeight, fontSize = ABU:GetBagMenuSizeSettings()
      if ABU.StyleBagUpgradeDropDown then
        ABU:StyleBagUpgradeDropDown()
      end
      Print(string.format("bag item menu scale set to %.2f (width=%d, row=%d, font=%d)", appliedScale, minWidth, rowHeight, fontSize))
    else
      Print("usage: /abu bagmenuscale 1.18  (allowed 0.75 to 1.70)")
    end
    return
  end

  if lower == "bagmenureset" then
    DB.bagMenuPoint = nil
    if ABU.StyleBagUpgradeDropDown then
      ABU:StyleBagUpgradeDropDown()
    end
    Print("bag item menu position reset")
    return
  end

  if string.find(lower, "^scoredelta%s+") then
    local n = tonumber(string.match(lower, "^scoredelta%s+([%d%.]+)$"))
    if n then
      DB.minScoreDelta = n
      Print("minimum upgrade score delta set to +" .. tostring(n))
    else
      Print("usage: /abu scoredelta 3")
    end
    return
  end

  if string.find(lower, "^delta%s+") then
    local n = tonumber(string.match(lower, "^delta%s+(%d+)$"))
    if n then
      DB.minDelta = n
      Print("minimum item-level fallback delta set to +" .. n .. " item levels")
    else
      Print("usage: /abu delta 1")
    end
    return
  end

  if string.find(lower, "^maxlines%s+") then
    local n = tonumber(string.match(lower, "^maxlines%s+(%d+)$"))
    if n and n > 0 then
      DB.maxLines = n
      Print("max tooltip lines set to " .. n)
    else
      Print("usage: /abu maxlines 8")
    end
    return
  end

  if lower == "refresh" then
    -- User command: refresh both the Eluna ABU snapshot and the C++ paperdoll bridge.
    if ABU.RequestFreshSnapshots then
      ABU:RequestFreshSnapshots()
    else
      SendChatMessage(".abu refresh", "SAY")
      SendChatMessage(".botdoll syncall", "WHISPER", nil, UnitName("player"))
    end
    Print("requested server + paperdoll bridge refresh")
    return
  end

  if lower == "clear" then
    ClearSnapshot()
    Print("local bot cache cleared")
    return
  end

  Print("unknown command. Use /abu for help.")
end
