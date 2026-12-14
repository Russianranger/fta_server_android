#include "bot_ai.h"
#include "botconfig.h"
#include "botdatamgr.h"
#include "botmgr.h"
#include "Chat.h"
#include "CommandScript.h"
#include "Config.h"
#include "Creature.h"
#include "DatabaseEnv.h"
#include "DBCStores.h"
#include "GameTime.h"
#include "Group.h"
#include "Map.h"
#include "ObjectAccessor.h"
#include "ObjectMgr.h"
#include "Player.h"
#include "PlayerScript.h"
#include "RBAC.h"
#include "Tokenize.h"
#include "World.h"
#include "WorldSession.h"

#include <algorithm>
#include <array>
#include <cctype>
#include <optional>
#include <string>
#include <string_view>
#include <unordered_map>
#include <utility>
#include <vector>

using namespace Acore::ChatCommands;

namespace
{
struct AltCharacterRecord
{
    uint32 guid = 0;
    uint32 accountId = 0;
    std::string name;
    uint8 race = 0;
    uint8 playerClass = 0;
    uint8 gender = 0;
    uint8 level = 1;
    uint8 skin = 0;
    uint8 face = 0;
    uint8 hairStyle = 0;
    uint8 hairColor = 0;
    uint8 facialStyle = 0;
    uint8 activeTalentGroup = 0;
    bool online = false;
    uint32 xp = 0;
    uint32 playerFlags = 0;
    std::string equipmentCache;
};

bool AltBotsEnabled()
{
    return BotCfg::IsNpcBotModEnabled() && sConfigMgr->GetOption<bool>("NpcBot.AltBots.Enable", true);
}

uint32 MaxActiveAltBots()
{
    return sConfigMgr->GetOption<uint32>("NpcBot.AltBots.MaxActive", 4);
}

constexpr std::string_view ALTBOT_ADDON_PREFIX = "NetherAlt";
constexpr uint32 ALTBOT_REFRESH_COOLDOWN_MS = 5000;

std::unordered_map<uint32, std::unordered_map<uint32, uint32>> AltBotRefreshRequestMsByOwner;

uint32 GetAltBotRefreshCooldownRemainingMs(uint32 ownerGuid, uint32 characterGuid, uint32 now)
{
    auto ownerItr = AltBotRefreshRequestMsByOwner.find(ownerGuid);
    if (ownerItr == AltBotRefreshRequestMsByOwner.end())
        return 0;

    auto requestItr = ownerItr->second.find(characterGuid);
    if (requestItr == ownerItr->second.end())
        return 0;

    uint32 const elapsed = now - requestItr->second;
    if (elapsed < ALTBOT_REFRESH_COOLDOWN_MS)
        return ALTBOT_REFRESH_COOLDOWN_MS - elapsed;

    ownerItr->second.erase(requestItr);
    if (ownerItr->second.empty())
        AltBotRefreshRequestMsByOwner.erase(ownerItr);
    return 0;
}

void MarkAltBotRefreshRequest(uint32 ownerGuid, uint32 characterGuid, uint32 now)
{
    AltBotRefreshRequestMsByOwner[ownerGuid][characterGuid] = now;
}

void ClearAltBotRefreshRequest(uint32 ownerGuid, uint32 characterGuid)
{
    auto ownerItr = AltBotRefreshRequestMsByOwner.find(ownerGuid);
    if (ownerItr == AltBotRefreshRequestMsByOwner.end())
        return;

    ownerItr->second.erase(characterGuid);
    if (ownerItr->second.empty())
        AltBotRefreshRequestMsByOwner.erase(ownerItr);
}

void SendAltBotAddonMessage(Player* player, std::string_view payload)
{
    if (!player || !player->GetSession())
        return;

    std::string const message = Acore::StringFormat("{}\t{}", ALTBOT_ADDON_PREFIX, payload);
    WorldPacket data;
    ChatHandler::BuildChatPacket(data, CHAT_MSG_WHISPER, LANG_ADDON, player, player, message);
    player->GetSession()->SendPacket(&data);
}

bool PlayerHasActivePvPContext(Player const* player)
{
    return player && (player->InBattlegroundQueue() ||
        (player->FindMap() && player->FindMap()->IsBattlegroundOrArena()));
}

bool PlayerIsInsideInstancedMap(Player const* player)
{
    Map const* map = player ? player->FindMap() : nullptr;
    return map && map->Instanceable();
}

bool GroupHasActivePvPContext(Group* group)
{
    bool active = false;
    if (group)
    {
        group->DoForAllMembers([&active](Player* member)
        {
            if (!active && PlayerHasActivePvPContext(member))
                active = true;
        });
    }
    return active;
}

bool IsPlayerBotClass(uint8 playerClass)
{
    switch (playerClass)
    {
        case BOT_CLASS_WARRIOR:
        case BOT_CLASS_PALADIN:
        case BOT_CLASS_HUNTER:
        case BOT_CLASS_ROGUE:
        case BOT_CLASS_PRIEST:
        case BOT_CLASS_DEATH_KNIGHT:
        case BOT_CLASS_SHAMAN:
        case BOT_CLASS_MAGE:
        case BOT_CLASS_WARLOCK:
        case BOT_CLASS_DRUID:
            return true;
        default:
            return false;
    }
}

std::string_view ClassName(uint8 playerClass)
{
    switch (playerClass)
    {
        case BOT_CLASS_WARRIOR:      return "Warrior";
        case BOT_CLASS_PALADIN:      return "Paladin";
        case BOT_CLASS_HUNTER:       return "Hunter";
        case BOT_CLASS_ROGUE:        return "Rogue";
        case BOT_CLASS_PRIEST:       return "Priest";
        case BOT_CLASS_DEATH_KNIGHT: return "Death Knight";
        case BOT_CLASS_SHAMAN:       return "Shaman";
        case BOT_CLASS_MAGE:         return "Mage";
        case BOT_CLASS_WARLOCK:      return "Warlock";
        case BOT_CLASS_DRUID:        return "Druid";
        default:                     return "Unsupported";
    }
}

std::string_view SpecName(uint8 spec)
{
    static constexpr std::array<std::string_view, BOT_SPEC_END + 1> names =
    {
        "Unknown",
        "Arms", "Fury", "Protection",
        "Holy", "Protection", "Retribution",
        "Beast Mastery", "Marksmanship", "Survival",
        "Assassination", "Combat", "Subtlety",
        "Discipline", "Holy", "Shadow",
        "Blood", "Frost", "Unholy",
        "Elemental", "Enhancement", "Restoration",
        "Arcane", "Fire", "Frost",
        "Affliction", "Demonology", "Destruction",
        "Balance", "Feral", "Restoration",
        "Default"
    };

    return spec < names.size() ? names[spec] : names[0];
}

AltCharacterRecord ReadCharacterRecord(Field const* fields)
{
    AltCharacterRecord record;
    record.guid = fields[0].Get<uint32>();
    record.accountId = fields[1].Get<uint32>();
    record.name = fields[2].Get<std::string>();
    record.race = fields[3].Get<uint8>();
    record.playerClass = fields[4].Get<uint8>();
    record.gender = fields[5].Get<uint8>();
    record.level = fields[6].Get<uint8>();
    record.skin = fields[7].Get<uint8>();
    record.face = fields[8].Get<uint8>();
    record.hairStyle = fields[9].Get<uint8>();
    record.hairColor = fields[10].Get<uint8>();
    record.facialStyle = fields[11].Get<uint8>();
    record.activeTalentGroup = fields[12].Get<uint8>();
    record.online = fields[13].Get<uint8>() != 0;
    record.xp = fields[14].Get<uint32>();
    record.playerFlags = fields[15].Get<uint32>();
    record.equipmentCache = fields[16].Get<std::string>();
    return record;
}

std::optional<std::string> NormalizeAltName(std::string_view args)
{
    std::vector<std::string_view> const tokens = Acore::Tokenize(args, ' ', false);
    if (tokens.size() != 1)
        return std::nullopt;

    std::string name(tokens.front());
    if (!normalizePlayerName(name))
        return std::nullopt;

    return name;
}

std::optional<AltCharacterRecord> FindAccountCharacter(Player const* owner, std::string const& normalizedName)
{
    CharacterDatabasePreparedStatement* stmt = CharacterDatabase.GetPreparedStatement(CHAR_SEL_ALTBOT_CHARACTER_BY_NAME);
    stmt->SetData(0, owner->GetSession()->GetAccountId());
    stmt->SetData(1, normalizedName);

    PreparedQueryResult result = CharacterDatabase.Query(stmt);
    if (!result)
        return std::nullopt;

    return ReadCharacterRecord(result->Fetch());
}

uint8 FirstSpecForClass(uint8 playerClass)
{
    switch (playerClass)
    {
        case BOT_CLASS_WARRIOR:      return BOT_SPEC_WARRIOR_ARMS;
        case BOT_CLASS_PALADIN:      return BOT_SPEC_PALADIN_HOLY;
        case BOT_CLASS_HUNTER:       return BOT_SPEC_HUNTER_BEASTMASTERY;
        case BOT_CLASS_ROGUE:        return BOT_SPEC_ROGUE_ASSASINATION;
        case BOT_CLASS_PRIEST:       return BOT_SPEC_PRIEST_DISCIPLINE;
        case BOT_CLASS_DEATH_KNIGHT: return BOT_SPEC_DK_BLOOD;
        case BOT_CLASS_SHAMAN:       return BOT_SPEC_SHAMAN_ELEMENTAL;
        case BOT_CLASS_MAGE:         return BOT_SPEC_MAGE_ARCANE;
        case BOT_CLASS_WARLOCK:      return BOT_SPEC_WARLOCK_AFFLICTION;
        case BOT_CLASS_DRUID:        return BOT_SPEC_DRUID_BALANCE;
        default:                     return BOT_SPEC_DEFAULT;
    }
}

uint8 DetermineAltSpec(AltCharacterRecord const& record)
{
    uint32 const* talentTabs = GetTalentTabPages(record.playerClass);
    std::array<uint32, MAX_TALENT_TABS> talentPoints{};
    uint32 activeSpecMask = 1u << std::min<uint8>(record.activeTalentGroup, 1);

    CharacterDatabasePreparedStatement* stmt = CharacterDatabase.GetPreparedStatement(CHAR_SEL_ALTBOT_TALENTS);
    stmt->SetData(0, record.guid);
    if (PreparedQueryResult result = CharacterDatabase.Query(stmt))
    {
        do
        {
            Field const* fields = result->Fetch();
            uint32 spellId = fields[0].Get<uint32>();
            uint8 specMask = fields[1].Get<uint8>();
            if (!(specMask & activeSpecMask))
                continue;

            for (TalentEntry const* talent : sTalentStore)
            {
                if (!talent)
                    continue;

                for (uint8 tabIndex = 0; tabIndex < MAX_TALENT_TABS; ++tabIndex)
                {
                    if (talent->TalentTab != talentTabs[tabIndex])
                        continue;

                    for (uint8 rank = 0; rank < MAX_TALENT_RANK; ++rank)
                    {
                        if (talent->RankID[rank] == spellId)
                        {
                            talentPoints[tabIndex] += rank + 1;
                            break;
                        }
                    }
                    break;
                }
            }
        } while (result->NextRow());
    }

    uint8 dominantTab = 0;
    for (uint8 tabIndex = 1; tabIndex < MAX_TALENT_TABS; ++tabIndex)
        if (talentPoints[tabIndex] > talentPoints[dominantTab])
            dominantTab = tabIndex;

    uint8 spec = talentPoints[dominantTab] ? FirstSpecForClass(record.playerClass) + dominantTab : BotDataMgr::SelectSpecForClass(record.playerClass);
    return BotDataMgr::IsValidSpecForClass(record.playerClass, spec) ? spec : BotDataMgr::SelectSpecForClass(record.playerClass);
}

uint32 DetermineAltRoles(uint8 spec)
{
    uint32 const partyRole = sConfigMgr->GetOption<bool>("NpcBot.AltBots.AutoGroup", true) ? BOT_ROLE_PARTY : 0u;

    switch (spec)
    {
        case BOT_SPEC_WARRIOR_PROTECTION:
        case BOT_SPEC_PALADIN_PROTECTION:
            // Tank combat and threat generation are gated behind the DPS role.
            return partyRole | BOT_ROLE_TANK | BOT_ROLE_DPS;
        case BOT_SPEC_PALADIN_HOLY:
        case BOT_SPEC_PRIEST_DISCIPLINE:
        case BOT_SPEC_PRIEST_HOLY:
        case BOT_SPEC_SHAMAN_RESTORATION:
        case BOT_SPEC_DRUID_RESTORATION:
            return partyRole | BOT_ROLE_HEAL | BOT_ROLE_RANGED;
        default:
            return partyRole | BOT_ROLE_DPS | (BotDataMgr::IsMeleeSpec(spec) ? 0u : uint32(BOT_ROLE_RANGED));
    }
}

void LoadEquipmentSnapshot(uint32 characterGuid, NpcBotAltSnapshot& snapshot)
{
    // Player equipment slots 0..17 do not use NPCBot's internal slot order.
    static constexpr std::array<int8, 19> playerToBotSlot =
    {
        3, 17, 4, 12, 5, 6, 7, 8, 9, 10, 13, 14, 15, 16, 11, 0, 1, 2, -1
    };

    CharacterDatabasePreparedStatement* stmt = CharacterDatabase.GetPreparedStatement(CHAR_SEL_ALTBOT_INVENTORY);
    stmt->SetData(0, characterGuid);
    if (PreparedQueryResult result = CharacterDatabase.Query(stmt))
    {
        do
        {
            Field const* fields = result->Fetch();
            uint8 playerSlot = fields[0].Get<uint8>();
            if (playerSlot >= playerToBotSlot.size())
                continue;

            NpcBotAltItemSnapshot& item = playerSlot == EQUIPMENT_SLOT_TABARD
                ? snapshot.tabard : snapshot.equipment[uint8(playerToBotSlot[playerSlot])];
            item.itemGuid = fields[1].Get<uint32>();
            item.itemEntry = fields[2].Get<uint32>();
            item.duration = fields[3].Get<uint32>();
            item.charges = fields[4].Get<std::string>();
            item.flags = fields[5].Get<uint32>();
            item.enchantments = fields[6].Get<std::string>();
            // item_instance stores these as signed/unsigned SMALLINT. Prepared
            // result fields are raw, so the getter width must match the schema.
            item.randomPropertyId = fields[7].Get<int16>();
            item.durability = fields[8].Get<uint16>();
            item.count = fields[9].Get<uint32>();
        } while (result->NextRow());
    }
}

NpcBotAltSnapshot BuildSnapshot(AltCharacterRecord const& record)
{
    NpcBotAltSnapshot snapshot;
    snapshot.characterGuid = record.guid;
    snapshot.accountId = record.accountId;
    snapshot.name = record.name;
    snapshot.race = record.race;
    snapshot.botClass = record.playerClass;
    snapshot.gender = record.gender;
    snapshot.level = record.level;
    snapshot.xp = record.xp;
    snapshot.playerFlags = record.playerFlags;
    snapshot.skin = record.skin;
    snapshot.face = record.face;
    snapshot.hairStyle = record.hairStyle;
    snapshot.hairColor = record.hairColor;
    snapshot.facialStyle = record.facialStyle;
    snapshot.equipmentCache = record.equipmentCache;

    if (sConfigMgr->GetOption<bool>("IndividualProgression.Enable", true))
        if (QueryResult result = CharacterDatabase.Query(
            "SELECT MAX(quest) FROM character_queststatus_rewarded "
            "WHERE guid = {} AND active = 1 AND quest BETWEEN 66001 AND 66018", record.guid))
            if (!result->Fetch()[0].IsNull())
                snapshot.progressionState = uint8(result->Fetch()[0].Get<uint32>() - 66000);
    snapshot.spec = DetermineAltSpec(record);
    snapshot.roles = DetermineAltRoles(snapshot.spec);
    LoadEquipmentSnapshot(record.guid, snapshot);
    BotDataMgr::LoadAltBotTransmogSnapshot(snapshot);
    BotDataMgr::LoadAltBotReputationSnapshot(snapshot);
    return snapshot;
}

bool Fail(ChatHandler* handler, std::string_view message)
{
    handler->SendSysMessage(message);
    handler->SetSentErrorMessage(true);
    return false;
}

bool IsOwnedProjection(Player const* owner, uint32 entry)
{
    NpcBotData const* data = BotDataMgr::SelectNpcBotData(entry);
    return data && data->owner == owner->GetGUID().GetCounter();
}

bool DismissProjection(Player* owner, uint32 entry)
{
    if (!entry || !IsOwnedProjection(owner, entry))
        return false;

    for (auto const& [guid, bot] : *owner->GetBotMgr()->GetBotMap())
    {
        if (bot && bot->GetEntry() == entry)
        {
            owner->GetBotMgr()->RemoveBot(guid, BOT_REMOVE_DISMISS);
            return true;
        }
    }

    BotDataMgr::DespawnAltBot(entry);
    return true;
}

uint32 ActiveProjectionCount(Player const* owner)
{
    uint32 count = 0;
    for (uint32 entry : BotDataMgr::GetAltBotEntriesByOwner(owner->GetGUID().GetCounter()))
        if (!BotDataMgr::IsAltBotPendingDespawn(entry))
            ++count;
    return count;
}

bool AddAlt(ChatHandler* handler, std::string_view args)
{
    Player* owner = handler->GetSession() ? handler->GetSession()->GetPlayer() : nullptr;
    if (!owner)
        return false;
    if (!AltBotsEnabled())
        return Fail(handler, "Alt bots are disabled in the server configuration.");
    if (PlayerIsInsideInstancedMap(owner))
        return Fail(handler, "Alt bots cannot be added while you are inside a dungeon, raid, battleground, or arena. Leave the instance, add the alt bot, then enter together.");
    if (PlayerHasActivePvPContext(owner))
        return Fail(handler, "Alt bots cannot be added while you are queued for or inside a battleground or arena.");
    if (sConfigMgr->GetOption<bool>("NpcBot.AltBots.AutoGroup", true) && GroupHasActivePvPContext(owner->GetGroup()))
        return Fail(handler, "Alt bots cannot be added with automatic grouping while a group member is queued for or inside a battleground or arena.");

    std::optional<std::string> normalizedName = NormalizeAltName(args);
    if (!normalizedName)
        return Fail(handler, "Usage: .altbot add <character name>");

    std::optional<AltCharacterRecord> record = FindAccountCharacter(owner, *normalizedName);
    if (!record)
        return Fail(handler, "That character was not found on your account.");
    if (record->guid == owner->GetGUID().GetCounter())
        return Fail(handler, "Your currently logged-in character cannot be added as an alt bot.");
    if (record->online)
        return Fail(handler, "That character is online and cannot be added as an alt bot.");
    if (!IsPlayerBotClass(record->playerClass))
        return Fail(handler, "That character's class is not supported by NPCBots.");
    if (!BotCfg::IsClassEnabled(record->playerClass))
        return Fail(handler, "That NPCBot class is disabled in the server configuration.");

    if (uint32 existingEntry = BotDataMgr::FindAltBotEntryByCharacterGuid(record->guid, true))
    {
        if (BotDataMgr::IsAltBotPendingDespawn(existingEntry))
            return Fail(handler, "That alt bot is still being cleaned up. Try adding it again in a moment.");
        return Fail(handler, "That character is already active as an alt bot.");
    }

    uint32 maxActive = MaxActiveAltBots();
    if (maxActive && ActiveProjectionCount(owner) >= maxActive)
    {
        handler->PSendSysMessage("You already have the configured maximum of {} active alt bots.", maxActive);
        handler->SetSentErrorMessage(true);
        return false;
    }

    NpcBotAltSnapshot snapshot = BuildSnapshot(*record);
    uint8 spec = snapshot.spec;
    std::string error;
    Creature* bot = BotDataMgr::CreateAltBot(owner, std::move(snapshot), &error);
    if (!bot)
        return Fail(handler, error.empty() ? "The alt bot could not be created." : std::string_view(error));

    handler->PSendSysMessage("Added {} as a level {} {} {} alt bot.", record->name, uint32(record->level), SpecName(spec), ClassName(record->playerClass));
    return true;
}

void FinishAltRefresh(uint32 ownerGuid, uint32 characterGuid, std::string const& name, uint8 attemptsRemaining)
{
    Player* owner = ObjectAccessor::FindConnectedPlayer(ObjectGuid::Create<HighGuid::Player>(ownerGuid));
    if (!owner || !owner->GetSession())
    {
        ClearAltBotRefreshRequest(ownerGuid, characterGuid);
        return;
    }

    if (uint32 entry = BotDataMgr::FindAltBotEntryByCharacterGuid(characterGuid, true))
    {
        // A non-pending projection means the owner already re-added it by
        // hand while this refresh was waiting; do not create a duplicate.
        if (!BotDataMgr::IsAltBotPendingDespawn(entry))
            return;

        if (!attemptsRemaining)
        {
            ClearAltBotRefreshRequest(ownerGuid, characterGuid);
            ChatHandler(owner->GetSession()).PSendSysMessage("Could not finish refreshing {} because the old projection did not finish cleanup.", name);
            return;
        }

        owner->m_Events.AddEventAtOffset(
            [ownerGuid, characterGuid, name, attemptsRemaining]
            {
                FinishAltRefresh(ownerGuid, characterGuid, name, attemptsRemaining - 1);
            },
            Milliseconds(100));
        return;
    }

    ChatHandler refreshHandler(owner->GetSession());
    if (!AddAlt(&refreshHandler, name))
        ClearAltBotRefreshRequest(ownerGuid, characterGuid);
}

std::string_view RoleName(uint32 roles)
{
    if (roles & BOT_ROLE_TANK)
        return "tank";
    if (roles & BOT_ROLE_HEAL)
        return "healer";
    return "damage";
}

enum AltBotAddonStatus : uint8
{
    ALTBOT_ADDON_AVAILABLE = 0,
    ALTBOT_ADDON_CURRENT_CHARACTER = 1,
    ALTBOT_ADDON_ONLINE = 2,
    ALTBOT_ADDON_ACTIVE = 3,
    ALTBOT_ADDON_DISMISSING = 4,
    ALTBOT_ADDON_ACTIVE_ELSEWHERE = 5,
    ALTBOT_ADDON_CLASS_DISABLED = 6,
};

uint8 GetAltBotAddonRole(uint8 spec, uint32 roles)
{
    if ((roles & BOT_ROLE_MASK_MAIN) == (DetermineAltRoles(spec) & BOT_ROLE_MASK_MAIN))
        return 0; // Automatic role derived from the active talent specialization.
    if (roles & BOT_ROLE_TANK)
        return 1;
    if (roles & BOT_ROLE_HEAL)
        return 2;
    return 3;
}

AltBotAddonStatus GetAltBotAddonStatus(Player const* owner, AltCharacterRecord const& record, uint32 entry)
{
    if (record.guid == owner->GetGUID().GetCounter())
        return ALTBOT_ADDON_CURRENT_CHARACTER;
    if (record.online)
        return ALTBOT_ADDON_ONLINE;
    if (entry && BotDataMgr::IsAltBotPendingDespawn(entry))
        return ALTBOT_ADDON_DISMISSING;
    if (entry)
        return IsOwnedProjection(owner, entry) ? ALTBOT_ADDON_ACTIVE : ALTBOT_ADDON_ACTIVE_ELSEWHERE;
    if (!IsPlayerBotClass(record.playerClass) || !BotCfg::IsClassEnabled(record.playerClass))
        return ALTBOT_ADDON_CLASS_DISABLED;
    return ALTBOT_ADDON_AVAILABLE;
}

void SendAltBotAddonRoster(Player* owner)
{
    if (!owner || !owner->GetSession())
        return;

    uint32 const ownerLevel = owner->GetLevel();
    uint32 const maxActive = MaxActiveAltBots();
    std::vector<uint32> const ownerEntries = BotDataMgr::GetAltBotEntriesByOwner(owner->GetGUID().GetCounter());
    uint32 activeCount = 0;
    for (uint32 entry : ownerEntries)
        if (!BotDataMgr::IsAltBotPendingDespawn(entry))
            ++activeCount;
    uint32 const occupiedCount = ownerEntries.size();
    bool const rejectAboveOwner = sConfigMgr->GetOption<bool>("NpcBot.AltBots.RejectAboveOwnerLevel", false);
    bool const autoGroup = sConfigMgr->GetOption<bool>("NpcBot.AltBots.AutoGroup", true);
    bool const pvpBlocked = PlayerHasActivePvPContext(owner) || (autoGroup && GroupHasActivePvPContext(owner->GetGroup()));

    SendAltBotAddonMessage(owner, Acore::StringFormat("B|1|{}|{}|{}|{}|{}|{}|{}",
        AltBotsEnabled() ? 1 : 0, maxActive, activeCount, occupiedCount, ownerLevel,
        rejectAboveOwner ? 1 : 0, pvpBlocked ? 1 : 0));

    CharacterDatabasePreparedStatement* stmt = CharacterDatabase.GetPreparedStatement(CHAR_SEL_ALTBOT_CHARACTERS_BY_ACCOUNT);
    stmt->SetData(0, owner->GetSession()->GetAccountId());
    PreparedQueryResult result = CharacterDatabase.Query(stmt);
    uint32 rowCount = 0;
    if (result)
    {
        do
        {
            AltCharacterRecord record = ReadCharacterRecord(result->Fetch());
            uint32 const entry = BotDataMgr::FindAltBotEntryByCharacterGuid(record.guid, true);
            AltBotAddonStatus const status = GetAltBotAddonStatus(owner, record, entry);
            bool const ownedProjection = entry && IsOwnedProjection(owner, entry);

            uint8 spec = 0;
            uint8 role = 0;

            uint32 level = std::max<uint8>(record.level, 1);
            uint32 xp = record.xp;
            uint32 nextLevelXP = level < sWorld->getIntConfig(CONFIG_MAX_PLAYER_LEVEL) ? sObjectMgr->GetXPForLevel(level) : 0;
            uint32 levelCap = ownerLevel;
            bool canGainXP = false;

            if (ownedProjection)
            {
                if (NpcBotData const* data = BotDataMgr::SelectNpcBotData(entry))
                {
                    spec = data->spec;
                    role = GetAltBotAddonRole(spec, data->roles);
                }

                NpcBotAltProgress progress;
                if (BotDataMgr::GetAltBotProgress(entry, owner, progress))
                {
                    level = progress.level;
                    xp = progress.xp;
                    nextLevelXP = progress.nextLevelXP;
                    levelCap = progress.levelCap;
                    canGainXP = status == ALTBOT_ADDON_ACTIVE && progress.canGainXP;
                }
            }

            SendAltBotAddonMessage(owner, Acore::StringFormat("R|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}",
                record.guid, ownedProjection ? entry : 0, record.name, uint32(record.race), uint32(record.playerClass),
                level, xp, nextLevelXP, levelCap, canGainXP ? 1 : 0, uint32(status), uint32(spec), uint32(role)));
            ++rowCount;
        } while (result->NextRow());
    }

    SendAltBotAddonMessage(owner, Acore::StringFormat("E|{}", rowCount));
}

void SendAltBotAddonProgress(Player* owner)
{
    if (!owner || !owner->GetSession())
        return;

    std::vector<uint32> const entries = BotDataMgr::GetAltBotEntriesByOwner(owner->GetGUID().GetCounter());
    uint32 activeCount = 0;
    for (uint32 entry : entries)
        if (!BotDataMgr::IsAltBotPendingDespawn(entry))
            ++activeCount;
    bool const autoGroup = sConfigMgr->GetOption<bool>("NpcBot.AltBots.AutoGroup", true);
    bool const pvpBlocked = PlayerHasActivePvPContext(owner) || (autoGroup && GroupHasActivePvPContext(owner->GetGroup()));
    SendAltBotAddonMessage(owner, Acore::StringFormat("A|{}|{}|{}|{}|{}|{}|{}",
        activeCount, entries.size(), uint32(owner->GetLevel()), pvpBlocked ? 1 : 0, AltBotsEnabled() ? 1 : 0,
        MaxActiveAltBots(), sConfigMgr->GetOption<bool>("NpcBot.AltBots.RejectAboveOwnerLevel", false) ? 1 : 0));

    uint32 rowCount = 0;
    for (uint32 entry : entries)
    {
        uint32 const characterGuid = BotDataMgr::GetAltBotCharacterGuid(entry);
        if (!characterGuid)
            continue;

        NpcBotAltProgress progress;
        if (!BotDataMgr::GetAltBotProgress(entry, owner, progress))
            continue;

        bool const dismissing = BotDataMgr::IsAltBotPendingDespawn(entry);
        NpcBotData const* data = BotDataMgr::SelectNpcBotData(entry);
        uint8 const spec = data ? data->spec : 0;
        uint8 const role = data ? GetAltBotAddonRole(spec, data->roles) : 0;
        uint8 const status = dismissing ? ALTBOT_ADDON_DISMISSING : ALTBOT_ADDON_ACTIVE;

        SendAltBotAddonMessage(owner, Acore::StringFormat("P|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}",
            characterGuid, entry, uint32(progress.level), progress.xp, progress.nextLevelXP, uint32(progress.levelCap),
            !dismissing && progress.canGainXP ? 1 : 0, uint32(status), uint32(spec), uint32(role)));
        ++rowCount;
    }

    SendAltBotAddonMessage(owner, Acore::StringFormat("Z|{}", rowCount));
}

void ApplyProjectionRoles(Creature* bot, uint32 desiredRoles)
{
    bot_ai* ai = bot->GetBotAI();
    if (!ai)
        return;

    // A main-role override must not discard unrelated NPCBot behavior such as
    // gathering or autoloot roles which the owner may have toggled separately.
    desiredRoles |= ai->GetBotRoles() & ~(BOT_ROLE_MASK_MAIN | BOT_ROLE_PARTY);
    BotDataMgr::UpdateNpcBotData(bot->GetEntry(), NPCBOT_UPDATE_ROLES, &desiredRoles);

    static constexpr std::array<uint32, 6> roleBits =
    {
        BOT_ROLE_TANK, BOT_ROLE_TANK_OFF, BOT_ROLE_DPS, BOT_ROLE_HEAL, BOT_ROLE_RANGED, BOT_ROLE_PARTY
    };
    for (uint32 role : roleBits)
        if (bool(ai->GetBotRoles() & role) != bool(desiredRoles & role))
            ai->ToggleRole(role, true);

    // ToggleRole persists its intermediate masks; make the final transient mask exact.
    BotDataMgr::UpdateNpcBotData(bot->GetEntry(), NPCBOT_UPDATE_ROLES, &desiredRoles);
}
}

class altbot_commandscript : public CommandScript
{
public:
    altbot_commandscript() : CommandScript("altbot_commandscript") { }

    ChatCommandTable GetCommands() const override
    {
        static ChatCommandTable altBotCommands =
        {
            { "list",    HandleList,    rbac::RBAC_PERM_COMMAND_NPCBOT, Console::No },
            { "add",     HandleAdd,     rbac::RBAC_PERM_COMMAND_NPCBOT, Console::No },
            { "summon",  HandleAdd,     rbac::RBAC_PERM_COMMAND_NPCBOT, Console::No },
            { "dismiss", HandleDismiss, rbac::RBAC_PERM_COMMAND_NPCBOT, Console::No },
            { "refresh", HandleRefresh, rbac::RBAC_PERM_COMMAND_NPCBOT, Console::No },
            { "role",    HandleRole,    rbac::RBAC_PERM_COMMAND_NPCBOT, Console::No },
        };
        static ChatCommandTable commands =
        {
            { "altbot", altBotCommands },
        };
        return commands;
    }

    static bool HandleList(ChatHandler* handler)
    {
        Player* owner = handler->GetSession() ? handler->GetSession()->GetPlayer() : nullptr;
        if (!owner)
            return false;

        CharacterDatabasePreparedStatement* stmt = CharacterDatabase.GetPreparedStatement(CHAR_SEL_ALTBOT_CHARACTERS_BY_ACCOUNT);
        stmt->SetData(0, owner->GetSession()->GetAccountId());
        PreparedQueryResult result = CharacterDatabase.Query(stmt);
        if (!result)
        {
            handler->SendSysMessage("No characters were found on this account.");
            return true;
        }

        handler->SendSysMessage("Alt bot characters:");
        do
        {
            AltCharacterRecord record = ReadCharacterRecord(result->Fetch());
            std::string_view status = "available";
            uint32 entry = BotDataMgr::FindAltBotEntryByCharacterGuid(record.guid, true);
            if (record.guid == owner->GetGUID().GetCounter())
                status = "current character";
            else if (record.online)
                status = "online";
            else if (entry && BotDataMgr::IsAltBotPendingDespawn(entry))
                status = "dismissing";
            else if (entry)
                status = IsOwnedProjection(owner, entry) ? "active" : "active for another owner";
            else if (!IsPlayerBotClass(record.playerClass) || !BotCfg::IsClassEnabled(record.playerClass))
                status = "class disabled";

            handler->PSendSysMessage("- {}: level {} {} ({})", record.name, uint32(record.level), ClassName(record.playerClass), status);
        } while (result->NextRow());

        return true;
    }

    static bool HandleAdd(ChatHandler* handler, std::string_view args)
    {
        return AddAlt(handler, args);
    }

    static bool HandleDismiss(ChatHandler* handler, std::string_view args)
    {
        Player* owner = handler->GetSession() ? handler->GetSession()->GetPlayer() : nullptr;
        if (!owner)
            return false;

        std::vector<std::string_view> const tokens = Acore::Tokenize(args, ' ', false);
        if (tokens.size() != 1)
            return Fail(handler, "Usage: .altbot dismiss <character name|all>");

        if (tokens.front() == "all")
        {
            std::vector<uint32> entries = BotDataMgr::GetAltBotEntriesByOwner(owner->GetGUID().GetCounter());
            uint32 dismissed = 0;
            for (uint32 entry : entries)
                if (!BotDataMgr::IsAltBotPendingDespawn(entry) && DismissProjection(owner, entry))
                    ++dismissed;

            handler->PSendSysMessage("Dismissed {} alt bot{}.", dismissed, dismissed == 1 ? "" : "s");
            return true;
        }

        std::optional<std::string> normalizedName = NormalizeAltName(args);
        if (!normalizedName)
            return Fail(handler, "Usage: .altbot dismiss <character name|all>");
        std::optional<AltCharacterRecord> record = FindAccountCharacter(owner, *normalizedName);
        if (!record)
            return Fail(handler, "That character was not found on your account.");

        uint32 entry = BotDataMgr::FindAltBotEntryByCharacterGuid(record->guid, true);
        if (!entry || !IsOwnedProjection(owner, entry))
            return Fail(handler, "That character is not one of your active alt bots.");
        if (BotDataMgr::IsAltBotPendingDespawn(entry))
            return Fail(handler, "That alt bot is already being dismissed.");

        DismissProjection(owner, entry);
        handler->PSendSysMessage("Dismissed alt bot {}.", record->name);
        return true;
    }

    static bool HandleRefresh(ChatHandler* handler, std::string_view args)
    {
        Player* owner = handler->GetSession() ? handler->GetSession()->GetPlayer() : nullptr;
        if (!owner)
            return false;
        if (PlayerIsInsideInstancedMap(owner))
            return Fail(handler, "Alt bots cannot be refreshed while you are inside a dungeon, raid, battleground, or arena. Leave the instance before refreshing the alt bot.");

        std::optional<std::string> normalizedName = NormalizeAltName(args);
        if (!normalizedName)
            return Fail(handler, "Usage: .altbot refresh <character name>");
        std::optional<AltCharacterRecord> record = FindAccountCharacter(owner, *normalizedName);
        if (!record)
            return Fail(handler, "That character was not found on your account.");

        uint32 entry = BotDataMgr::FindAltBotEntryByCharacterGuid(record->guid, true);
        if (entry && !IsOwnedProjection(owner, entry))
            return Fail(handler, "That character's alt bot is controlled by another owner.");

        uint32 const ownerGuid = owner->GetGUID().GetCounter();
        uint32 const characterGuid = record->guid;
        uint32 const now = uint32(GameTime::GetGameTimeMS().count());
        if (uint32 const remainingMs = GetAltBotRefreshCooldownRemainingMs(ownerGuid, characterGuid, now))
        {
            uint32 const remainingSeconds = (remainingMs + 999) / 1000;
            return Fail(handler, Acore::StringFormat("Alt bot {} was refreshed recently. Please wait {} more second{} before refreshing it again.",
                record->name, remainingSeconds, remainingSeconds == 1 ? "" : "s"));
        }

        if (entry && BotDataMgr::IsAltBotPendingDespawn(entry))
            return Fail(handler, "That alt bot snapshot is already being cleaned up.");

        MarkAltBotRefreshRequest(ownerGuid, characterGuid, now);
        if (!entry)
        {
            if (AddAlt(handler, args))
                return true;

            ClearAltBotRefreshRequest(ownerGuid, characterGuid);
            return false;
        }

        if (!DismissProjection(owner, entry))
        {
            ClearAltBotRefreshRequest(ownerGuid, characterGuid);
            return Fail(handler, "That alt bot could not be prepared for refresh.");
        }

        std::string const characterName = record->name;
        owner->m_Events.AddEventAtOffset(
            [ownerGuid, characterGuid, characterName]
            {
                FinishAltRefresh(ownerGuid, characterGuid, characterName, 50);
            },
            Milliseconds(100));
        handler->PSendSysMessage("Refreshing alt bot {} from its latest character data...", record->name);
        return true;
    }

    static bool HandleRole(ChatHandler* handler, std::string_view args)
    {
        Player* owner = handler->GetSession() ? handler->GetSession()->GetPlayer() : nullptr;
        if (!owner)
            return false;

        std::vector<std::string_view> tokens = Acore::Tokenize(args, ' ', false);
        if (tokens.size() != 2)
            return Fail(handler, "Usage: .altbot role <character name> <auto|tank|heal|dps>");

        std::string normalizedName(tokens[0]);
        if (!normalizePlayerName(normalizedName))
            return Fail(handler, "Invalid character name.");
        std::optional<AltCharacterRecord> record = FindAccountCharacter(owner, normalizedName);
        if (!record)
            return Fail(handler, "That character was not found on your account.");

        uint32 entry = BotDataMgr::FindAltBotEntryByCharacterGuid(record->guid);
        if (!entry || !IsOwnedProjection(owner, entry))
            return Fail(handler, "That character is not one of your active alt bots.");

        Creature* bot = nullptr;
        for (auto const& [_, candidate] : *owner->GetBotMgr()->GetBotMap())
            if (candidate && candidate->GetEntry() == entry)
            {
                bot = candidate;
                break;
            }
        if (!bot || !bot->GetBotAI())
            return Fail(handler, "That alt bot is not ready yet.");

        NpcBotData const* data = BotDataMgr::SelectNpcBotData(entry);
        if (!data)
            return Fail(handler, "That alt bot's transient data is unavailable.");

        std::string role(tokens[1]);
        std::transform(role.begin(), role.end(), role.begin(), [](unsigned char c) { return char(std::tolower(c)); });

        uint32 roles = 0;
        uint32 requestedMainRole = 0;
        uint32 const partyRole = bot->GetBotAI()->GetBotRoles() & BOT_ROLE_PARTY;
        if (role == "auto")
            roles = (DetermineAltRoles(data->spec) & ~BOT_ROLE_PARTY) | partyRole;
        else if (role == "tank")
        {
            requestedMainRole = BOT_ROLE_TANK;
            // Keep explicit tank overrides combat-active for the same reason as automatic tank roles.
            roles = partyRole | requestedMainRole | BOT_ROLE_DPS;
        }
        else if (role == "heal")
        {
            requestedMainRole = BOT_ROLE_HEAL;
            roles = partyRole | requestedMainRole | BOT_ROLE_RANGED;
        }
        else if (role == "dps")
        {
            requestedMainRole = BOT_ROLE_DPS;
            roles = partyRole | requestedMainRole | (BotDataMgr::IsMeleeSpec(data->spec) ? 0u : uint32(BOT_ROLE_RANGED));
        }
        else
            return Fail(handler, "Role must be auto, tank, heal, or dps.");

        if (requestedMainRole && !(BotDataMgr::GetViableRolesForClass(record->playerClass) & requestedMainRole))
            return Fail(handler, Acore::StringFormat("A {} NPCBot cannot perform that role.", ClassName(record->playerClass)));

        ApplyProjectionRoles(bot, roles);
        handler->PSendSysMessage("Set alt bot {} to {} role{}.", record->name, RoleName(roles), role == "auto" ? " (auto)" : "");
        return true;
    }
};

class altbot_player_script : public PlayerScript
{
public:
    altbot_player_script() : PlayerScript("altbot_player_script", {
        PLAYERHOOK_ON_LOGIN,
        PLAYERHOOK_ON_LOGOUT,
        PLAYERHOOK_CAN_PLAYER_USE_PRIVATE_CHAT
    }) { }

    void OnPlayerLogin(Player* player) override
    {
        uint32 entry = BotDataMgr::FindAltBotEntryByCharacterGuid(player->GetGUID().GetCounter(), true);
        if (!entry || BotDataMgr::IsAltBotPendingDespawn(entry))
            return;

        NpcBotData const* data = BotDataMgr::SelectNpcBotData(entry);
        Player* owner = data && data->owner ? ObjectAccessor::FindConnectedPlayer(ObjectGuid(HighGuid::Player, 0, data->owner)) : nullptr;
        if (owner && DismissProjection(owner, entry))
            return;

        BotDataMgr::DespawnAltBot(entry);
    }

    void OnPlayerLogout(Player* player) override
    {
        if (player)
        {
            uint32 const playerGuid = player->GetGUID().GetCounter();
            _lastFullRosterRequestMs.erase(playerGuid);
            AltBotRefreshRequestMsByOwner.erase(playerGuid);
        }
    }

    bool OnPlayerCanUseChat(Player* player, uint32 type, uint32 language, std::string& msg, Player* receiver) override
    {
        if (type != CHAT_MSG_WHISPER || language != LANG_ADDON || !player || receiver != player)
            return true;

        std::string_view raw(msg);
        if (!raw.starts_with(ALTBOT_ADDON_PREFIX) || raw.size() <= ALTBOT_ADDON_PREFIX.size() ||
            raw[ALTBOT_ADDON_PREFIX.size()] != '\t')
            return true;

        std::string_view const request = raw.substr(ALTBOT_ADDON_PREFIX.size() + 1);
        if (request == "REQ")
        {
            uint32 const playerGuid = player->GetGUID().GetCounter();
            uint32 const now = GameTime::GetGameTimeMS().count();
            auto const itr = _lastFullRosterRequestMs.find(playerGuid);
            if (itr != _lastFullRosterRequestMs.end() && now - itr->second < 500)
                return false;

            _lastFullRosterRequestMs[playerGuid] = now;
            SendAltBotAddonRoster(player);
        }
        else if (request == "POLL")
            SendAltBotAddonProgress(player);
        else
            return true;

        return false;
    }

private:
    std::unordered_map<uint32, uint32> _lastFullRosterRequestMs;
};

void AddSC_altbot_scripts()
{
    new altbot_commandscript();
    new altbot_player_script();
}
