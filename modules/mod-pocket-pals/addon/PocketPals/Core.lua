local ADDON_NAME, ns = ...

local Controller = {}
ns.Controller = Controller

local DEFAULT_SETTINGS = {
    sound = true,
    showLauncher = true,
    practiceFallback = true,
    scale = 1.00,
    point = "CENTER",
    relativePoint = "CENTER",
    x = 0,
    y = 0,
}

local state = {
    serverProfile = {
        active = nil, wins = 0, losses = 0, captures = 0,
        seals = 0, rank = 1, owned = {}, team = {}, pendingCount = 0, practice = false,
    },
    profileRequest = nil,
    expectedPets = 0,
    receivedPets = 0,
    battle = nil,
    pendingBegin = nil,
    pendingSnapshot = nil,
    pendingTurn = nil,
    turnClock = nil,
    potionRequest = nil,
    potionKind = nil,
    potionSpecies = nil,
    potionOutside = false,
    potionRows = {},
    potionContext = nil,
    potionBattleId = nil,
    potionBattleRevision = nil,
    gearRequest = nil,
    gearContext = nil,
    gearRows = {},
    learnQueue = {},
    learning = nil,
    learningRequest = nil,
    evolutionRequest = nil,
    pendingEnd = nil,
    captureRevealBattleId = nil,
    battleStartRequest = nil,
    battleStartDeadline = nil,
    battleActionRequest = nil,
    battleSyncRequest = nil,
    hasEnteredWorld = false,
    worldTransition = false,
    recoveryBattleId = nil,
    reconnectAt = nil,
    recoveryDeadline = nil,
    recoverySyncSent = false,
    recoveryStateReceived = false,
    recoveryStateRevision = nil,
    recoveryTurnReceived = false,
    recoveryTurnRevision = nil,
    recoveryMovesPendingSpecies = nil,
    recoveryProfileRetried = false,
}

local PresentNextLearning

local function Print(message)
    if DEFAULT_CHAT_FRAME then
        DEFAULT_CHAT_FRAME:AddMessage("|cff8dd7ffPocketPals:|r " .. tostring(message))
    end
end

local function Boolean(value)
    return value and true or false
end

local function Number(value, fallback)
    local number = tonumber(value)
    if number == nil then return fallback or 0 end
    return number
end

local function FormatDuration(seconds)
    seconds = math.max(0, math.ceil(Number(seconds)))
    return string.format("%d:%02d", math.floor(seconds / 60), seconds % 60)
end

local function CleanServerText(text)
    text = tostring(text or "The server could not complete that request.")
    text = string.gsub(text, "[\r\n]", " ")
    if #text > 180 then text = string.sub(text, 1, 180) end
    return text
end

local function InitializeSettings()
    if type(PocketPalsSettings) ~= "table" then
        PocketPalsSettings = {}
    end
    for key, value in pairs(DEFAULT_SETTINGS) do
        if PocketPalsSettings[key] == nil then
            PocketPalsSettings[key] = value
        end
    end
    PocketPalsSettings.scale = math.max(0.75, math.min(1.25, Number(PocketPalsSettings.scale, 1)))
end

local function GetSettings()
    if type(PocketPalsSettings) ~= "table" then InitializeSettings() end
    return PocketPalsSettings
end

local function CopyStatuses(major, majorTurns, shield, buff, slow, resist, packedVolatile)
    major = string.lower(tostring(major or "none"))
    if major == "-" or not ns.GetMajorStatus or not ns.GetMajorStatus(major) then major = "none" end
    local packed = {}
    for value in string.gmatch(tostring(packedVolatile or ""), "([^,]+)") do
        packed[#packed + 1] = Number(value)
    end
    return {
        major = major,
        majorTurns = Number(majorTurns),
        shield = Number(shield),
        buff = Number(buff),
        slow = Number(slow),
        resist = Number(resist),
        attackDown = packed[1] or 0,
        haste = packed[2] or 0,
        accuracyDown = packed[3] or 0,
        stun = packed[4] or 0,
        emberWard = packed[5] or 0,
        thorns = packed[6] or 0,
        overclock = packed[7] or 0,
        protected = packed[8] or 0,
        evading = packed[9] or 0,
        priority = packed[10] or 0,
        delayedMoveId = packed[11] or 0,
    }
end

local function CopyMoveList(source, fallback)
    local result = {}
    local selected = source or fallback
    for index = 1, 4 do
        local moveId = selected and selected[index]
        if moveId and moveId ~= "none" and ns.GetMove(moveId) then result[index] = moveId
        end
    end
    return result
end

local function FindOwnedByDisplaySpecies(speciesId)
    local direct = state.serverProfile.owned[speciesId]
    if direct then return direct end
    for _, record in pairs(state.serverProfile.owned or {}) do
        if record.form == speciesId then return record end
    end
    return nil
end

local function BuildServerUnit(speciesId, level, hp, maximum, mp, maximumMP, major, majorTurns, shield, buff, slow, resist, owner, packedVolatile)
    local species = ns.GetCreature(speciesId)
    if not species then return nil end
    level = math.max(1, Number(level, 1))
    local growth = level - 1
    local maxMana = math.max(1, Number(maximumMP, 40 + growth * 4))
    local ownedRecord = owner == "P" and FindOwnedByDisplaySpecies(speciesId) or nil
    return {
        owner = owner,
        id = speciesId,
        name = species.name,
        type = species.type,
        level = level,
        hp = math.max(0, Number(hp)),
        maxHP = math.max(1, Number(maximum, species.baseStats.maxHP)),
        mp = math.max(0, math.min(maxMana, Number(mp, maxMana))),
        maxMP = maxMana,
        attack = species.baseStats.attack + (growth * 2),
        defense = species.baseStats.defense + (growth * 2),
        speed = species.baseStats.speed + growth,
        moves = CopyMoveList(ownedRecord and ownedRecord.moves, species.moves),
        statuses = CopyStatuses(major, majorTurns, shield, buff, slow, resist, packedVolatile),
    }
end

local function ParsePackedPets(text, profile)
    for row in string.gmatch(tostring(text or ""), "([^,]+)") do
        local speciesId, level, xp = string.match(row, "^([^:]+):([^:]+):([^:]+)$")
        if speciesId and ns.GetCreature(speciesId) then
            profile.owned[speciesId] = { id = speciesId, level = Number(level, 1), xp = Number(xp) }
        end
    end
end

local function RefreshAll()
    if ns.UI and ns.UI.RefreshAll then ns.UI:RefreshAll() end
end

local function ClearPotionRequest()
    state.potionRequest, state.potionKind, state.potionSpecies = nil, nil, nil
    state.potionOutside, state.potionRows, state.potionContext = false, {}, nil
    state.potionBattleId, state.potionBattleRevision = nil, nil
end

local function ResetTransientRequestsForWorldChange(preservePracticeAnimations)
    state.profileRequest = nil
    state.expectedPets, state.receivedPets = 0, 0
    state.pendingBegin, state.pendingSnapshot, state.pendingTurn, state.pendingEnd = nil, nil, nil, nil
    state.captureRevealBattleId = nil
    state.turnClock = nil
    state.battleStartRequest, state.battleStartDeadline = nil, nil
    state.battleActionRequest = nil
    state.battleSyncRequest = nil
    state.recoveryStateReceived = false
    state.recoveryStateRevision = nil
    state.recoveryTurnReceived = false
    state.recoveryTurnRevision = nil
    state.recoveryMovesPendingSpecies = nil
    state.recoveryProfileRetried = false
    ClearPotionRequest()
    state.gearRequest, state.gearContext, state.gearRows = nil, nil, {}
    state.learnQueue, state.learning, state.learningRequest = {}, nil, nil
    state.evolutionRequest = nil

    if ns.UI then
        if not preservePracticeAnimations and ns.UI.ClearAnimations then ns.UI:ClearAnimations() end
        if ns.UI.ResetTransientOverlays then
            ns.UI:ResetTransientOverlays()
        else
            if ns.UI.HideItemPicker then ns.UI:HideItemPicker() end
            if ns.UI.HideLearning then ns.UI:HideLearning() end
            if ns.UI.HideOffer then ns.UI:HideOffer() end
        end
    end
end

local function ClearServerBattleState(message, deferRefresh, replacePractice)
    local preservingPractice = state.battle and state.battle.practice and not replacePractice

    if not preservingPractice then state.battle = nil end
    state.pendingBegin, state.pendingSnapshot, state.pendingTurn, state.pendingEnd = nil, nil, nil, nil
    state.captureRevealBattleId = nil
    state.turnClock = nil
    state.battleStartRequest, state.battleStartDeadline = nil, nil
    state.battleActionRequest = nil
    state.battleSyncRequest = nil
    state.recoveryBattleId, state.recoveryDeadline, state.recoverySyncSent = nil, nil, false
    state.recoveryStateReceived = false
    state.recoveryStateRevision = nil
    state.recoveryTurnReceived = false
    state.recoveryTurnRevision = nil
    state.recoveryMovesPendingSpecies = nil
    state.recoveryProfileRetried = false
    if not state.potionOutside then ClearPotionRequest() end

    if ns.UI then
        if not preservingPractice and ns.UI.ClearAnimations then ns.UI:ClearAnimations() end
        if ns.UI.HideItemPicker and not state.potionOutside then ns.UI:HideItemPicker() end
        if message and not preservingPractice and ns.UI.ClearLog then ns.UI:ClearLog(message) end
    end
    if not deferRefresh then RefreshAll() end
    return not preservingPractice
end

local function ConfirmServerBattle(battleId)
    if not battleId then return end
    if state.recoveryBattleId == battleId then
        state.recoveryBattleId, state.recoveryDeadline, state.recoverySyncSent = nil, nil, false
        state.battleSyncRequest = nil
        state.recoveryStateReceived = false
        state.recoveryStateRevision = nil
        state.recoveryTurnReceived = false
        state.recoveryTurnRevision = nil
        state.recoveryMovesPendingSpecies = nil
        state.recoveryProfileRetried = false
    end
    if state.battle and state.battle.id == battleId then state.battle.recovering = nil end
end

local function MaybeConfirmServerBattle(battleId)
    if state.recoveryBattleId ~= battleId or not state.recoveryStateReceived or not state.recoveryTurnReceived or
        state.recoveryStateRevision ~= state.recoveryTurnRevision or state.recoveryMovesPendingSpecies then return false end
    ConfirmServerBattle(battleId)
    return true
end

local function ScheduleReconnect(delay)
    state.reconnectAt = GetTime() + math.max(0, Number(delay))
end

local function PlayFeedback(sound)
    local settings = GetSettings()
    if settings.sound and type(PlaySound) == "function" then
        pcall(PlaySound, sound or "igMainMenuOptionCheckBoxOn")
    end
end

local function PlayBattleEventSound(event)
    if not event then return end
    if event.kind == "TICK" then
        local status = ns.GetMajorStatus and ns.GetMajorStatus(event.status)
        if ns.PlayPocketSound then ns.PlayPocketSound(status and status.sound, "igQuestFailed") end
        return
    elseif event.kind == "ITEM" then
        local failed = event.success == false or
            (event.success == nil and Number(event.hpRestore) <= 0 and Number(event.mpRestore) <= 0)
        if failed then
            PlayFeedback("igQuestFailed")
        elseif ns.PlayPocketSound then
            ns.PlayPocketSound("Sound\\Spells\\natureimpact.ogg", "igMainMenuOptionCheckBoxOn")
        end
        return
    elseif event.kind == "SWAP" then
        PlayFeedback("igCharacterInfoTab")
        return
    elseif event.kind ~= "MOVE" then
        return
    end
    local blocked = event.hit == false and (event.effect == "stunned" or event.effect == "stun" or
        event.effect == "sleep" or event.effect == "freeze" or event.effect == "paralysis" or event.effect == "wake")
    if blocked or event.move == "flail" then
        PlayFeedback("igQuestFailed")
        return
    end
    local move = ns.GetMove(event.move)
    local visual = move and move.visual or nil
    if visual and visual.sound and ns.PlayPocketSound then
        ns.PlayPocketSound(visual.sound, "igAbilityIconZoomIn")
        return
    end
    if visual and visual.style == "self" then
        PlayFeedback("igMainMenuOptionCheckBoxOn")
    elseif visual and visual.style == "contact" then
        PlayFeedback("igQuestListOpen")
    else
        PlayFeedback("igAbilityIconZoomIn")
    end
end

local function IsPracticeAllowed()
    return GetSettings().practiceFallback and (not ns.Protocol or ns.Protocol:IsPractice())
end

local function RequireActive(profile)
    if not profile or not profile.active or not profile.owned or not profile.owned[profile.active] then
        Print("Choose a starter or active pal first.")
        if ns.UI then ns.UI:Show("collection") end
        return false
    end
    return true
end

local function HasFeature(feature)
    return ns.Protocol and ns.Protocol:IsOnline() and ns.Protocol.features and ns.Protocol.features[feature]
end

function Controller:GetSettings()
    return GetSettings()
end

function Controller:GetServerStatus()
    if not ns.Protocol then return "practice", "PBAT1 protocol did not load" end
    return ns.Protocol:GetState()
end

function Controller:GetProfile()
    if ns.Protocol and ns.Protocol:IsOnline() then
        return state.serverProfile
    end
    return ns.LocalBattle:GetProfile()
end

function Controller:GetBattle()
    return state.battle
end

function Controller:IsBattleStartPending()
    return state.battleStartRequest ~= nil
end

function Controller:IsBattleRecovering()
    local protocolChecking = ns.Protocol and ns.Protocol.GetState and ns.Protocol:GetState() == "checking"
    return state.worldTransition or state.reconnectAt ~= nil or protocolChecking or
        state.recoveryBattleId ~= nil or state.pendingBegin ~= nil or
        (state.battle and state.battle.recovering == true) or false
end

function Controller:GetTurnCountdown()
    local battle = state.battle
    local clock = state.turnClock
    if not battle or battle.practice or battle.over or not clock or clock.battleId ~= battle.id then
        return nil, nil, false
    end
    local remaining = math.max(0, (tonumber(clock.expiresAt) or 0) - GetTime())
    return remaining, math.max(0, tonumber(clock.duration) or 0), remaining <= 0
end

function Controller:CanSubmitBattleAction(battle)
    battle = battle or state.battle
    if not battle or battle.over or battle.locked or self:IsBattleRecovering() then return false end
    if battle.practice then return true end
    if state.turnClock and state.turnClock.battleId == battle.id and
        state.turnClock.revision ~= battle.revision then return false end
    local _, _, expired = self:GetTurnCountdown()
    return not expired
end

function Controller:SetSetting(key, value)
    if DEFAULT_SETTINGS[key] == nil then return end
    local settings = GetSettings()
    settings[key] = Boolean(value)
    if key == "showLauncher" and self.launcher then
        if settings.showLauncher then self.launcher:Show() else self.launcher:Hide() end
    end
    RefreshAll()
end

function Controller:AdjustScale(delta)
    local settings = GetSettings()
    settings.scale = math.max(0.75, math.min(1.25, settings.scale + Number(delta)))
    if ns.UI and ns.UI.frame then ns.UI.frame:SetScale(settings.scale) end
    RefreshAll()
end

function Controller:SaveWindowPosition()
    if not ns.UI or not ns.UI.frame then return end
    local point, _, relativePoint, x, y = ns.UI.frame:GetPoint(1)
    local settings = GetSettings()
    settings.point = point or "CENTER"
    settings.relativePoint = relativePoint or point or "CENTER"
    settings.x = Number(x)
    settings.y = Number(y)
end

function Controller:RestoreWindow()
    if not ns.UI or not ns.UI.frame then return end
    local settings = GetSettings()
    ns.UI.frame:ClearAllPoints()
    ns.UI.frame:SetPoint(settings.point or "CENTER", UIParent, settings.relativePoint or "CENTER", Number(settings.x), Number(settings.y))
    ns.UI.frame:SetScale(settings.scale or 1)
end

function Controller:ChooseStarter(speciesId)
    if not ns.GetCreature(speciesId) then return end
    if ns.Protocol and ns.Protocol:IsOnline() then
        ns.Protocol:Request("STARTER", speciesId)
        if ns.UI then ns.UI:AddLog("Registering " .. ns.GetCreature(speciesId).name .. " with the server...") end
    elseif IsPracticeAllowed() then
        ns.LocalBattle:ChooseStarter(speciesId)
        PlayFeedback()
        RefreshAll()
    else
        Print("Practice fallback is disabled and the PocketPals server is unavailable.")
    end
end

function Controller:SetActive(speciesId)
    local profile = self:GetProfile()
    if not profile or not profile.owned or not profile.owned[speciesId] then
        Print("You have not captured that pal.")
        return
    end
    if ns.Protocol and ns.Protocol:IsOnline() then
        ns.Protocol:Request("ACTIVE", speciesId)
    elseif IsPracticeAllowed() then
        ns.LocalBattle:SetActive(speciesId)
        PlayFeedback()
        RefreshAll()
    else
        Print("Practice fallback is disabled.")
    end
end

function Controller:SetTeamSlot(slot, speciesId)
    local profile = self:GetProfile()
    slot = math.floor(Number(slot))
    if slot < 1 or slot > 5 or not profile or not profile.owned or not profile.owned[speciesId] then
        Print("Choose an owned Pal and a team slot from 1 through 5.")
        return
    end
    if ns.Protocol and ns.Protocol:IsOnline() then
        ns.Protocol:Request("TEAMSET", tostring(slot), speciesId)
    elseif IsPracticeAllowed() and ns.LocalBattle and ns.LocalBattle.SetTeamSlot then
        ns.LocalBattle:SetTeamSlot(slot, speciesId)
        PlayFeedback()
        RefreshAll()
    end
end

function Controller:Evolve(speciesId, targetSpeciesId)
    if state.evolutionRequest then
        Print("An evolution request is already being processed.")
        return
    end
    local profile = self:GetProfile()
    local record = profile and profile.owned and profile.owned[speciesId]
    local currentSpeciesId = ns.GetDisplaySpeciesId and ns.GetDisplaySpeciesId(speciesId, record) or speciesId
    local choices = ns.GetEvolutions and ns.GetEvolutions(currentSpeciesId) or {}
    local evolution = ns.GetEvolution and ns.GetEvolution(currentSpeciesId, targetSpeciesId)
    if #choices > 1 and not targetSpeciesId then
        Print("Choose an evolution form first.")
        if ns.UI and ns.UI.ShowEvolutionChoices then ns.UI:ShowEvolutionChoices(speciesId) end
        return
    end
    if not record or not evolution then
        Print("That pal has no available evolution.")
        return
    end
    if (record.level or 1) < (evolution.level or 40) then
        Print("That pal must reach level " .. tostring(evolution.level or 40) .. " first.")
        return
    end
    if ns.Protocol and ns.Protocol:IsOnline() and HasFeature("evolution") then
        if #choices > 1 and not HasFeature("branchEvolution") then
            Print("This server needs the branching-evolution PocketPals update.")
            return
        end
        state.evolutionRequest = ns.Protocol:Request("EVOLVE", speciesId, evolution.to)
    elseif IsPracticeAllowed() and ns.LocalBattle and ns.LocalBattle.Evolve then
        local ok, fromSpecies, toSpecies = ns.LocalBattle:Evolve(speciesId, evolution.to)
        if ok and ns.UI then
            ns.UI:ShowEvolution({ base = speciesId, from = fromSpecies, to = toSpecies, level = record.level, practice = true })
        end
        RefreshAll()
    else
        Print("Evolution is unavailable on this server.")
    end
end

local function StartPractice(mode)
    if ns.UI then
        ns.UI:ClearAnimations()
        ns.UI:ClearLog("Preparing a practice encounter...")
    end
    local ok, result = ns.LocalBattle:Start(mode)
    if not ok then
        Print(result or "Could not start a practice battle.")
        return false
    end
    state.battle = result
    state.turnClock = nil
    state.battle.entering = true
    state.battle.locked = true
    if ns.UI then
        ns.UI:ClearLog()
        ns.UI:AddLog("The contenders enter the battlefield...")
        ns.UI:Show("battle")
        ns.UI:RefreshBattle(true)
        ns.UI:QueueAnimation({
            kind = "ENTRANCE", battleId = result.id, revision = -1, sequence = 0,
            playerName = result.player and result.player.name or "Your Pal",
            enemyName = result.enemy and result.enemy.name or "Opponent",
            practice = true,
        })
    end
    PlayFeedback("igQuestListOpen")
    return true
end

local function CanRequestBattleStart()
    if Controller:IsBattleRecovering() then
        Print("PocketPals is reconciling the previous battle with the server. Please wait a moment.")
        return false
    end
    if state.battle and not state.battle.over then
        Print("A PocketPals battle is already active.")
        return false
    end
    if state.battleStartRequest then
        Print("A PocketPals encounter request is already pending.")
        return false
    end
    return true
end

function Controller:StartWild()
    if not CanRequestBattleStart() then return end
    local profile = self:GetProfile()
    if not RequireActive(profile) then return end
    if ns.Protocol and ns.Protocol:IsOnline() then
        if not HasFeature("wild") then
            Print("Wild PocketPals battles are disabled on this server.")
            return
        end
        state.battleStartRequest = ns.Protocol:Request("START", "WILD")
        if state.battleStartRequest then
            state.battleStartDeadline = GetTime() + 5
            if ns.UI then
                ns.UI:AddLog("Searching for a wild pal...")
                ns.UI:RefreshBattle(false)
            end
        end
    elseif IsPracticeAllowed() then
        StartPractice("WILD")
    else
        Print("The server is unavailable and practice fallback is disabled.")
    end
end

function Controller:StartTrainer()
    if not CanRequestBattleStart() then return end
    local profile = self:GetProfile()
    if not RequireActive(profile) then return end
    if ns.Protocol and ns.Protocol:IsOnline() then
        if not HasFeature("trainer") then
            Print("Trainer PocketPals battles are disabled on this server.")
            return
        end
        state.battleStartRequest = ns.Protocol:Request("START", "TRAINER", tostring(math.max(1, Number(profile.rank, 1))))
        if state.battleStartRequest then
            state.battleStartDeadline = GetTime() + 5
            if ns.UI then
                ns.UI:AddLog("Looking for a trainer battle...")
                ns.UI:RefreshBattle(false)
            end
        end
    elseif IsPracticeAllowed() then
        StartPractice("TRAINER")
    else
        Print("The server is unavailable and practice fallback is disabled.")
    end
end

function Controller:ChallengeTarget()
    if not CanRequestBattleStart() then return end
    if not ns.Protocol or not ns.Protocol:IsOnline() then
        Print("Player challenges require the PocketPals server module.")
        return
    end
    if not HasFeature("pvp") then
        Print("PocketPals PvP is disabled on this server.")
        return
    end
    if not UnitExists("target") or not UnitIsPlayer("target") or UnitIsUnit("target", "player") then
        Print("Select a nearby player before sending a challenge.")
        return
    end
    ns.Protocol:Request("CHALLENGE")
    if ns.UI then ns.UI:AddLog("Challenge sent to " .. (UnitName("target") or "your target") .. ".") end
end

function Controller:AcceptOffer(offerId)
    if not CanRequestBattleStart() then return end
    if ns.Protocol and ns.Protocol:IsOnline() and offerId then
        state.battleStartRequest = ns.Protocol:Request("ACCEPT", offerId)
        if state.battleStartRequest then state.battleStartDeadline = GetTime() + 5 end
    end
    if ns.UI then ns.UI:HideOffer() end
end

function Controller:DeclineOffer(offerId)
    if ns.Protocol and ns.Protocol:IsOnline() and offerId then
        ns.Protocol:Request("DECLINE", offerId)
    end
    if ns.UI then ns.UI:HideOffer() end
end

function Controller:UseMove(slot)
    local battle = state.battle
    if not self:CanSubmitBattleAction(battle) or battle.forcedSwap then return end
    slot = Number(slot)
    if slot < 0 or slot > 4 then return end
    if battle.practice then
        ns.LocalBattle:UseMove(slot)
    elseif ns.Protocol and ns.Protocol:IsOnline() then
        local request = ns.Protocol:Request("ACT", battle.id, tostring(battle.revision), "MOVE", tostring(slot))
        if request then
            battle.locked = true
            state.battleActionRequest = request
            if ns.UI then ns.UI:RefreshBattle(false) end
        end
    end
end

function Controller:SwapPal(slot)
    local battle = state.battle
    slot = math.floor(Number(slot))
    if slot < 1 or slot > 5 or not self:CanSubmitBattleAction(battle) then return end
    if battle.practice and ns.LocalBattle and ns.LocalBattle.Swap then
        ns.LocalBattle:Swap(slot)
    elseif ns.Protocol and ns.Protocol:IsOnline() then
        local request = ns.Protocol:Request("ACT", battle.id, tostring(battle.revision), "SWAP", tostring(slot))
        if request then
            battle.locked = true
            state.battleActionRequest = request
            if ns.UI then ns.UI:RefreshBattle(false) end
        end
    end
end

function Controller:Capture()
    local battle = state.battle
    if not self:CanSubmitBattleAction(battle) or battle.forcedSwap or battle.mode ~= "WILD" then return end
    if battle.practice then
        local ok, errorText = ns.LocalBattle:Capture()
        if not ok and errorText then Print(errorText) end
    elseif ns.Protocol and ns.Protocol:IsOnline() then
        local request = ns.Protocol:Request("ACT", battle.id, tostring(battle.revision), "CAPTURE")
        if request then
            battle.locked = true
            state.battleActionRequest = request
            if ns.UI then ns.UI:RefreshBattle(false) end
        end
    end
end

function Controller:UsePotion(kind, speciesId)
    local battle = state.battle
    kind = string.upper(tostring(kind or ""))
    if kind ~= "HEALTH" and kind ~= "MANA" then return end
    if not ns.Protocol or not ns.Protocol:IsOnline() then
        Print("Real potion use requires the PocketPals server.")
        return
    end
    local outside = not battle or battle.over
    if not outside and (battle.practice or battle.forcedSwap or not self:CanSubmitBattleAction(battle)) then return end
    local request
    if outside then
        local profile = self:GetProfile()
        if not HasFeature("resources") then
            Print("This server needs the persistent-resource PocketPals update.")
            return
        end
        if not speciesId or not profile or profile.practice or not profile.owned or not profile.owned[speciesId] then
            Print("Choose an owned Pal before selecting a potion.")
            return
        end
        request = ns.Protocol:Request("POTIONS", speciesId)
    else
        request = ns.Protocol:Request("POTIONS")
    end
    if not request then
        Print("Could not request the carried-potion list.")
        return
    end
    state.potionRows = {}
    state.potionKind = kind
    state.potionSpecies = outside and speciesId or nil
    state.potionOutside = outside
    state.potionRequest = request
    state.potionContext = nil
    state.potionBattleId = not outside and battle.id or nil
    state.potionBattleRevision = not outside and battle.revision or nil
    if ns.UI then
        local title = kind == "HEALTH" and "Choose a Health Potion" or "Choose a Mana Potion"
        ns.UI:ShowItemPickerLoading("POTION", title, {
            species = outside and speciesId or nil, outside = outside, kind = kind,
            battleId = not outside and battle.id or nil,
            revision = not outside and battle.revision or nil,
        })
    end
end

function Controller:UsePotionItem(itemEntry)
    local battle = state.battle
    local context = state.potionContext
    itemEntry = Number(itemEntry)
    if itemEntry <= 0 or not ns.Protocol or not ns.Protocol:IsOnline() then return end
    local request
    if state.potionOutside then
        if not state.potionSpecies then return end
        request = ns.Protocol:Request("POTIONUSE", state.potionSpecies, tostring(itemEntry))
    else
        if not context or context.outside or not self:CanSubmitBattleAction(battle) or battle.practice or
            context.battleId ~= battle.id or context.revision ~= battle.revision then
            Print("That potion list belongs to an expired turn. Choose an item again on the current turn.")
            if ns.UI then ns.UI:HideItemPicker() end
            return
        end
        request = ns.Protocol:Request("ACT", battle.id, tostring(battle.revision), "ITEM", tostring(itemEntry))
    end
    if not request then
        Print("Could not submit that potion action.")
        return
    end
    if state.potionOutside then
        state.potionRequest = request
    else
        battle.locked = true
        state.battleActionRequest = request
        state.potionSpecies, state.potionOutside, state.potionContext = nil, false, nil
        state.potionBattleId, state.potionBattleRevision = nil, nil
    end
    if ns.UI then ns.UI:HideItemPicker() end
    if ns.UI and not state.potionOutside then ns.UI:RefreshBattle(false) end
end

function Controller:RequestGearItems(speciesId, slotToken)
    local profile = self:GetProfile()
    slotToken = string.upper(tostring(slotToken or ""))
    if not ns.Protocol or not ns.Protocol:IsOnline() or not profile or profile.practice or
        not profile.owned or not profile.owned[speciesId] or not ns.GearSlotByToken[slotToken] then
        Print("Pet equipment is available only with the PocketPals server online.")
        return
    end
    local request = ns.Protocol:Request("GEARITEMS", speciesId, slotToken)
    if not request then
        Print("Could not request eligible pet equipment.")
        return
    end
    state.gearRows = {}
    state.gearContext = { species = speciesId, slot = slotToken }
    state.gearRequest = request
    local slot = ns.GearSlotByToken[slotToken]
    if ns.UI then ns.UI:ShowItemPickerLoading("GEAR", "Choose a " .. (slot and slot.name or "Pet Item")) end
end

function Controller:EquipGear(speciesId, slotToken, itemEntry)
    slotToken = string.upper(tostring(slotToken or ""))
    itemEntry = Number(itemEntry)
    if itemEntry <= 0 or not ns.Protocol or not ns.Protocol:IsOnline() or not ns.GearSlotByToken[slotToken] then return end
    local request = ns.Protocol:Request("EQUIP", speciesId, slotToken, tostring(itemEntry))
    if not request then
        Print("Could not submit that equipment choice; no item was consumed.")
        return
    end
    if ns.UI then ns.UI:HideItemPicker() end
end

function Controller:ResolveLearning(speciesId, slot)
    local learning = state.learning
    slot = Number(slot)
    if state.learningRequest or not learning or learning.species ~= speciesId or slot < 0 or slot > 4 or not ns.Protocol or not ns.Protocol:IsOnline() then return end
    if ns.Protocol.features and ns.Protocol.features.learnIdentity then
        local owned = state.serverProfile.owned and state.serverProfile.owned[speciesId]
        local displayedOldMove = slot > 0 and owned and owned.moves and owned.moves[slot] or "none"
        if slot > 0 and (not displayedOldMove or not ns.GetMove(displayedOldMove)) then
            Print("That move slot is no longer current. Refreshing your PocketPal data.")
            state.profileRequest = ns.Protocol:RequestProfile()
            return
        end
        state.learningRequest = ns.Protocol:Request("LEARN", speciesId, learning.move, tostring(slot), displayedOldMove)
    else
        -- Compatibility with a v4 module built before identity-checked move
        -- replacement. The matching module advertises Q and uses the branch above.
        state.learningRequest = ns.Protocol:Request("LEARN", speciesId, tostring(slot))
    end
    if ns.UI and state.learningRequest then ns.UI:SetLearningPending(true) end
end

function Controller:GetLearning()
    return state.learning
end
function Controller:Forfeit()
    local battle = state.battle
    if not battle or battle.over then return end
    if battle.practice then
        ns.LocalBattle:Forfeit()
    elseif ns.Protocol and ns.Protocol:IsOnline() then
        local request = ns.Protocol:Request("FORFEIT", battle.id, tostring(battle.revision))
        if request then
            battle.locked = true
            state.battleActionRequest = request
            if ns.UI then ns.UI:RefreshBattle(false) end
        end
    end
end

function Controller:RefreshProfile()
    if ns.Protocol and ns.Protocol:IsOnline() then
        state.profileRequest = ns.Protocol:RequestProfile()
    else
        RefreshAll()
    end
end

function Controller:SyncBattle()
    local battle = state.battle
    if battle and not battle.practice and ns.Protocol and ns.Protocol:IsOnline() then
        state.battleSyncRequest = ns.Protocol:Request("SYNC", battle.id)
    else
        self:RefreshProfile()
    end
end

function Controller:OnWorldLeaving()
    if not state.hasEnteredWorld then return end

    local battle = state.battle
    local pendingBattleId = state.pendingBegin and state.pendingBegin.id or nil
    local activeServerBattle = battle and not battle.practice and not battle.over
    state.worldTransition = true
    state.reconnectAt, state.recoveryDeadline, state.recoverySyncSent = nil, nil, false
    state.recoveryBattleId = activeServerBattle and battle.id or pendingBattleId

    if activeServerBattle then
        battle.locked = true
        battle.recovering = true
    end

    ResetTransientRequestsForWorldChange(battle and battle.practice)
    if ns.UI then
        if activeServerBattle and ns.UI.ClearLog then
            ns.UI:ClearLog("World change detected. Reconnecting this battle to the server...")
        end
        ns.UI:RefreshBattle(false)
    end
end

function Controller:OnWorldEntered()
    if not state.hasEnteredWorld then
        state.hasEnteredWorld = true
        return
    end
    if not state.worldTransition then return end

    state.worldTransition = false
    ScheduleReconnect(0.35)
    if state.recoveryBattleId then state.recoveryDeadline = GetTime() + 4.5 end
    RefreshAll()
end

function Controller:UpdateRecovery()
    local now = GetTime()

    if state.battleStartDeadline and now >= state.battleStartDeadline then
        state.battleStartRequest, state.battleStartDeadline = nil, nil
        if ns.Protocol and ns.Protocol:IsOnline() then ScheduleReconnect(0) end
        RefreshAll()
    end

    if state.reconnectAt and now >= state.reconnectAt then
        state.reconnectAt = nil
        if ns.Protocol then
            ns.Protocol:Hello()
            if state.recoveryBattleId then state.recoveryDeadline = now + 4.5 end
        elseif state.recoveryBattleId then
            ClearServerBattleState("The previous battle could not be recovered. You can start a new encounter now.")
            return
        end
    end

    if not state.recoveryBattleId or not state.recoveryDeadline or now < state.recoveryDeadline then return end

    if state.recoveryStateReceived and state.recoveryTurnReceived and
        state.recoveryStateRevision == state.recoveryTurnRevision and state.recoveryMovesPendingSpecies then
        if ns.Protocol and ns.Protocol:IsOnline() and not state.recoveryProfileRetried then
            state.profileRequest = ns.Protocol:RequestProfile()
            if state.profileRequest then
                if ns.UI and ns.UI.AddLog then
                    ns.UI:AddLog("Reloading the persisted move loadout before enabling battle actions...")
                end
                state.recoveryProfileRetried = true
                state.recoveryDeadline = now + 5
                return
            end
        end
        ClearServerBattleState("The active battle's move loadout could not be recovered safely. Reconnecting...")
        ScheduleReconnect(0.5)
        return
    end

    if ns.Protocol and ns.Protocol:IsOnline() and not state.recoverySyncSent then
        state.battleSyncRequest = ns.Protocol:Request("SYNC", state.recoveryBattleId)
        state.recoverySyncSent = state.battleSyncRequest ~= nil
        state.recoveryDeadline = now + 3
        if state.recoverySyncSent then return end
    end

    ClearServerBattleState("The previous battle is no longer available. You can start a new encounter now.")
    if ns.Protocol and ns.Protocol:IsOnline() then state.profileRequest = ns.Protocol:RequestProfile() end
end

local function PresentBattleEvent(event)
    if not event or not ns.UI then return end
    if event._presentationComplete then return end
    event._presentationComplete = true
    local battle = state.battle
    if not event.practice and battle and not battle.practice then
        if event.kind == "MOVE" then
            local actor = event.actor == "P" and battle.player or battle.enemy
            local move = ns.GetMove(event.move)
            local blocked = {
                stunned = "is stunned and loses the turn!",
                stun = "is stunned and loses the turn!",
                sleep = "is asleep and cannot act!",
                freeze = "is frozen solid and cannot act!",
                paralysis = "is fully paralyzed and cannot act!",
                wake = "wakes up, but loses this turn!",
            }
            if event.hit == false and blocked[event.effect] then
                ns.UI:AddLog((actor and actor.name or "A pal") .. " " .. blocked[event.effect])
            elseif event.move == "flail" then
                ns.UI:AddLog((actor and actor.name or "A pal") .. " has no usable MP and flails wildly!")
                if (tonumber(event.recoil) or 0) > 0 then ns.UI:AddLog("The wild swing deals " .. event.recoil .. " recoil damage.") end
            else
                local cost = tonumber(event.manaCost) or 0
                ns.UI:AddLog((actor and actor.name or "A pal") .. " uses " .. (move and move.name or event.move or "a move") .. "!  -" .. cost .. " MP")
                if not event.hit then ns.UI:AddLog("It missed!") end
            end
        elseif event.kind == "SWAP" then
            local species = ns.GetCreature(event.speciesId)
            ns.UI:AddLog((event.actor == "P" and "You send in " or "The opponent sends in ") ..
                (species and species.name or "another PocketPal") .. "!")
        elseif event.kind == "ITEM" then
            local itemName = ns.GetItemPresentation(event.itemEntry)
            local restored = {}
            if (tonumber(event.hpRestore) or 0) > 0 then restored[#restored + 1] = "+" .. event.hpRestore .. " HP" end
            if (tonumber(event.mpRestore) or 0) > 0 then restored[#restored + 1] = "+" .. event.mpRestore .. " MP" end
            if event.success == false then
                ns.UI:AddLog((event.actor == "P" and "Your " or "The opposing trainer's ") .. itemName .. " could not be used; nothing was consumed.")
            elseif #restored == 0 then
                ns.UI:AddLog((event.actor == "P" and "You use " or "The opposing trainer uses ") .. itemName .. ", but no resource was restored.")
            else
                ns.UI:AddLog((event.actor == "P" and "You use " or "The opposing trainer uses ") .. itemName .. ": " .. table.concat(restored, ", "))
                local wasted = {}
                if (tonumber(event.wastedHP) or 0) > 0 then wasted[#wasted + 1] = event.wastedHP .. " HP" end
                if (tonumber(event.wastedMP) or 0) > 0 then wasted[#wasted + 1] = event.wastedMP .. " MP" end
                if #wasted > 0 then ns.UI:AddLog("Overfill wasted: " .. table.concat(wasted, ", ") .. ".") end
            end
        elseif event.kind == "TICK" then
            local status = ns.GetMajorStatus and ns.GetMajorStatus(event.status)
            ns.UI:AddLog((status and status.name or tostring(event.status or "Status")) .. " deals " .. tostring(event.damage or 0) .. " damage.")
        end
    end
    PlayBattleEventSound(event)
end

function Controller:QueueBattleEvent(event)
    if not event or not ns.UI then return end
    local battle = state.battle
    local capturePending = event.kind ~= "CAPTURE" and ns.UI.IsCaptureAnimationPending and
        ns.UI:IsCaptureAnimationPending(event.battleId)
    if event.kind == "CAPTURE" then
        local targetName = battle and battle.enemy and battle.enemy.name or "the wild pal"
        ns.UI:AddLog("You throw a Capture Seal at " .. targetName .. "!")
    elseif capturePending then
        -- A failed capture is followed by the opponent's authoritative reply.
        -- Keep that later log and sound behind the concealed capture result.
        event._presentationDeferred = true
    else
        PresentBattleEvent(event)
    end
    ns.UI:QueueAnimation(event)
    ns.UI:RefreshBattle(false)
end

function Controller:OnBattleEventAnimationStarted(event)
    if not event or not event._presentationDeferred then return end
    event._presentationDeferred = nil
    PresentBattleEvent(event)
end

function Controller:OnCaptureAnimationReveal(event)
    if not event or event.kind ~= "CAPTURE" or event._captureRevealed then return false end
    -- Mark first so a fallback sound or UI error can never double-present the
    -- server's already-decided result on a later frame.
    event._captureRevealed = true
    local battle = state.battle
    local targetName = battle and battle.enemy and battle.enemy.name or "The wild pal"
    if ns.UI then
        ns.UI:AddLog(event.success and (targetName .. " was captured!") or (targetName .. " broke free!"))
    end
    if event.success then
        state.captureRevealBattleId = event.battleId
        PlayFeedback("igMainMenuOptionCheckBoxOn")
    else
        PlayFeedback("igQuestFailed")
    end
    return true
end

function Controller:OnLocalRoundResolved()
    state.battle = ns.LocalBattle:GetBattle()
    if ns.UI then ns.UI:RefreshBattle(false) end
end

function Controller:OnLocalBattleEnded()
    state.battle = ns.LocalBattle:GetBattle()
    RefreshAll()
end

local function ApplySnapshot(snapshot, forceHP)
    state.battle = snapshot
    if ns.UI then ns.UI:RefreshBattle(forceHP) end
end

local function InstallTurnClock(turn)
    local duration = math.max(0, Number(turn and turn.deadline))
    if not turn or duration <= 0 then
        state.turnClock = nil
        return
    end
    state.turnClock = {
        battleId = turn.id,
        revision = turn.revision,
        duration = duration,
        expiresAt = tonumber(turn.expiresAt) or (GetTime() + duration),
    }
end

local function ApplyAuthoritativeTurn(turn)
    local battle = state.battle
    if not turn or not battle or turn.id ~= battle.id then return end
    state.battleActionRequest = nil
    battle.revision = turn.revision
    battle.deadline = turn.deadline
    battle.deadlineAt = turn.expiresAt
    battle.timerExpired = false
    battle.locked = turn.locked and true or false
    battle.forcedSwap = turn.forcedSwap and true or false
end

function Controller:OnAnimationQueueDrained()
    if state.battle and state.battle.entering then
        state.battle.entering = false
        if state.battle.practice then state.battle.locked = false end
    end
    if state.pendingSnapshot then
        local snapshot = state.pendingSnapshot
        state.pendingSnapshot = nil
        ApplySnapshot(snapshot, true)
    end
    if state.pendingTurn and state.battle and state.pendingTurn.id == state.battle.id then
        ApplyAuthoritativeTurn(state.pendingTurn)
        state.pendingTurn = nil
    end
    RefreshAll()
    if PresentNextLearning then PresentNextLearning() end
end

function Controller:OnBattleEndAnimationStarted(event)
    local battle = state.battle
    if not event or not battle or battle.id ~= event.battleId then return false end

    local ownHP = tonumber(event.ownHP)
    local enemyHP = tonumber(event.enemyHP)
    if ownHP == nil then ownHP = tonumber(battle.player and battle.player.hp) end
    if enemyHP == nil then enemyHP = tonumber(battle.enemy and battle.enemy.hp) end
    local result = string.upper(tostring(event.result or "DRAW"))
    local endReason = string.upper(tostring(event.endReason or ""))
    local nonLethalEnd = endReason == "FORFEIT" or endReason == "TIMEOUT" or
        endReason == "INTERRUPTED" or endReason == "CAPTURE"
    local confirmed = result == "CAPTURE" or result == "FORFEIT" or
        (result == "WIN" and ((enemyHP ~= nil and enemyHP <= 0) or nonLethalEnd)) or
        (result == "LOSS" and ((ownHP ~= nil and ownHP <= 0) or nonLethalEnd)) or
        (result == "DRAW" and ((ownHP ~= nil and enemyHP ~= nil and ownHP <= 0 and enemyHP <= 0) or nonLethalEnd))
    if not confirmed then
        Print("The server ended a battle before the final zero-health event was applied; the result message was suppressed.")
        return false
    end

    battle.locked = true
    battle.over = true
    battle.pendingEnd = nil
    battle.result = result
    state.pendingEnd = nil
    local captureRevealAlreadyPlayed = result == "CAPTURE" and state.captureRevealBattleId == event.battleId
    state.captureRevealBattleId = nil
    if not captureRevealAlreadyPlayed then
        PlayFeedback((result == "WIN" or result == "CAPTURE") and "LevelUp" or "igQuestFailed")
    end
    RefreshAll()
    return true
end

local function HandleProfile(fields)
    local profile = {
        active = fields[3] ~= "" and fields[3] ~= "-" and string.lower(fields[3] or "") ~= "none" and fields[3] or nil,
        wins = Number(fields[4]),
        losses = Number(fields[5]),
        captures = Number(fields[6]),
        seals = Number(fields[7]),
        rank = math.max(1, Number(fields[8], 1)),
        owned = {},
        team = {},
        pendingCount = math.max(0, Number(fields[10])),
        practice = false,
    }
    local packedOrCount = fields[9] or "0"
    if string.find(packedOrCount, ":", 1, true) then
        ParsePackedPets(packedOrCount, profile)
        state.expectedPets = 0
    else
        state.expectedPets = math.max(0, Number(packedOrCount))
    end
    -- A PROFILE header intentionally starts with an empty roster and is then
    -- followed by one PET burst per owned Pal. Keep starter selection frozen
    -- during that burst so a post-battle refresh cannot masquerade as a new
    -- account and ask the player to choose their first Pal again.
    profile._loading = state.expectedPets > 0
    state.receivedPets = 0
    state.profileRequest = fields[2]
    state.serverProfile = profile
    state.learnQueue = {}
    state.learning = nil
    state.learningRequest = nil
    if ns.UI then ns.UI:HideLearning() end
    if not profile._loading then RefreshAll() end
end

local function HandleTeam(fields)
    if state.profileRequest and fields[2] ~= state.profileRequest then return end
    local slot = math.floor(Number(fields[3]))
    local speciesId = fields[4]
    if slot < 1 or slot > 5 then return end
    state.serverProfile.team[slot] = speciesId ~= "none" and ns.GetCreature(speciesId) and speciesId or nil
    if slot == 1 then state.serverProfile.active = state.serverProfile.team[1] end
    RefreshAll()
end

local function EnsureOwned(speciesId)
    if not ns.GetCreature(speciesId) then return nil end
    local owned = state.serverProfile.owned[speciesId]
    if not owned then
        owned = { id = speciesId, level = 1, xp = 0, moves = ns.GetDefaultMoves(speciesId), gear = {} }
        state.serverProfile.owned[speciesId] = owned
    end
    owned.moves = owned.moves or ns.GetDefaultMoves(speciesId)
    owned.gear = owned.gear or {}
    return owned
end

local function HandlePet(fields)
    if state.profileRequest and fields[2] ~= state.profileRequest then return end
    local speciesId = fields[3]
    if not ns.GetCreature(speciesId) then return end
    local owned = EnsureOwned(speciesId)
    owned.level = math.max(1, Number(fields[4], 1))
    owned.xp = math.max(0, Number(fields[5]))
    local form = fields[6]
    owned.form = form and form ~= "none" and form ~= speciesId and ns.GetCreature(form) and form or nil
    owned.canEvolve = Number(fields[7]) == 1
    owned.evolutionLevel = math.max(0, Number(fields[8]))
    owned.hp = math.max(0, Number(fields[9]))
    owned.maxHP = math.max(1, Number(fields[10], 1))
    owned.mp = math.max(0, Number(fields[11]))
    owned.maxMP = math.max(1, Number(fields[12], 1))
    local reviveSeconds = math.max(0, Number(fields[13]))
    owned.reviveReadyAt = owned.hp == 0 and reviveSeconds > 0 and (GetTime() + reviveSeconds) or nil
    owned.evolutionChoices = {}
    state.receivedPets = state.receivedPets + 1
    if state.receivedPets >= state.expectedPets then
        state.serverProfile._loading = false
    end
    RefreshAll()
end

local function HandleEvolutionChoice(fields)
    if state.profileRequest and fields[2] ~= state.profileRequest then return end
    local owned = EnsureOwned(fields[3])
    local target = fields[4]
    local currentSpeciesId = owned and ns.GetDisplaySpeciesId and ns.GetDisplaySpeciesId(fields[3], owned) or fields[3]
    if not owned or not ns.GetCreature(target) or not ns.GetEvolution(currentSpeciesId, target) then return end
    owned.evolutionChoices = owned.evolutionChoices or {}
    owned.evolutionChoices[target] = {
        to = target,
        level = math.max(1, Number(fields[5], 40)),
        eligible = Number(fields[6]) == 1,
    }
    RefreshAll()
end


local function HandleMoves(fields)
    if state.profileRequest and fields[2] ~= state.profileRequest then return end
    local owned = EnsureOwned(fields[3])
    if not owned then return end
    owned.moves = {}
    for slot = 1, 4 do
        local moveId = fields[3 + slot]
        if moveId and moveId ~= "none" and ns.GetMove(moveId) then owned.moves[slot] = moveId end
    end
    owned._movesLoaded = true

    -- HELLO reconstructs a live battle before the client can request its
    -- PROFILE burst. Rebind the player's active and benched units as their
    -- persisted MOVES rows arrive so ACT slot labels match server loadouts.
    local displaySpeciesId = ns.GetDisplaySpeciesId and ns.GetDisplaySpeciesId(fields[3], owned) or fields[3]
    local function RebindBattleMoves(battle)
        if not battle or battle.practice then return end
        local function RebindUnit(unit)
            if unit and (unit.id == fields[3] or unit.id == displaySpeciesId) then
                local creature = ns.GetCreature(unit.id)
                unit.moves = CopyMoveList(owned.moves, creature and creature.moves)
            end
        end
        RebindUnit(battle.player)
        for _, member in pairs((battle.teams and battle.teams.P) or {}) do RebindUnit(member) end
    end
    RebindBattleMoves(state.battle)
    RebindBattleMoves(state.pendingSnapshot)
    if state.recoveryMovesPendingSpecies == fields[3] or state.recoveryMovesPendingSpecies == displaySpeciesId then
        state.recoveryMovesPendingSpecies = nil
        MaybeConfirmServerBattle(state.recoveryBattleId)
    end
    RefreshAll()
end

local function HandleGear(fields)
    if state.profileRequest and fields[2] ~= state.profileRequest then return end
    local owned = EnsureOwned(fields[3])
    local slotToken = string.upper(tostring(fields[4] or ""))
    if not owned or not ns.GearSlotByToken[slotToken] then return end
    owned.gear[slotToken] = {
        itemEntry = Number(fields[5]),
        summary = CleanServerText(fields[6] or "No bonus summary supplied."),
    }
    RefreshAll()
end

PresentNextLearning = function()
    if state.learning or #state.learnQueue == 0 then return end
    if ns.UI and ns.UI.IsEvolving and ns.UI:IsEvolving() then return end
    if state.pendingEnd or (ns.UI and ns.UI.IsAnimating and ns.UI:IsAnimating()) then return end
    state.learning = table.remove(state.learnQueue, 1)
    if ns.UI then ns.UI:ShowLearning(state.learning) end
end


local function HandleEvolved(fields)
    if state.evolutionRequest and fields[2] ~= state.evolutionRequest then return end
    local baseSpecies, fromSpecies, toSpecies = fields[3], fields[4], fields[5]
    local owned = state.serverProfile.owned[baseSpecies]
    if not owned or not ns.GetCreature(fromSpecies) or not ns.GetCreature(toSpecies) then return end
    owned.form = toSpecies
    owned.canEvolve = false
    owned.level = math.max(owned.level or 1, Number(fields[6], owned.level or 1))
    state.evolutionRequest = nil
    if ns.UI then
        ns.UI:ShowEvolution({ base = baseSpecies, from = fromSpecies, to = toSpecies, level = owned.level, practice = false })
    end
    PlayFeedback("LevelUp")
    RefreshAll()
end

function Controller:OnEvolutionFinished()
    PresentNextLearning()
    RefreshAll()
end

local function HandleLearn(fields)
    if state.profileRequest and fields[2] ~= state.profileRequest then return end
    local speciesId, moveId = fields[3], fields[4]
    if not EnsureOwned(speciesId) or not ns.GetMove(moveId) then return end
    if state.learning and state.learning.species == speciesId and state.learning.move == moveId then return end
    for _, queued in ipairs(state.learnQueue) do
        if queued.species == speciesId and queued.move == moveId then return end
    end
    state.learnQueue[#state.learnQueue + 1] = {
        species = speciesId,
        move = moveId,
        level = math.max(1, Number(fields[5], 1)),
    }
    PresentNextLearning()
end

local function HandlePotion(fields)
    if not state.potionRequest or fields[2] ~= state.potionRequest then return end
    local baseHP, baseMP = math.max(0, Number(fields[5])), math.max(0, Number(fields[6]))
    state.potionRows[#state.potionRows + 1] = {
        itemEntry = Number(fields[3]), kind = string.upper(fields[4] or ""),
        hp = baseHP, mp = baseMP,
        count = math.max(0, Number(fields[7])), requiredLevel = math.max(1, Number(fields[8], 1)),
        -- Older v3 servers omit the preview extension; displaying the base values is
        -- still correct there. Matching servers provide capped received/wasted values.
        receivedHP = math.max(0, Number(fields[9], baseHP)), receivedMP = math.max(0, Number(fields[10], baseMP)),
        wastedHP = math.max(0, Number(fields[11], 0)), wastedMP = math.max(0, Number(fields[12], 0)),
    }
end

local function HandlePotionsEnd(fields)
    if not state.potionRequest or fields[2] ~= state.potionRequest then return end
    local rows, wanted = {}, state.potionKind
    local context = {
        species = state.potionSpecies, outside = state.potionOutside, kind = wanted,
        battleId = state.potionBattleId, revision = state.potionBattleRevision,
    }
    for _, row in ipairs(state.potionRows) do
        if (wanted == "HEALTH" and (row.kind == "H" or row.kind == "R")) or
            (wanted == "MANA" and (row.kind == "M" or row.kind == "R")) then
            rows[#rows + 1] = row
        end
    end
    table.sort(rows, function(left, right)
        if left.requiredLevel ~= right.requiredLevel then return left.requiredLevel < right.requiredLevel end
        return left.itemEntry < right.itemEntry
    end)
    state.potionRequest, state.potionKind, state.potionRows = nil, nil, {}
    if not context.outside then
        local battle = state.battle
        if not battle or battle.over or battle.practice or not Controller:CanSubmitBattleAction(battle) or
            context.battleId ~= battle.id or context.revision ~= battle.revision then
            state.potionSpecies, state.potionOutside, state.potionContext = nil, false, nil
            state.potionBattleId, state.potionBattleRevision = nil, nil
            if ns.UI then ns.UI:HideItemPicker() end
            return
        end
    end
    state.potionContext = context
    if ns.UI then ns.UI:ShowItemPicker("POTION", context, rows) end
end

local function HandleRecovered(fields)
    local source = string.upper(tostring(fields[3] or ""))
    if source == "INNKEEPER" then
        local restored = math.max(0, Number(fields[4]))
        local blocked = math.max(0, Number(fields[5]))
        local longest = math.max(0, Number(fields[6]))
        if blocked > 0 then
            Print("The innkeeper restored " .. restored .. " Pal" .. (restored == 1 and "" or "s") ..
                "; " .. blocked .. " fainted Pal" .. (blocked == 1 and " is" or "s are") ..
                " still recovering (up to " .. FormatDuration(longest) .. ").")
        elseif restored > 0 then
            Print("The innkeeper fully restored HP and MP for " .. restored .. " Pal" .. (restored == 1 and "." or "s."))
        else
            Print("Your Pals are already fully rested.")
        end
        return
    end
    if source ~= "POTION" or #fields < 11 then return end
    local speciesId = fields[4]
    local itemEntry = Number(fields[5])
    local receivedHP, receivedMP = math.max(0, Number(fields[6])), math.max(0, Number(fields[7]))
    local owned = state.serverProfile.owned and state.serverProfile.owned[speciesId]
    if owned then
        owned.hp = math.max(0, Number(fields[8], owned.hp))
        owned.maxHP = math.max(1, Number(fields[9], owned.maxHP or 1))
        owned.mp = math.max(0, Number(fields[10], owned.mp))
        owned.maxMP = math.max(1, Number(fields[11], owned.maxMP or 1))
        if owned.hp > 0 then owned.reviveReadyAt = nil end
    end
    local restored = {}
    if receivedHP > 0 then restored[#restored + 1] = "+" .. receivedHP .. " HP" end
    if receivedMP > 0 then restored[#restored + 1] = "+" .. receivedMP .. " MP" end
    local creature = ns.GetDisplayCreature and ns.GetDisplayCreature(speciesId, owned) or ns.GetCreature(speciesId)
    local itemName = ns.GetItemPresentation(itemEntry)
    Print((creature and creature.name or "Your Pal") .. " received " ..
        (#restored > 0 and table.concat(restored, " and ") or "no restoration") .. " from " .. itemName .. ".")
    state.potionRequest, state.potionKind, state.potionSpecies, state.potionOutside, state.potionRows = nil, nil, nil, false, {}
    state.potionContext, state.potionBattleId, state.potionBattleRevision = nil, nil, nil
    if ns.UI then ns.UI:HideItemPicker() end
    RefreshAll()
end

local function HandleGearItem(fields)
    if not state.gearRequest or fields[2] ~= state.gearRequest then return end
    local context = state.gearContext
    if not context or fields[3] ~= context.species or string.upper(fields[4] or "") ~= context.slot then return end
    state.gearRows[#state.gearRows + 1] = {
        species = fields[3], slot = context.slot, itemEntry = Number(fields[5]),
        count = math.max(0, Number(fields[6])), requiredLevel = math.max(1, Number(fields[7], 1)),
        summary = CleanServerText(fields[8]),
    }
end

local function HandleGearItemsEnd(fields)
    if not state.gearRequest or fields[2] ~= state.gearRequest then return end
    local context, rows = state.gearContext, state.gearRows
    state.gearRequest, state.gearContext, state.gearRows = nil, nil, {}
    if ns.UI then ns.UI:ShowItemPicker("GEAR", context, rows) end
end

local function HandleLegacyOwned(fields)
    local packed = fields[#fields]
    if packed and string.find(packed, ":", 1, true) then
        ParsePackedPets(packed, state.serverProfile)
    elseif ns.GetCreature(fields[3]) then
        state.serverProfile.owned[fields[3]] = { id = fields[3], level = Number(fields[4], 1), xp = Number(fields[5]) }
    end
    RefreshAll()
end

local function HandleBegin(fields)
    local battleId = fields[2]
    state.battleStartRequest, state.battleStartDeadline = nil, nil
    state.battleActionRequest = nil
    state.battleSyncRequest = nil
    -- BEGIN only announces the envelope. Keep the recovery guard and its
    -- timeout active until the authoritative STATE/TURN sequence is complete;
    -- otherwise either dropped frame would leave the controls frozen.
    state.recoveryBattleId = battleId
    state.recoveryDeadline = GetTime() + 4.5
    state.recoverySyncSent = false
    state.recoveryStateReceived = false
    state.recoveryStateRevision = nil
    state.recoveryTurnReceived = false
    state.recoveryTurnRevision = nil
    state.recoveryMovesPendingSpecies = nil
    state.recoveryProfileRetried = false
    state.pendingBegin = { id = battleId, mode = fields[3] or "WILD", revision = Number(fields[4], 1) }
    state.pendingSnapshot = nil
    state.pendingTurn = nil
    state.turnClock = nil
    state.pendingEnd = nil
    if state.battle and state.battle.id == battleId and not state.battle.practice then
        state.battle.locked = true
        state.battle.recovering = true
    end
    if not state.potionOutside then
        state.potionRequest, state.potionKind, state.potionRows, state.potionContext = nil, nil, {}, nil
        state.potionBattleId, state.potionBattleRevision = nil, nil
        if ns.UI then ns.UI:HideItemPicker() end
    end
    if ns.UI then
        ns.UI:ClearAnimations()
        ns.UI:ClearLog("Battle found. Waiting for the first state...")
        ns.UI:Show("battle")
    end
end

local function ParseState(fields, legacy)
    local battleId = fields[2]
    local mode = legacy and (fields[3] or "WILD") or (state.pendingBegin and state.pendingBegin.mode) or (state.battle and state.battle.mode) or "WILD"
    local revision = Number(fields[legacy and 4 or 3], 1)
    local player, enemy
    if legacy then
        local start, enemyStart = 5, 16
        local playerMajor = Number(fields[start + 6]) > 0 and "burn" or "none"
        local enemyMajor = Number(fields[enemyStart + 6]) > 0 and "burn" or "none"
        player = BuildServerUnit(fields[start], fields[start + 1], fields[start + 2], fields[start + 3], fields[start + 4], fields[start + 5], playerMajor, fields[start + 6], fields[start + 8], fields[start + 9], fields[start + 10], 0, "P")
        enemy = BuildServerUnit(fields[enemyStart], fields[enemyStart + 1], fields[enemyStart + 2], fields[enemyStart + 3], fields[enemyStart + 4], fields[enemyStart + 5], enemyMajor, fields[enemyStart + 6], fields[enemyStart + 8], fields[enemyStart + 9], fields[enemyStart + 10], 0, "E")
    else
        local start, enemyStart = 4, 16
        player = BuildServerUnit(fields[start], fields[start + 1], fields[start + 2], fields[start + 3], fields[start + 4], fields[start + 5], fields[start + 6], fields[start + 7], fields[start + 8], fields[start + 9], fields[start + 10], fields[start + 11], "P", fields[28])
        enemy = BuildServerUnit(fields[enemyStart], fields[enemyStart + 1], fields[enemyStart + 2], fields[enemyStart + 3], fields[enemyStart + 4], fields[enemyStart + 5], fields[enemyStart + 6], fields[enemyStart + 7], fields[enemyStart + 8], fields[enemyStart + 9], fields[enemyStart + 10], fields[enemyStart + 11], "E", fields[29])
    end
    if not player or not enemy then
        Print("The server sent an unknown PocketPals species.")
        return nil
    end
    return {
        id = battleId,
        mode = string.upper(mode),
        revision = revision,
        player = player,
        enemy = enemy,
        locked = true,
        over = false,
        practice = false,
        deadline = 0,
        deadlineAt = nil,
        timerExpired = false,
        teams = { P = {}, E = {} },
        forcedSwap = false,
    }
end

local function HandleBattleTeam(fields)
    local battleId = fields[2]
    local target = state.pendingSnapshot and state.pendingSnapshot.id == battleId and state.pendingSnapshot or
        (state.battle and state.battle.id == battleId and state.battle or nil)
    if not target then return end
    local owner = fields[4] == "E" and "E" or "P"
    local slot = math.floor(Number(fields[5]))
    if slot < 1 or slot > 5 then return end
    local member = BuildServerUnit(fields[6], fields[7], fields[8], fields[9], fields[10], fields[11],
        "none", 0, 0, 0, 0, 0, owner)
    if not member then return end
    member.slot = slot
    member.fainted = Number(fields[12]) == 1
    member.active = Number(fields[13]) == 1
    target.teams = target.teams or { P = {}, E = {} }
    target.teams[owner][slot] = member
    RefreshAll()
end

local function HandleForceSwap(fields)
    local battleId = fields[2]
    local revision = Number(fields[3], state.battle and state.battle.revision or 1)
    if state.pendingSnapshot and state.pendingSnapshot.id == battleId then
        state.pendingSnapshot.revision = revision
        state.pendingSnapshot.forcedSwap = true
        state.pendingSnapshot.locked = false
    end
    if state.pendingTurn and state.pendingTurn.id == battleId then
        state.pendingTurn.revision = revision
        state.pendingTurn.forcedSwap = true
        state.pendingTurn.locked = false
    elseif state.battle and state.battle.id == battleId then
        state.battle.revision = revision
        state.battle.forcedSwap = true
        state.battle.locked = false
        if ns.UI then ns.UI:RefreshBattle(false) end
    end
end

local function HandleState(fields, legacy)
    local snapshot = ParseState(fields, legacy)
    if not snapshot then return end
    state.battleStartRequest, state.battleStartDeadline = nil, nil
    state.battleActionRequest = nil
    state.battleSyncRequest = nil
    if state.recoveryBattleId == snapshot.id then
        state.recoveryStateReceived = true
        state.recoveryStateRevision = snapshot.revision
        local owned = FindOwnedByDisplaySpecies(snapshot.player.id)
        if owned and owned._movesLoaded then
            state.recoveryMovesPendingSpecies = nil
        else
            state.recoveryMovesPendingSpecies = snapshot.player.id
        end
    end
    local isNew = not state.battle or state.battle.id ~= snapshot.id
    state.pendingBegin = nil
    if isNew and ns.UI then
        ns.UI:ClearAnimations()
        ns.UI:ClearLog("The contenders enter the battlefield...")
    end
    if ns.UI and ns.UI:IsAnimating() then
        state.pendingSnapshot = snapshot
    else
        ApplySnapshot(snapshot, true)
        if isNew and ns.UI then
            state.battle.entering = true
            ns.UI:QueueAnimation({
                kind = "ENTRANCE", battleId = snapshot.id, revision = -1, sequence = 0,
                playerName = snapshot.player and snapshot.player.name or "Your Pal",
                enemyName = snapshot.enemy and snapshot.enemy.name or "Opponent",
                practice = false,
            })
        end
    end
    if state.pendingTurn and state.pendingTurn.id == snapshot.id and not (ns.UI and ns.UI:IsAnimating()) then
        ApplyAuthoritativeTurn(state.pendingTurn)
        state.pendingTurn = nil
    end
    MaybeConfirmServerBattle(snapshot.id)
end

local function HandleTurn(fields)
    local duration = math.max(0, Number(fields[4]))
    local turn = {
        id = fields[2], revision = Number(fields[3], 1), deadline = duration,
        expiresAt = duration > 0 and (GetTime() + duration) or nil,
        locked = false, forcedSwap = false,
    }
    InstallTurnClock(turn)
    -- STATE snapshots intentionally arrive locked. TURN is the final required
    -- frame in SendStateAndTurn, so only it confirms complete reconstruction;
    -- a dropped TURN leaves the deadline armed and triggers a repair SYNC.
    local recoveringThisBattle = state.recoveryBattleId == turn.id
    local recoveryHasState = state.recoveryStateReceived
    local recoveryMatchesState = recoveryHasState and state.recoveryStateRevision == turn.revision
    if recoveringThisBattle then
        state.recoveryTurnReceived = true
        state.recoveryTurnRevision = turn.revision
        MaybeConfirmServerBattle(turn.id)
    end
    if state.potionContext and not state.potionContext.outside and
        (state.potionContext.battleId ~= turn.id or state.potionContext.revision ~= turn.revision) then
        state.potionContext, state.potionBattleId, state.potionBattleRevision = nil, nil, nil
        state.potionSpecies, state.potionOutside = nil, false
        if ns.UI then ns.UI:HideItemPicker() end
    end
    if recoveringThisBattle and not recoveryMatchesState then
        state.pendingTurn = turn
    elseif ns.UI and ns.UI:IsAnimating() then
        state.pendingTurn = turn
    elseif state.battle and state.battle.id == turn.id then
        ApplyAuthoritativeTurn(turn)
        if ns.UI then ns.UI:RefreshBattle(false) end
    end
end

local function HandleLocked(fields)
    local battleId = fields[3]
    local revision = Number(fields[4], state.battle and state.battle.revision or 1)
    if state.pendingSnapshot and state.pendingSnapshot.id == battleId then
        state.pendingSnapshot.revision = revision
        state.pendingSnapshot.locked = true
    end
    if state.pendingTurn and state.pendingTurn.id == battleId then
        state.pendingTurn.revision = revision
        state.pendingTurn.locked = true
    elseif state.battle and state.battle.id == battleId then
        state.battle.locked = true
        state.battle.revision = revision
        if ns.UI then ns.UI:RefreshBattle(false) end
    end
end

local function HandleEvent(fields)
    local kind = string.upper(fields[6] or "")
    local event = {
        battleId = fields[2],
        revision = Number(fields[3]),
        sequence = Number(fields[4]),
        actor = fields[5],
        practice = false,
    }
    if kind == "MOVE" then
        if #fields < 18 then return end
        event.kind = "MOVE"
        event.move = fields[7]
        event.hit = Number(fields[8]) == 1
        event.damage = Number(fields[9])
        event.heal = Number(fields[10])
        event.effect = fields[11] or "none"
        event.turns = Number(fields[12])
        event.actorHP = Number(fields[13])
        event.targetHP = Number(fields[14])
        event.actorMP = Number(fields[15])
        event.targetMP = Number(fields[16])
        event.manaCost = Number(fields[17])
        event.recoil = Number(fields[18])
        if event.move == "swap" then event.kind = "SWAP"; event.speciesId = event.effect; event.slot = event.turns end
    elseif kind == "ITEM" then
        if #fields < 11 then return end
        event.kind = "ITEM"
        event.itemEntry = Number(fields[7])
        event.hpRestore = Number(fields[8])
        event.mpRestore = Number(fields[9])
        event.actorHP = Number(fields[10])
        event.actorMP = Number(fields[11])
        -- v3 initially ended at actorMP. Newer v3 servers append an
        -- authoritative result so a moved/deleted last stack is unambiguous.
        event.success = fields[12] == nil and nil or Number(fields[12]) == 1
        event.effect = fields[13] or (event.success == false and "missing_item" or "used")
        event.baseHP = Number(fields[14], event.hpRestore)
        event.baseMP = Number(fields[15], event.mpRestore)
        event.wastedHP = Number(fields[16])
        event.wastedMP = Number(fields[17])
    elseif kind == "TICK" then
        if #fields < 9 then return end
        event.kind = "TICK"
        event.target = fields[5]
        event.status = fields[7] or "burn"
        event.damage = Number(fields[8])
        event.hp = Number(fields[9])
    elseif kind == "CAPTURE" then
        if #fields < 11 then return end
        event.kind = "CAPTURE"
        event.success = Number(fields[7]) == 1
        event.chance = Number(fields[8])
        event.roll = Number(fields[9])
        event.speciesId = fields[10]
        event.seals = Number(fields[11])
        state.serverProfile.seals = event.seals
    else
        return
    end
    Controller:QueueBattleEvent(event)
end

local function HandleEnd(fields)
    local battleId = fields[2]
    local result = fields[3] or "DRAW"
    local endReason = string.upper(tostring(fields[14] or ""))
    local matchingBattle = state.battle and state.battle.id == battleId
    local recoveringBattle = state.recoveryBattleId == battleId or (state.worldTransition and matchingBattle)
    state.battleStartRequest, state.battleStartDeadline = nil, nil
    state.battleActionRequest = nil
    state.battleSyncRequest = nil
    state.turnClock = nil
    if not state.potionOutside then
        state.potionRequest, state.potionKind, state.potionRows, state.potionContext = nil, nil, {}, nil
        state.potionBattleId, state.potionBattleRevision = nil, nil
        if ns.UI then ns.UI:HideItemPicker() end
    end
    if matchingBattle then
        state.battle.locked = true
    end
    state.serverProfile.wins = Number(fields[6], state.serverProfile.wins)
    state.serverProfile.losses = Number(fields[7], state.serverProfile.losses)
    state.serverProfile.captures = Number(fields[8], state.serverProfile.captures)
    state.serverProfile.seals = Number(fields[9], state.serverProfile.seals)
    state.serverProfile.rank = Number(fields[10], state.serverProfile.rank)
    local active = state.serverProfile.active and state.serverProfile.owned[state.serverProfile.active]
    if active then active.level = math.max(active.level or 1, Number(fields[5], active.level or 1)) end
    if recoveringBattle then
        ClearServerBattleState("The previous battle ended during the world change. Choose a new encounter when ready.")
        return
    elseif not matchingBattle then
        -- A delayed END may arrive after recovery already discarded the stale
        -- client battle. Keep the profile counters above, but never queue an
        -- orphan result animation that cannot be confirmed against a battle.
        state.pendingEnd = nil
        RefreshAll()
        return
    end
    local event = {
        kind = "END", battleId = battleId, revision = state.battle and state.battle.revision or 0,
        sequence = 999, result = result, xpGain = Number(fields[4]), newLevel = Number(fields[5]), practice = false,
        serverRevision = tonumber(fields[11]), ownHP = tonumber(fields[12]), enemyHP = tonumber(fields[13]),
        endReason = endReason,
    }
    state.pendingEnd = event
    Controller:QueueBattleEvent(event)
    RefreshAll()
end

local function HandleHelloBattleStatus(rawBattleId)
    if rawBattleId == nil or rawBattleId == "" then
        return
    end

    local activeBattleId = Number(rawBattleId)
    if activeBattleId <= 0 then
        local staleServerBattle = state.recoveryBattleId or state.pendingBegin or
            (state.battle and not state.battle.practice and not state.battle.over)
        if staleServerBattle then
            ClearServerBattleState("The previous battle ended during the world change. You can start a new encounter now.")
        else
            state.recoveryBattleId, state.recoveryDeadline, state.recoverySyncSent = nil, nil, false
            state.battleSyncRequest = nil
            state.recoveryStateReceived = false
            state.recoveryStateRevision = nil
            state.recoveryTurnReceived = false
            state.recoveryTurnRevision = nil
            state.recoveryMovesPendingSpecies = nil
            state.recoveryProfileRetried = false
        end
        return
    end

    local battleId = tostring(rawBattleId)
    local matchingBattle = state.battle and not state.battle.practice and not state.battle.over and
        state.battle.id == battleId
    if not matchingBattle and (state.battle or state.pendingBegin) then
        -- A real server battle outranks a local fallback battle. Force the
        -- practice copy out only for this authoritative nonzero HELLO; an idle
        -- HELLO preserves ordinary practice play.
        ClearServerBattleState("The server is restoring the active battle...", true,
            state.battle and state.battle.practice)
    end

    state.battleStartRequest, state.battleStartDeadline = nil, nil
    state.recoveryBattleId = battleId
    state.recoveryDeadline = GetTime() + 4.5
    state.recoverySyncSent = false
    state.recoveryStateReceived = false
    state.recoveryStateRevision = nil
    state.recoveryTurnReceived = false
    state.recoveryTurnRevision = nil
    state.recoveryMovesPendingSpecies = nil
    state.recoveryProfileRetried = false
    if matchingBattle then
        state.battle.locked = true
        state.battle.recovering = true
    end
    RefreshAll()
end

function ns.OnProtocolMessage(operation, fields)
    if operation == "HELLO" or operation == "WELCOME" then
        -- Disabled is authoritative idle even against a staged server that
        -- accidentally appends an old battle id to its '-' HELLO.
        HandleHelloBattleStatus(ns.Protocol.masterEnabled and fields[5] or "0")
        if ns.Protocol.masterEnabled then state.profileRequest = ns.Protocol:RequestProfile() end
    elseif operation == "PROFILE" then
        HandleProfile(fields)
    elseif operation == "PET" then
        HandlePet(fields)
    elseif operation == "TEAM" then
        HandleTeam(fields)
    elseif operation == "EVOCHOICE" then
        HandleEvolutionChoice(fields)
    elseif operation == "EVOLVED" then
        HandleEvolved(fields)
    elseif operation == "MOVES" then
        HandleMoves(fields)
    elseif operation == "GEAR" then
        HandleGear(fields)
    elseif operation == "LEARN" then
        HandleLearn(fields)
    elseif operation == "POTION" then
        HandlePotion(fields)
    elseif operation == "POTIONS_END" then
        HandlePotionsEnd(fields)
    elseif operation == "RECOVERED" then
        HandleRecovered(fields)
    elseif operation == "GEARITEM" then
        HandleGearItem(fields)
    elseif operation == "GEARITEMS_END" then
        HandleGearItemsEnd(fields)
    elseif operation == "OWNED" then
        HandleLegacyOwned(fields)
    elseif operation == "OK" then
        local completed = string.upper(fields[3] or "")
        if completed == "STARTER" or completed == "ACTIVE" or completed == "EQUIP" or completed == "TEAMSET" then
            state.profileRequest = ns.Protocol:RequestProfile()
        elseif completed == "LEARN" then
            -- LEARN success is immediately followed by an authoritative profile
            -- burst. Do not start a second overlapping burst that can redraw the
            -- next queued prompt against an older four-move snapshot.
            state.learningRequest = nil
        elseif completed == "DECLINE" and ns.UI then
            ns.UI:HideOffer()
        end
    elseif operation == "ERR" then
        Print(CleanServerText(fields[4]))
        local requestId = fields[2]
        local errorCode = string.upper(fields[3] or "")
        local actionError = state.battleActionRequest and requestId == state.battleActionRequest
        local syncError = state.battleSyncRequest and requestId == state.battleSyncRequest
        if state.battleStartRequest and requestId == state.battleStartRequest then
            state.battleStartRequest, state.battleStartDeadline = nil, nil
        end
        if state.learningRequest and requestId == state.learningRequest then
            state.learningRequest = nil
            if ns.UI then ns.UI:SetLearningPending(false) end
        end
        if state.evolutionRequest and requestId == state.evolutionRequest then
            state.evolutionRequest = nil
        end
        if state.potionRequest and requestId == state.potionRequest then
            ClearPotionRequest()
            if ns.UI then ns.UI:HideItemPicker() end
        end
        if state.gearRequest and requestId == state.gearRequest then
            state.gearRequest, state.gearContext, state.gearRows = nil, nil, {}
            if ns.UI then ns.UI:HideItemPicker() end
        end
        if ns.UI and (errorCode == "EXPIRED" or errorCode == "OFFER" or errorCode == "DECLINED" or errorCode == "NO_OFFER") then
            ns.UI:HideOffer()
        end
        if errorCode == "BATTLE" and ((state.battle and not state.battle.practice) or state.recoveryBattleId or syncError) then
            ClearServerBattleState("The server no longer has that battle. You can start a new encounter now.")
            if ns.Protocol and ns.Protocol:IsOnline() then state.profileRequest = ns.Protocol:RequestProfile() end
            return
        end
        if syncError then state.battleSyncRequest = nil end
        if actionError then
            state.battleActionRequest = nil
            if state.battle and errorCode ~= "LOCKED" and errorCode ~= "STALE" then
                state.battle.locked = false
            end
        end
        if errorCode == "BUSY" and (not state.battle or state.battle.over) then
            -- The server knows about a battle the client has not reconstructed.
            -- A fresh HELLO asks the module to resend BEGIN/STATE/TURN.
            ScheduleReconnect(0.15)
        end
        RefreshAll()
    elseif operation == "OFFER" or operation == "INVITE" then
        if ns.UI then ns.UI:ShowOffer(fields[2], fields[3], Number(fields[4], 20)) end
        PlayFeedback("ReadyCheck")
    elseif operation == "INVITE_STATUS" then
        if ns.UI then ns.UI:HideOffer() end
    elseif operation == "BEGIN" then
        HandleBegin(fields)
    elseif operation == "STATE" then
        HandleState(fields, false)
    elseif operation == "BTEAM" then
        HandleBattleTeam(fields)
    elseif operation == "FORCESWAP" then
        HandleForceSwap(fields)
    elseif operation == "BATTLE" then
        HandleState(fields, true)
    elseif operation == "TURN" then
        HandleTurn(fields)
    elseif operation == "LOCKED" then
        HandleLocked(fields)
    elseif operation == "EVT" then
        HandleEvent(fields)
    elseif operation == "END" then
        HandleEnd(fields)
    end
end

function ns.OnServerStatusChanged(newState)
    if newState ~= "online" then state.turnClock = nil end
    local serverBattle = state.battle and not state.battle.practice
    if newState == "practice" then
        local hadServerRecovery = state.recoveryBattleId or state.pendingBegin or serverBattle
        ResetTransientRequestsForWorldChange(state.battle and state.battle.practice)
        if hadServerRecovery then
            ClearServerBattleState("Server battle state was cleared because the module is unavailable. You can start a practice encounter now.")
            return
        end
    end
    RefreshAll()
end

local PAPERDOLL_DOCK_VERSION = 20260518

local function EnsurePaperDollLauncherDock()
    local dock = _G.PaperDollLauncherDock
    if type(dock) ~= "table" then
        dock = {}
        _G.PaperDollLauncherDock = dock
    end
    dock.entries = dock.entries or {}
    if (tonumber(dock.version) or 0) >= PAPERDOLL_DOCK_VERSION and dock.Register and dock.Layout then
        return dock
    end
    dock.version = PAPERDOLL_DOCK_VERSION
    dock.startPoint = "TOPRIGHT"
    dock.startRelativePoint = "TOPRIGHT"
    dock.startX = -324
    dock.startY = -464
    dock.gap = 2

    function dock:GetParentFrame()
        return _G.PaperDollFrame or _G.CharacterFrame or UIParent
    end
    function dock:InstallHooks()
        self.hookedParents = self.hookedParents or {}
        local candidates = { _G.PaperDollFrame, _G.CharacterFrame }
        for _, parent in ipairs(candidates) do
            if parent and parent.HookScript and not self.hookedParents[parent] then
                parent:HookScript("OnShow", function()
                    if _G.PaperDollLauncherDock and _G.PaperDollLauncherDock.Layout then _G.PaperDollLauncherDock:Layout() end
                end)
                self.hookedParents[parent] = true
            end
        end
        if not self.eventFrame then
            self.eventFrame = CreateFrame("Frame")
            self.eventFrame:RegisterEvent("PLAYER_LOGIN")
            self.eventFrame:RegisterEvent("PLAYER_ENTERING_WORLD")
            self.eventFrame:RegisterEvent("ADDON_LOADED")
            self.eventFrame:SetScript("OnEvent", function()
                if _G.PaperDollLauncherDock and _G.PaperDollLauncherDock.Layout then _G.PaperDollLauncherDock:Layout() end
            end)
        end
    end
    function dock:Register(id, button, order)
        if not id or not button then return end
        self.entries[id] = self.entries[id] or {}
        self.entries[id].button = button
        self.entries[id].order = tonumber(order) or 1000
        button.PaperDollLauncherDockID = id
        self:InstallHooks()
        self:Layout()
    end
    function dock:Layout()
        self:InstallHooks()
        local parent = self:GetParentFrame()
        local buttons = {}
        for id, entry in pairs(self.entries or {}) do
            if entry and entry.button then
                buttons[#buttons + 1] = { id = id, button = entry.button, order = tonumber(entry.order) or 1000 }
            end
        end
        table.sort(buttons, function(a, b)
            if a.order == b.order then return tostring(a.id) < tostring(b.id) end
            return a.order < b.order
        end)
        local previous
        for _, entry in ipairs(buttons) do
            local button = entry.button
            if button:GetParent() ~= parent then button:SetParent(parent) end
            button:SetFrameLevel((parent:GetFrameLevel() or 1) + 12)
            button:ClearAllPoints()
            if previous then
                button:SetPoint("LEFT", previous, "RIGHT", self.gap, 0)
            else
                button:SetPoint(self.startPoint, parent, self.startRelativePoint, self.startX, self.startY)
            end
            if GetSettings().showLauncher then button:Show() else button:Hide() end
            previous = button
        end
    end
    dock:InstallHooks()
    return dock
end

function Controller:CreateLauncher()
    if self.launcher then return self.launcher end
    local dock = EnsurePaperDollLauncherDock()
    local button = CreateFrame("Button", "PocketPalsPaperDollLauncher", dock:GetParentFrame())
    button:SetWidth(32)
    button:SetHeight(32)
    button:SetBackdrop({
        bgFile = "Interface\\Tooltips\\UI-Tooltip-Background",
        edgeFile = "Interface\\Buttons\\WHITE8X8",
        tile = true, tileSize = 8, edgeSize = 1,
        insets = { left = 1, right = 1, top = 1, bottom = 1 },
    })
    button:SetBackdropColor(0.05, 0.10, 0.12, 0.98)
    button:SetBackdropBorderColor(0.42, 0.86, 0.64, 1)
    button:RegisterForClicks("LeftButtonUp", "RightButtonUp")
    button.icon = button:CreateTexture(nil, "ARTWORK")
    button.icon:SetWidth(27)
    button.icon:SetHeight(27)
    button.icon:SetPoint("CENTER")
    button.icon:SetTexture(ns.GetAsset("Launcher") or ns.FallbackLauncher)
    button.icon:SetTexCoord(0, 1, 0, 1)
    button:SetHighlightTexture("Interface\\Buttons\\ButtonHilight-Square")
    button:SetScript("OnClick", function(_, mouseButton)
        if mouseButton == "RightButton" then ns.UI:Show("profile") else ns.UI:Toggle() end
    end)
    button:SetScript("OnEnter", function(self)
        GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
        GameTooltip:SetText("PocketPals", 0.55, 0.88, 1)
        GameTooltip:AddLine("Left-click: Open battles", 1, 1, 1)
        GameTooltip:AddLine("Right-click: Trainer card", 0.8, 0.8, 0.8)
        GameTooltip:Show()
    end)
    button:SetScript("OnLeave", function() GameTooltip:Hide() end)
    self.launcher = button
    dock:Register("PocketPals", button, 70)
    return button
end

local function SlashCommand(message)
    local command, rest = string.match(tostring(message or ""), "^%s*(%S*)%s*(.-)%s*$")
    command = string.lower(command or "")
    if command == "" or command == "open" then
        ns.UI:Toggle()
    elseif command == "wild" then
        ns.UI:Show("battle")
        Controller:StartWild()
    elseif command == "trainer" then
        ns.UI:Show("battle")
        Controller:StartTrainer()
    elseif command == "duel" or command == "challenge" then
        Controller:ChallengeTarget()
    elseif command == "collection" or command == "pets" then
        ns.UI:Show("collection")
    elseif command == "profile" or command == "settings" then
        ns.UI:Show("profile")
    elseif command == "starter" then
        ns.UI:Show("battle")
        ns.UI.frame.starterOverlay:Show()
    elseif command == "sync" or command == "status" then
        Controller:SyncBattle()
        ns.UI:Show("profile")
    elseif command == "resetui" then
        local settings = GetSettings()
        settings.point, settings.relativePoint, settings.x, settings.y, settings.scale = "CENTER", "CENTER", 0, 0, 1
        Controller:RestoreWindow()
        RefreshAll()
        Print("Window position and scale reset.")
    elseif command == "help" then
        Print("/pals - open | wild | trainer | challenge | collection | profile | starter | sync | resetui")
    else
        Print("Unknown command. Use /pals help.")
    end
end

local eventFrame = CreateFrame("Frame")
eventFrame:RegisterEvent("ADDON_LOADED")
eventFrame:RegisterEvent("PLAYER_LOGIN")
eventFrame:RegisterEvent("PLAYER_LEAVING_WORLD")
eventFrame:RegisterEvent("PLAYER_ENTERING_WORLD")
eventFrame:SetScript("OnEvent", function(_, event, name)
    if event == "ADDON_LOADED" and name == ADDON_NAME then
        InitializeSettings()
        SLASH_POCKETPALS1 = "/pals"
        SLASH_POCKETPALS2 = "/petbattle"
        SlashCmdList.POCKETPALS = SlashCommand
    elseif event == "PLAYER_LOGIN" then
        ns.UI:Create()
        Controller:RestoreWindow()
        Controller:CreateLauncher()
        RefreshAll()
    elseif event == "PLAYER_LEAVING_WORLD" then
        Controller:OnWorldLeaving()
    elseif event == "PLAYER_ENTERING_WORLD" then
        Controller:OnWorldEntered()
    end
end)
eventFrame:SetScript("OnUpdate", function()
    Controller:UpdateRecovery()
end)
