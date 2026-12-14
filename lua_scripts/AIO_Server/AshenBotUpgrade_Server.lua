--[[
  Ashen Bot Upgrade - Server Bridge for AzerothCore/ALE/Eluna
  Put this file in:
    lua_scripts/AshenBotUpgrade_Server.lua

  Required client folder:
    Interface\AddOns\AshenBotUpgrade\AshenBotUpgrade.toc
    Interface\AddOns\AshenBotUpgrade\AshenBotUpgrade.lua

  What it does:
    - Reads NPCBot ownership, class, role, and equipped item levels from DB
    - Sends a compact addon-message snapshot to the player
    - The client addon uses that snapshot to add tooltip upgrade suggestions

  Player command:
    .abu refresh
    .abu debug

  Notes:
    - Designed around Trickerer NPCBots / AzerothCore 3.3.5 table names.
    - The old/base NPCBot schema stores gear fields on characters_npcbot.
    - Gear fields may contain item_instance.guid OR item_template.entry depending on build/customization;
      this script resolves both safely.
]]

local ABU = {}

ABU.PREFIX = "ABU"           -- <= 16 chars. Must match the addon.
ABU.VERSION = "1.1.0"
ABU.CHAT_MSG_WHISPER = 7     -- Trinity/AzerothCore ChatMsg enum: WHISPER
ABU.PERIODIC_SYNC_MS = 20000 -- Periodic safety refresh. Set 0 to disable.
ABU.PERIODIC_SYNC_BATCH_MS = 1000
ABU.PERIODIC_SYNC_BATCH_SIZE = 3 -- Keep periodic refreshes off a single ALE world update tick.
ABU.DEBUG = false

-- If true, the script checks owners from the player's real group and sends bots owned by those players.
-- This matches the usual NPCBot workflow where grouped bots belong to players in the group.
ABU.INCLUDE_GROUP_MEMBER_OWNED_BOTS = true

ABU.CLASS_NAMES = {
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

ABU.CLASS_TOKENS = {
  [1] = "WARRIOR",
  [2] = "PALADIN",
  [3] = "HUNTER",
  [4] = "ROGUE",
  [5] = "PRIEST",
  [6] = "DEATHKNIGHT",
  [7] = "SHAMAN",
  [8] = "MAGE",
  [9] = "WARLOCK",
  [11] = "DRUID",
  [12] = "BM",
  [13] = "SPHYNX",
  [14] = "ARCHMAGE",
  [15] = "DREADLORD",
  [16] = "SPELLBREAKER",
  [17] = "DARK_RANGER",
  [18] = "NECROMANCER",
  [19] = "SEA_WITCH",
  [20] = "CRYPT_LORD",
}

-- Keep these in sync with src/server/game/AI/NpcBots/botcommon.h BotTalentSpecs.
ABU.SPEC_TOKENS = {
  [1] = "ARMS",
  [2] = "FURY",
  [3] = "PROTECTION",
  [4] = "HOLY",
  [5] = "PROTECTION",
  [6] = "RETRIBUTION",
  [7] = "BEASTMASTERY",
  [8] = "MARKSMANSHIP",
  [9] = "SURVIVAL",
  [10] = "ASSASSINATION",
  [11] = "COMBAT",
  [12] = "SUBTLETY",
  [13] = "DISCIPLINE",
  [14] = "HOLY",
  [15] = "SHADOW",
  [16] = "BLOOD",
  [17] = "FROST",
  [18] = "UNHOLY",
  [19] = "ELEMENTAL",
  [20] = "ENHANCEMENT",
  [21] = "RESTORATION",
  [22] = "ARCANE",
  [23] = "FIRE",
  [24] = "FROST",
  [25] = "AFFLICTION",
  [26] = "DEMONOLOGY",
  [27] = "DESTRUCTION",
  [28] = "BALANCE",
  [29] = "FERAL",
  [30] = "RESTORATION",
}

ABU.SPEC_DISPLAY = {
  ARMS = "Arms",
  FURY = "Fury",
  PROTECTION = "Protection",
  HOLY = "Holy",
  RETRIBUTION = "Retribution",
  BEASTMASTERY = "Beast Mastery",
  MARKSMANSHIP = "Marksmanship",
  SURVIVAL = "Survival",
  ASSASSINATION = "Assassination",
  COMBAT = "Combat",
  SUBTLETY = "Subtlety",
  DISCIPLINE = "Discipline",
  SHADOW = "Shadow",
  BLOOD = "Blood",
  FROST = "Frost",
  UNHOLY = "Unholy",
  ELEMENTAL = "Elemental",
  ENHANCEMENT = "Enhancement",
  RESTORATION = "Restoration",
  ARCANE = "Arcane",
  FIRE = "Fire",
  AFFLICTION = "Affliction",
  DEMONOLOGY = "Demonology",
  DESTRUCTION = "Destruction",
  BALANCE = "Balance",
  FERAL = "Feral",
}

ABU.SLOT_FIELDS = {
  { key = "MAINHAND", field = "equipMhEx" },
  { key = "OFFHAND",  field = "equipOhEx" },
  { key = "RANGED",   field = "equipRhEx" },
  { key = "HEAD",     field = "equipHead" },
  { key = "SHOULDER", field = "equipShoulders" },
  { key = "CHEST",    field = "equipChest" },
  { key = "WAIST",    field = "equipWaist" },
  { key = "LEGS",     field = "equipLegs" },
  { key = "FEET",     field = "equipFeet" },
  { key = "WRIST",    field = "equipWrist" },
  { key = "HANDS",    field = "equipHands" },
  { key = "BACK",     field = "equipBack" },
  { key = "SHIRT",    field = "equipBody" },
  { key = "FINGER1",  field = "equipFinger1" },
  { key = "FINGER2",  field = "equipFinger2" },
  { key = "TRINKET1", field = "equipTrinket1" },
  { key = "TRINKET2", field = "equipTrinket2" },
  { key = "NECK",     field = "equipNeck" },
}

ABU.metaCache = {}
ABU.itemCache = {}
ABU.lastPayload = {}
ABU.specColumn = nil
ABU.specTableChecked = false
ABU.periodicQueue = {}
ABU.periodicQueuePos = 1
ABU.nextPeriodicSyncAt = nil

local function PrintServer(msg)
  print("[AshenBotUpgrade] " .. tostring(msg))
end

local function PlayerMsg(player, msg)
  if player then
    player:SendBroadcastMessage("|cff66ccffAshenBotUpgrade:|r " .. tostring(msg))
  end
end

local function Debug(msg)
  if ABU.DEBUG then PrintServer(msg) end
end

local function IsAddonEligiblePlayer(player)
  if not player then return false end

  -- PlayerBot sessions do not run the ABU client addon. Skipping them avoids
  -- periodic DB-backed snapshots scaling with the number of PlayerBots online.
  if player.IsBot then
    local ok, isBot = pcall(player.IsBot, player)
    if ok and isBot then return false end
  end

  return true
end

local function EscapeField(v)
  v = tostring(v or "")
  v = v:gsub("|", "/")
  v = v:gsub("\n", " ")
  v = v:gsub("\r", " ")
  return v
end

local function RoleText(mask)
  mask = tonumber(mask) or 0
  local t = {}
  local function has(flag)
    if bit and bit.band then
      return bit.band(mask, flag) ~= 0
    end
    return math.floor(mask / flag) % 2 >= 1
  end

  -- Keep this in sync with src/server/game/AI/NpcBots/botcommon.h:
  -- TANK=0x1, TANK_OFF=0x2, DPS=0x4, HEAL=0x8, RANGED=0x10.
  if has(1) or has(2) then table.insert(t, "Tank") end
  if has(4) then table.insert(t, "DPS") end
  if has(8) then table.insert(t, "Heal") end
  if has(16) then table.insert(t, "Ranged") end
  if #t == 0 then return "DPS" end
  return table.concat(t, "/")
end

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

local function DefaultRoleForClass(classId)
  return CLASS_DEFAULT_ROLE[tonumber(classId or 0) or 0] or "DPS"
end

local function NormalizeRoleTextForClass(classId, roleText)
  classId = tonumber(classId or 0) or 0
  roleText = tostring(roleText or "")
  roleText = roleText:gsub("^Spec%s+%d+%s*", "")
  roleText = roleText:gsub("/+$", "")

  if roleText == "" then return DefaultRoleForClass(classId) end

  local lower = string.lower(roleText)

  -- Some NPCBot schemas store capability/flag values instead of the bot's current role.
  -- If the decoded role is impossible for the class, replace it with a safe class default.
  if string.find(lower, "heal", 1, true) and not CLASS_CAN_HEAL[classId] then
    return DefaultRoleForClass(classId)
  end

  if string.find(lower, "tank", 1, true) and not CLASS_CAN_TANK[classId] then
    return DefaultRoleForClass(classId)
  end

  return roleText
end

local function SqlNumber(v)
  return tostring(tonumber(v) or 0)
end

local function Send(player, msg)
  if not player or not msg then return end
  player:SendAddonMessage(ABU.PREFIX, msg, ABU.CHAT_MSG_WHISPER, player)
end

local function RowToTable(q, fields)
  local out = {}
  for i, name in ipairs(fields) do
    out[name] = q:GetUInt32(i - 1)
  end
  return out
end

local function QueryOneString(dbQuery, sql, colType)
  local q = dbQuery(sql)
  if not q then return nil end
  if colType == "number" then return q:GetUInt32(0) end
  return q:GetString(0)
end

local function ResolveItem(rawValue)
  local raw = tonumber(rawValue) or 0
  if raw <= 0 then return { entry = 0, ilvl = 0 } end

  if ABU.itemCache[raw] then return ABU.itemCache[raw] end

  local entry = raw

  -- Some NPCBot builds store item_instance.guid in equip* fields.
  local qi = CharDBQuery("SELECT itemEntry FROM item_instance WHERE guid = " .. raw .. " LIMIT 1")
  if qi then
    entry = qi:GetUInt32(0) or raw
  end

  -- Some builds/custom tables store item_template.entry directly.
  local qt = WorldDBQuery("SELECT ItemLevel, Quality, InventoryType, class, subclass FROM item_template WHERE entry = " .. SqlNumber(entry) .. " LIMIT 1")
  local item = { entry = entry, ilvl = 0, quality = 0, inventoryType = 0, class = 0, subclass = 0 }
  if qt then
    item.ilvl = qt:GetUInt32(0) or 0
    item.quality = qt:GetUInt32(1) or 0
    item.inventoryType = qt:GetUInt32(2) or 0
    item.class = qt:GetUInt32(3) or 0
    item.subclass = qt:GetUInt32(4) or 0
  else
    -- If the raw value was not an item_instance guid but was intended as an entry, this still fails cleanly.
    item.ilvl = 0
  end

  ABU.itemCache[raw] = item
  return item
end

local function DetectSpecColumn()
  if ABU.specTableChecked then return ABU.specColumn end
  ABU.specTableChecked = true
  ABU.specColumn = false

  local exists = CharDBQuery("SHOW TABLES LIKE 'characters_npcbot'")
  if not exists then return false end

  local q = CharDBQuery("SHOW COLUMNS FROM characters_npcbot")
  if not q then return false end

  repeat
    local col = q:GetString(0)
    local lc = string.lower(col or "")
    if lc == "spec" or lc == "talentspec" or lc == "talent_spec" or string.find(lc, "spec", 1, true) then
      ABU.specColumn = col
      return col
    end
  until not q:NextRow()

  return false
end

local function GetBotSpec(entry, classId, roleText, specId)
  specId = tonumber(specId or 0) or 0
  local specToken = ABU.SPEC_TOKENS[specId]
  if specToken then
    local specName = ABU.SPEC_DISPLAY[specToken] or specToken
    local className = ABU.CLASS_NAMES[tonumber(classId or 0) or 0] or "Bot"
    return specName .. " " .. className, specToken
  end

  local col = DetectSpecColumn()
  if col then
    local q = CharDBQuery("SELECT `" .. col .. "` FROM characters_npcbot WHERE entry = " .. SqlNumber(entry) .. " LIMIT 1")
    if q then
      local v = q:GetUInt32(0)
      local token = ABU.SPEC_TOKENS[tonumber(v or 0) or 0]
      if token then
        local specName = ABU.SPEC_DISPLAY[token] or token
        local className = ABU.CLASS_NAMES[tonumber(classId or 0) or 0] or "Bot"
        return specName .. " " .. className, token
      end
      if v and v > 0 then return "Spec " .. tostring(v) .. " " .. roleText, nil end
    end
  end
  return roleText, nil
end

local function GetBotMeta(entry)
  entry = tonumber(entry) or 0
  if ABU.metaCache[entry] then return ABU.metaCache[entry] end

  local meta = { name = "Bot " .. tostring(entry), classId = 0, race = 0 }

  local qn = WorldDBQuery("SELECT name FROM creature_template WHERE entry = " .. SqlNumber(entry) .. " LIMIT 1")
  if qn then meta.name = qn:GetString(0) or meta.name end

  local qe = WorldDBQuery("SELECT class, race FROM creature_template_npcbot_extras WHERE entry = " .. SqlNumber(entry) .. " LIMIT 1")
  if qe then
    meta.classId = qe:GetUInt32(0) or 0
    meta.race = qe:GetUInt32(1) or 0
  end

  meta.className = ABU.CLASS_NAMES[meta.classId] or ("Class " .. tostring(meta.classId))
  ABU.metaCache[entry] = meta
  return meta
end

local function GetGroupOwnerGuids(player)
  local guids = {}
  local seen = {}

  local function add(p)
    if not IsAddonEligiblePlayer(p) then return end
    local low = p:GetGUIDLow()
    if low and not seen[low] then
      seen[low] = true
      table.insert(guids, low)
    end
  end

  add(player)

  if ABU.INCLUDE_GROUP_MEMBER_OWNED_BOTS then
    local group = player:GetGroup()
    if group then
      local members = group:GetMembers()
      if members then
        for _, member in pairs(members) do
          add(member)
        end
      end
    end
  end

  return guids
end

local function BuildOwnerWhere(player)
  local guids = GetGroupOwnerGuids(player)
  if #guids == 0 then return "0" end
  local parts = {}
  for _, guid in ipairs(guids) do
    table.insert(parts, SqlNumber(guid))
  end
  return table.concat(parts, ",")
end

local function BuildBotQuery(player)
  local fields = { "entry", "owner", "roles", "spec" }
  for _, slot in ipairs(ABU.SLOT_FIELDS) do
    table.insert(fields, slot.field)
  end

  local ownerList = BuildOwnerWhere(player)
  local sql = "SELECT " .. table.concat(fields, ", ") .. " FROM characters_npcbot WHERE owner IN (" .. ownerList .. ") ORDER BY entry ASC"
  return sql, fields
end

local function BuildSnapshotMessages(player)
  local sql, fields = BuildBotQuery(player)
  local q = CharDBQuery(sql)
  local messages = {}
  local count = 0

  -- Keep the start marker stable so lastPayload can suppress unchanged periodic
  -- snapshots. The client never consumed the old timestamp field.
  table.insert(messages, "S|" .. ABU.VERSION)

  if q then
    repeat
      local row = RowToTable(q, fields)
      local entry = tonumber(row.entry) or 0
      local roles = tonumber(row.roles) or 0
      local specId = tonumber(row.spec) or 0
      local meta = GetBotMeta(entry)
      local roleLabel = NormalizeRoleTextForClass(meta.classId, RoleText(roles))
      local specLabel, specToken = GetBotSpec(entry, meta.classId, roleLabel, specId)
      specLabel = NormalizeRoleTextForClass(meta.classId, specLabel)
      local classToken = ABU.CLASS_TOKENS[meta.classId] or ""

      count = count + 1
      table.insert(messages, table.concat({
        "B",
        EscapeField(entry),
        EscapeField(meta.name),
        EscapeField(meta.classId),
        EscapeField(meta.className),
        EscapeField(specLabel),
        EscapeField(roleLabel),
        EscapeField(roles),
        EscapeField(classToken),
        EscapeField(specToken or ""),
      }, "|"))

      for _, slot in ipairs(ABU.SLOT_FIELDS) do
        local rawItem = tonumber(row[slot.field]) or 0
        local item = ResolveItem(rawItem)
        table.insert(messages, table.concat({
          "G",
          EscapeField(entry),
          EscapeField(slot.key),
          EscapeField(item.entry or 0),
          EscapeField(item.ilvl or 0),
        }, "|"))
      end
    until not q:NextRow()
  end

  table.insert(messages, "E|" .. tostring(count))
  return messages, count
end

function ABU.SendSnapshot(player, force)
  if not IsAddonEligiblePlayer(player) then return end

  local ok, messages, count = pcall(BuildSnapshotMessages, player)
  if not ok then
    PrintServer("Snapshot failed for " .. tostring(player:GetName()) .. ": " .. tostring(messages))
    PlayerMsg(player, "server snapshot failed. Check worldserver console for details.")
    return
  end

  local payload = table.concat(messages, "#")
  local guid = player:GetGUIDLow()
  if not force and ABU.lastPayload[guid] == payload then
    return
  end
  ABU.lastPayload[guid] = payload

  for _, msg in ipairs(messages) do
    Send(player, msg)
  end

  Debug("Sent " .. tostring(count) .. " bot(s) to " .. tostring(player:GetName()))
end

local function OnLogin(event, player)
  ABU.SendSnapshot(player, true)
end

local function OnMapChange(event, player)
  ABU.SendSnapshot(player, false)
end

local function OnSave(event, player)
  ABU.SendSnapshot(player, false)
end

local function OnCommand(event, player, command, chatHandler)
  command = tostring(command or "")
  local lower = string.lower(command)

  if lower == "abu" or lower == "abu refresh" then
    ABU.SendSnapshot(player, true)
    PlayerMsg(player, "sent fresh bot upgrade snapshot.")
    return false
  end

  if lower == "abu debug" then
    ABU.DEBUG = not ABU.DEBUG
    PlayerMsg(player, "server debug = " .. tostring(ABU.DEBUG))
    return false
  end
end

local function PeriodicSync(eventId, delay, repeats)
  if ABU.periodicQueuePos > #ABU.periodicQueue then
    local now = os.time()
    if ABU.nextPeriodicSyncAt and now < ABU.nextPeriodicSyncAt then return end

    ABU.nextPeriodicSyncAt = now + math.max(1, math.ceil(ABU.PERIODIC_SYNC_MS / 1000))
    ABU.periodicQueue = {}
    ABU.periodicQueuePos = 1

    local players = GetPlayersInWorld()
    if players then
      for _, player in pairs(players) do
        if IsAddonEligiblePlayer(player) then
          table.insert(ABU.periodicQueue, player:GetGUIDLow())
        end
      end
    end
  end

  -- Periodic safety sync is intentionally batched so one ALE world update does
  -- not build and send snapshots for every online client at once.
  local sent = 0
  while sent < ABU.PERIODIC_SYNC_BATCH_SIZE and ABU.periodicQueuePos <= #ABU.periodicQueue do
    local guid = ABU.periodicQueue[ABU.periodicQueuePos]
    ABU.periodicQueuePos = ABU.periodicQueuePos + 1

    local player = GetPlayerByGUID(guid)
    if IsAddonEligiblePlayer(player) then
      ABU.SendSnapshot(player, false)
      sent = sent + 1
    end
  end
end

RegisterPlayerEvent(3, OnLogin)      -- PLAYER_EVENT_ON_LOGIN
RegisterPlayerEvent(25, OnSave)      -- PLAYER_EVENT_ON_SAVE
RegisterPlayerEvent(28, OnMapChange) -- PLAYER_EVENT_ON_MAP_CHANGE
RegisterPlayerEvent(42, OnCommand)   -- PLAYER_EVENT_ON_COMMAND

if ABU.PERIODIC_SYNC_MS and ABU.PERIODIC_SYNC_MS > 0 then
  ABU.nextPeriodicSyncAt = os.time() + math.max(1, math.ceil(ABU.PERIODIC_SYNC_MS / 1000))
  CreateLuaEvent(PeriodicSync, ABU.PERIODIC_SYNC_BATCH_MS, 0)
end

PrintServer("Loaded v" .. ABU.VERSION .. ". Prefix=" .. ABU.PREFIX)
