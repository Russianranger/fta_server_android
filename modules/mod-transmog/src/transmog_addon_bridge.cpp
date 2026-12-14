#include "Transmogrification.h"
#include "TransmogAccountSets.h"
#include "CustomizationTextureKey.h"
#include "TransmogEyeHalo.h"

#include "CharacterCache.h"
#include "Chat.h"
#include "Config.h"
#include "DBCStores.h"
#include "DatabaseEnv.h"
#include "GlobalScript.h"
#include "Item.h"
#include "Map.h"
#include "ObjectMgr.h"
#include "Player.h"
#include "ReputationMgr.h"
#include "ScriptMgr.h"
#include "SpellAuraEffects.h"
#include "StringFormat.h"
#include "UnitScript.h"
#include "UpdateData.h"
#include "UpdateMask.h"
#include "WorldPacket.h"
#include "WorldSession.h"

#include <algorithm>
#include <cctype>
#include <limits>
#include <mutex>
#include <sstream>
#include <string>
#include <string_view>
#include <tuple>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

namespace
{
constexpr char const* TRANSMOG_ADDON_PREFIX = "DinkleTmog";
constexpr uint32 TRANSMOG_ADDON_PAGE_SIZE = 6;
constexpr uint32 TRANSMOG_ADDON_MAX_PAYLOAD = 230;
constexpr uint32 NO_ENCHANT_VISUAL_ID = HIDDEN_ENCHANT_VISUAL_ID;
constexpr uint32 WEAPON_OPTIONS_FORMAT_VERSION = 1;
constexpr uint32 CUSTOMIZER_FORMAT_VERSION = 5;
constexpr size_t REMOTE_APPEARANCE_MAX_PLAYERS = 80;
constexpr uint8 GOBLIN_RACE_ID = 9;
constexpr uint8 BROKEN_RACE_ID = 14;
constexpr uint8 TUSKARR_RACE_ID = 17;
constexpr uint8 WORGEN_RACE_ID = 22;
constexpr uint32 SPELL_TWO_FORMS_HUMAN_FORM = 68995;

bool IsPresentationRace(uint32 race)
{
    switch (race)
    {
        case BROKEN_RACE_ID:
        case TUSKARR_RACE_ID:
            return true;
        default:
            return false;
    }
}

bool RequiresNativeTransportPresentation(uint32 race)
{
    return race == TUSKARR_RACE_ID;
}

std::mutex g_backSheathOwnerMutex;
std::unordered_set<uint32> g_backSheathOwners;
std::unordered_set<uint32> g_mainHandWeaponFlipOwners;
std::unordered_set<uint32> g_offHandWeaponFlipOwners;
std::unordered_set<uint32> g_mainHandReverseGripOwners;
std::unordered_set<uint32> g_offHandReverseGripOwners;

bool StartsWith(std::string_view text, std::string_view prefix)
{
    return text.size() >= prefix.size() && text.substr(0, prefix.size()) == prefix;
}

std::vector<std::string_view> Split(std::string_view text, char delimiter)
{
    std::vector<std::string_view> parts;
    size_t start = 0;
    while (start <= text.size())
    {
        size_t end = text.find(delimiter, start);
        if (end == std::string_view::npos)
            end = text.size();

        parts.emplace_back(text.substr(start, end - start));

        if (end == text.size())
            break;

        start = end + 1;
    }

    return parts;
}

bool ParseUInt(std::string_view text, uint32& value)
{
    if (text.empty())
        return false;

    uint64 result = 0;
    for (char c : text)
    {
        if (!std::isdigit(static_cast<unsigned char>(c)))
            return false;

        result = (result * 10) + static_cast<uint32>(c - '0');
        if (result > std::numeric_limits<uint32>::max())
            return false;
    }

    value = static_cast<uint32>(result);
    return true;
}

std::string ToLower(std::string_view text)
{
    std::string out(text);
    std::transform(out.begin(), out.end(), out.begin(), [](unsigned char c)
    {
        return static_cast<char>(std::tolower(c));
    });
    return out;
}

uint8 EquipmentSlotFromVisibleField(uint32 visibleField)
{
    if (visibleField < PLAYER_VISIBLE_ITEM_1_ENTRYID || visibleField > PLAYER_VISIBLE_ITEM_19_ENTRYID)
        return EQUIPMENT_SLOT_END;

    uint32 offset = visibleField - PLAYER_VISIBLE_ITEM_1_ENTRYID;
    if (offset % 2)
        return EQUIPMENT_SLOT_END;

    uint32 slot = offset / 2;
    return slot < EQUIPMENT_SLOT_END ? static_cast<uint8>(slot) : EQUIPMENT_SLOT_END;
}

uint32 VisibleFieldFromEquipmentSlot(uint8 slot)
{
    return PLAYER_VISIBLE_ITEM_1_ENTRYID + (slot * 2);
}

bool IsAddonSupportedEquipmentSlot(uint8 slot)
{
    switch (slot)
    {
        case EQUIPMENT_SLOT_HEAD:
        case EQUIPMENT_SLOT_SHOULDERS:
        case EQUIPMENT_SLOT_BODY:
        case EQUIPMENT_SLOT_CHEST:
        case EQUIPMENT_SLOT_WAIST:
        case EQUIPMENT_SLOT_LEGS:
        case EQUIPMENT_SLOT_FEET:
        case EQUIPMENT_SLOT_WRISTS:
        case EQUIPMENT_SLOT_HANDS:
        case EQUIPMENT_SLOT_BACK:
        case EQUIPMENT_SLOT_MAINHAND:
        case EQUIPMENT_SLOT_OFFHAND:
        case EQUIPMENT_SLOT_RANGED:
        case EQUIPMENT_SLOT_TABARD:
            return true;
        default:
            return false;
    }
}

bool IsEnchantVisualEquipmentSlot(uint8 slot)
{
    return slot == EQUIPMENT_SLOT_MAINHAND || slot == EQUIPMENT_SLOT_OFFHAND;
}

void SendAddonMessage(Player* player, std::string const& payload)
{
    if (!player || !player->GetSession())
        return;

    std::string message = std::string(TRANSMOG_ADDON_PREFIX) + "\t" + payload;
    WorldPacket data;
    ChatHandler::BuildChatPacket(data, CHAT_MSG_WHISPER, LANG_ADDON, player, player, message);
    player->GetSession()->SendPacket(&data);
}

uint8 GetCharacterDatabaseAsyncWorkerThreads()
{
    // DatabaseLoader uses this same value when it creates the async pool.
    static uint8 const asyncWorkerThreads =
        sConfigMgr->GetOption<uint8>("CharacterDatabase.WorkerThreads", 1);
    return asyncWorkerThreads;
}

void PersistWeaponPlacementOptions(std::string const& statement)
{
    // With multiple workers, separately queued upserts can complete out of order.
    if (GetCharacterDatabaseAsyncWorkerThreads() == 1)
        CharacterDatabase.Execute(statement);
    else
        CharacterDatabase.DirectExecute(statement);
}

struct HandWeaponFlipState
{
    bool mainHand = false;
    bool offHand = false;
    bool mainHandReverse = false;
    bool offHandReverse = false;
};

struct WeaponPlacementState
{
    bool backSheath = false;
    HandWeaponFlipState hand;
};

WeaponPlacementState LoadWeaponPlacementState(uint32 ownerId)
{
    if (!ownerId)
        return {};

    QueryResult result = CharacterDatabase.Query(
        "SELECT `BackSheathFlip`, `MainHandWeaponFlip`, `OffHandWeaponFlip`, "
        "`MainHandReverseGrip`, `OffHandReverseGrip` "
        "FROM `custom_transmogrification_character_options` "
        "WHERE `Owner` = {} LIMIT 1",
        ownerId);
    if (!result)
        return {};

    Field* fields = result->Fetch();
    return {
        fields[0].Get<uint32>() == 1,
        {
            fields[1].Get<uint32>() == 1,
            fields[2].Get<uint32>() == 1,
            fields[3].Get<uint32>() == 1,
            fields[4].Get<uint32>() == 1
        }
    };
}

void CacheBackSheathFlip(uint32 ownerId, bool enabled)
{
    if (!ownerId)
        return;

    std::lock_guard<std::mutex> lock(g_backSheathOwnerMutex);
    if (enabled)
        g_backSheathOwners.insert(ownerId);
    else
        g_backSheathOwners.erase(ownerId);
}

bool IsBackSheathFlipEnabled(uint32 ownerId)
{
    if (!ownerId)
        return false;

    std::lock_guard<std::mutex> lock(g_backSheathOwnerMutex);
    return g_backSheathOwners.find(ownerId) != g_backSheathOwners.end();
}

void CacheHandWeaponFlipState(
    uint32 ownerId, HandWeaponFlipState const& state)
{
    if (!ownerId)
        return;

    std::lock_guard<std::mutex> lock(g_backSheathOwnerMutex);
    if (state.mainHand)
        g_mainHandWeaponFlipOwners.insert(ownerId);
    else
        g_mainHandWeaponFlipOwners.erase(ownerId);
    if (state.offHand)
        g_offHandWeaponFlipOwners.insert(ownerId);
    else
        g_offHandWeaponFlipOwners.erase(ownerId);
    if (state.mainHandReverse)
        g_mainHandReverseGripOwners.insert(ownerId);
    else
        g_mainHandReverseGripOwners.erase(ownerId);
    if (state.offHandReverse)
        g_offHandReverseGripOwners.insert(ownerId);
    else
        g_offHandReverseGripOwners.erase(ownerId);
}

HandWeaponFlipState GetHandWeaponFlipState(uint32 ownerId)
{
    if (!ownerId)
        return {};

    std::lock_guard<std::mutex> lock(g_backSheathOwnerMutex);
    return {
        g_mainHandWeaponFlipOwners.find(ownerId) !=
            g_mainHandWeaponFlipOwners.end(),
        g_offHandWeaponFlipOwners.find(ownerId) !=
            g_offHandWeaponFlipOwners.end(),
        g_mainHandReverseGripOwners.find(ownerId) !=
            g_mainHandReverseGripOwners.end(),
        g_offHandReverseGripOwners.find(ownerId) !=
            g_offHandReverseGripOwners.end()
    };
}

void SendSheathSnapshot(Player* player)
{
    if (!player)
        return;

    const uint32 ownerId = player->GetGUID().GetCounter();
    const bool backSheathFlip = IsBackSheathFlipEnabled(ownerId);
    SendAddonMessage(player, Acore::StringFormat(
        "SHEATH_STATE|1|{}", backSheathFlip ? 1 : 0));
    const HandWeaponFlipState handWeaponFlip = GetHandWeaponFlipState(ownerId);
    SendAddonMessage(player, Acore::StringFormat(
        "HAND_STATE|2|{}|{}|{}|{}",
        handWeaponFlip.mainHand ? 1 : 0,
        handWeaponFlip.offHand ? 1 : 0,
        handWeaponFlip.mainHandReverse ? 1 : 0,
        handWeaponFlip.offHandReverse ? 1 : 0));
}

struct RemoteHandWeaponFlipRecord
{
    uint64 ownerGuid = 0;
    HandWeaponFlipState state;
};

void BroadcastRemoteAppearanceState(
    Player* owner, std::string const& payload);
void BroadcastRemoteAppearanceSnapshot(Player* owner);

void SendNearbySheathSnapshot(Player* viewer, uint32 requestId)
{
    if (!viewer || !viewer->IsInWorld() || !viewer->GetMap())
        return;

    std::vector<uint64> backSheathOwners;
    backSheathOwners.reserve(16);
    std::vector<RemoteHandWeaponFlipRecord> handWeaponFlipOwners;
    handWeaponFlipOwners.reserve(16);
    size_t nearbyOwnerCount = 0;

    Map::PlayerList const& players = viewer->GetMap()->GetPlayers();
    for (MapReference const& reference : players)
    {
        Player* owner = reference.GetSource();
        if (!owner || owner == viewer || !owner->IsInWorld())
            continue;

        uint32 ownerId = owner->GetGUID().GetCounter();
        if (ownerId && IsBackSheathFlipEnabled(ownerId))
            backSheathOwners.push_back(owner->GetGUID().GetRawValue());
        HandWeaponFlipState handState = GetHandWeaponFlipState(ownerId);
        if (ownerId && (handState.mainHand || handState.offHand ||
            handState.mainHandReverse || handState.offHandReverse))
        {
            handWeaponFlipOwners.push_back({
                owner->GetGUID().GetRawValue(), handState });
        }

        if (++nearbyOwnerCount >= REMOTE_APPEARANCE_MAX_PLAYERS)
            break;
    }

    SendAddonMessage(viewer, Acore::StringFormat(
        "RSHEATH_BEGIN|{}|{}", requestId, backSheathOwners.size()));
    for (uint64 ownerGuid : backSheathOwners)
    {
        SendAddonMessage(viewer, Acore::StringFormat(
            "RSHEATH_PLAYER|{}|{}|{}|1",
            requestId,
            static_cast<uint32>(ownerGuid & 0xFFFFFFFFull),
            static_cast<uint32>(ownerGuid >> 32)));
    }
    SendAddonMessage(viewer, Acore::StringFormat(
        "RHAND_BEGIN|{}|{}", requestId, handWeaponFlipOwners.size()));
    for (RemoteHandWeaponFlipRecord const& record : handWeaponFlipOwners)
    {
        SendAddonMessage(viewer, Acore::StringFormat(
            "RHAND_PLAYER|{}|{}|{}|{}|{}|{}|{}",
            requestId,
            static_cast<uint32>(record.ownerGuid & 0xFFFFFFFFull),
            static_cast<uint32>(record.ownerGuid >> 32),
            record.state.mainHand ? 1 : 0,
            record.state.offHand ? 1 : 0,
            record.state.mainHandReverse ? 1 : 0,
            record.state.offHandReverse ? 1 : 0));
    }
    SendAddonMessage(viewer, Acore::StringFormat(
        "RHAND_END|{}|{}", requestId, handWeaponFlipOwners.size()));
    SendAddonMessage(viewer, Acore::StringFormat(
        "RSHEATH_END|{}|{}", requestId, backSheathOwners.size()));

    BroadcastRemoteAppearanceSnapshot(viewer);
}

void BroadcastRemoteAppearanceState(Player* owner, std::string const& payload)
{
    if (!owner || !owner->IsInWorld() || !owner->GetMap())
        return;

    Map::PlayerList const& players = owner->GetMap()->GetPlayers();
    for (MapReference const& reference : players)
    {
        Player* viewer = reference.GetSource();
        if (!viewer || viewer == owner || !viewer->IsInWorld())
            continue;
        SendAddonMessage(viewer, payload);
    }
}

void BroadcastRemoteAppearanceSnapshot(Player* owner)
{
    if (!owner)
        return;

    const uint32 ownerId = owner->GetGUID().GetCounter();
    const uint64 ownerGuid = owner->GetGUID().GetRawValue();
    const HandWeaponFlipState handState = GetHandWeaponFlipState(ownerId);
    BroadcastRemoteAppearanceState(owner, Acore::StringFormat(
        "RSHEATH_SET|{}|{}|{}",
        static_cast<uint32>(ownerGuid & 0xFFFFFFFFull),
        static_cast<uint32>(ownerGuid >> 32),
        IsBackSheathFlipEnabled(ownerId) ? 1 : 0));
    BroadcastRemoteAppearanceState(owner, Acore::StringFormat(
        "RHAND_SET|{}|{}|{}|{}|{}|{}",
        static_cast<uint32>(ownerGuid & 0xFFFFFFFFull),
        static_cast<uint32>(ownerGuid >> 32),
        handState.mainHand ? 1 : 0,
        handState.offHand ? 1 : 0,
        handState.mainHandReverse ? 1 : 0,
        handState.offHandReverse ? 1 : 0));
}

void BroadcastRemoteAppearanceClear(Player* owner)
{
    if (!owner)
        return;

    Map* map = owner->FindMap();
    if (!map)
        return;

    const uint32 ownerId = owner->GetGUID().GetCounter();
    const HandWeaponFlipState handState = GetHandWeaponFlipState(ownerId);
    if (!IsBackSheathFlipEnabled(ownerId) && !handState.mainHand &&
        !handState.offHand && !handState.mainHandReverse &&
        !handState.offHandReverse)
    {
        return;
    }

    const uint64 ownerGuid = owner->GetGUID().GetRawValue();
    const std::string sheathPayload = Acore::StringFormat(
        "RSHEATH_SET|{}|{}|0",
        static_cast<uint32>(ownerGuid & 0xFFFFFFFFull),
        static_cast<uint32>(ownerGuid >> 32));
    const std::string handPayload = Acore::StringFormat(
        "RHAND_SET|{}|{}|0|0|0|0",
        static_cast<uint32>(ownerGuid & 0xFFFFFFFFull),
        static_cast<uint32>(ownerGuid >> 32));

    Map::PlayerList const& players = map->GetPlayers();
    for (MapReference const& reference : players)
    {
        Player* viewer = reference.GetSource();
        if (!viewer || viewer == owner || !viewer->IsInWorld())
            continue;
        SendAddonMessage(viewer, sheathPayload);
        SendAddonMessage(viewer, handPayload);
    }
}

std::string JoinIds(std::vector<uint32> const& ids, size_t begin, size_t end)
{
    std::ostringstream out;
    for (size_t i = begin; i < end; ++i)
    {
        if (i != begin)
            out << ',';
        out << ids[i];
    }

    return out.str();
}

std::string EncodeAddonText(std::string_view text)
{
    std::string out;
    out.reserve(text.size());

    for (char c : text)
    {
        switch (c)
        {
            case '%':
                out += "%25";
                break;
            case '|':
                out += "%7C";
                break;
            case ',':
                out += "%2C";
                break;
            case ':':
                out += "%3A";
                break;
            default:
                out += std::iscntrl(static_cast<unsigned char>(c)) ? ' ' : c;
                break;
        }
    }

    return out;
}

std::string GetEnchantVisualName(Player* player, uint32 enchantId)
{
    if (enchantId == NO_ENCHANT_VISUAL_ID)
        return "No Weapon Glow";

    SpellItemEnchantmentEntry const* enchant = sSpellItemEnchantmentStore.LookupEntry(enchantId);
    if (!enchant)
        return Acore::StringFormat("Weapon Glow {}", enchantId);

    uint32 locale = DEFAULT_LOCALE;
    if (player && player->GetSession())
        locale = player->GetSession()->GetSessionDbLocaleIndex();

    char const* name = locale < 16 ? enchant->description[locale] : nullptr;
    if (!name || !*name)
        name = enchant->description[DEFAULT_LOCALE];

    return (name && *name) ? std::string(name) : Acore::StringFormat("Weapon Glow {}", enchantId);
}

void SendIdChunks(
    Player* player, std::string const& prefix, std::vector<uint32> const& ids,
    std::string const& suffix = {})
{
    std::string payload = prefix;
    bool hasAny = false;

    for (uint32 id : ids)
    {
        std::string encoded = std::to_string(id);
        size_t extra = (hasAny ? 1 : 0) + encoded.size();
        if (payload.size() + extra + suffix.size() > TRANSMOG_ADDON_MAX_PAYLOAD)
        {
            SendAddonMessage(player, payload + suffix);
            payload = prefix;
            hasAny = false;
        }

        if (hasAny)
            payload += ',';

        payload += encoded;
        hasAny = true;
    }

    if (hasAny || payload == prefix)
        SendAddonMessage(player, payload + suffix);
}

enum class CustomizerPart : uint32
{
    Skin = 0,
    Face = 1,
    HairStyle = 2,
    HairColor = 3,
    FacialStyle = 4,
    EyeColor = 5
};

struct AppearanceState
{
    uint8 skin = 0;
    uint8 face = 0;
    uint8 hairStyle = 0;
    uint8 hairColor = 0;
    uint8 facialStyle = 0;
};

AppearanceState GetAppearanceState(Player const* player)
{
    AppearanceState state;
    if (!player)
        return state;

    state.skin = player->GetByteValue(PLAYER_BYTES, PLAYER_BYTES_OFFSET_SKIN_ID);
    state.face = player->GetByteValue(PLAYER_BYTES, PLAYER_BYTES_OFFSET_FACE_ID);
    state.hairStyle = player->GetByteValue(PLAYER_BYTES, PLAYER_BYTES_OFFSET_HAIR_STYLE_ID);
    state.hairColor = player->GetByteValue(PLAYER_BYTES, PLAYER_BYTES_OFFSET_HAIR_COLOR_ID);
    state.facialStyle = player->GetByteValue(PLAYER_BYTES_2, PLAYER_BYTES_2_OFFSET_FACIAL_STYLE);
    return state;
}

bool IsSameAppearance(AppearanceState const& left, AppearanceState const& right)
{
    return left.skin == right.skin
        && left.face == right.face
        && left.hairStyle == right.hairStyle
        && left.hairColor == right.hairColor
        && left.facialStyle == right.facialStyle;
}

struct AppearanceContext
{
    uint8 race = 0;
    uint8 gender = GENDER_NONE;
};

AppearanceContext GetAppearanceContext(Player const* player)
{
    if (!player)
        return {};

    return {
        static_cast<uint8>(player->getRace(true)),
        player->GetByteValue(PLAYER_BYTES_3, PLAYER_BYTES_3_OFFSET_GENDER)
    };
}

enum CharSectionSourceFlags : uint32
{
    CHAR_SECTION_SOURCE_CHARACTER_CREATION = 0x01,
    CHAR_SECTION_SOURCE_BARBER_SHOP = 0x02,
    CHAR_SECTION_SOURCE_DEATH_KNIGHT = 0x04,
    CHAR_SECTION_SOURCE_PLAYER =
        CHAR_SECTION_SOURCE_CHARACTER_CREATION | CHAR_SECTION_SOURCE_BARBER_SHOP
};

bool IsSelectableCharSection(
    AppearanceContext const& context, CharSectionsEntry const* section,
    uint32 allowedSourceFlags)
{
    if (!section || section->Race != context.race || section->Gender != context.gender)
    {
        return false;
    }

    // CharSections flags are data-source flags, not a generic visibility
    // bitmask: 0x01 is character creation, 0x02 is barber-only, 0x04 is a
    // Death Knight variant, and 0x08 is an NPC skin. Callers explicitly select
    // the source families that make sense for the appearance part.
    if (!(section->Flags & allowedSourceFlags))
        return false;
    return true;
}

std::vector<uint32> CollectCharSectionValues(
    AppearanceContext const& context, uint32 baseSection, int32 matchVariation,
    int32 matchColor, bool collectVariation, uint32 allowedSourceFlags);

bool HasCharSection(
    AppearanceContext const& context, uint32 baseSection, uint32 variation, uint32 color,
    uint32 allowedSourceFlags)
{
    std::vector<uint32> values;
    if (baseSection == 0 && variation == 0)
    {
        values = CollectCharSectionValues(
            context, baseSection, 0, -1, false, allowedSourceFlags);
        return std::binary_search(values.begin(), values.end(), color);
    }
    if (baseSection == 1)
    {
        values = CollectCharSectionValues(
            context, baseSection, -1, static_cast<int32>(color), true,
            allowedSourceFlags);
        return std::binary_search(values.begin(), values.end(), variation);
    }
    if (baseSection == 3)
    {
        values = CollectCharSectionValues(
            context, baseSection, static_cast<int32>(variation), -1, false,
            allowedSourceFlags);
        return std::binary_search(values.begin(), values.end(), color);
    }

    for (CharSectionsEntry const* section : sCharSectionsStore)
    {
        if (IsSelectableCharSection(context, section, allowedSourceFlags)
            && section->BaseSection == baseSection
            && section->VariationIndex == variation
            && section->ColorIndex == color)
        {
            return true;
        }
    }
    return false;
}

bool HasHairGeoset(AppearanceContext const& context, uint32 variation)
{
    for (CharHairGeosetsEntry const* hair : sCharHairGeosetsStore)
    {
        if (hair->Race == context.race && hair->Gender == context.gender && hair->Variation == variation)
            return true;
    }
    return false;
}

bool HasFacialStyleGeoset(AppearanceContext const& context, uint32 variation)
{
    for (CharacterFacialHairStylesEntry const* facial : sCharacterFacialHairStylesStore)
    {
        if (facial->Race == context.race && facial->Gender == context.gender && facial->Variation == variation)
            return true;
    }
    return false;
}

void SortUnique(std::vector<uint32>& values)
{
    std::sort(values.begin(), values.end());
    values.erase(std::unique(values.begin(), values.end()), values.end());
}

uint64 CustomizationContextKey(uint32 race, uint32 gender)
{
    return static_cast<uint64>(race)
        | (static_cast<uint64>(gender) << 8);
}

uint64 CustomizationContextKey(AppearanceContext const& context)
{
    return CustomizationContextKey(context.race, context.gender);
}

uint64 CustomizationOptionKey(uint64 contextKey, uint32 option)
{
    return contextKey | (static_cast<uint64>(option) << 24);
}

struct CharSectionOptionIndex
{
    std::unordered_map<uint64, std::vector<uint32>> skins;
    std::unordered_map<uint64, std::vector<uint32>> facesBySkin;
    std::unordered_map<uint64, std::vector<uint32>> hairColorsByStyle;

    struct CompositeSkinOptions
    {
        bool legacyVoidFemale = false;
        std::vector<uint32> skinTones;
        std::vector<uint32> eyeColors;
        std::unordered_map<uint32, uint32> skinToneByColor;
        std::unordered_map<uint32, uint32> eyeColorByColor;
        std::unordered_map<uint32, uint32> colorBySkinToneAndEye;
    };

    std::unordered_map<uint64, CompositeSkinOptions> compositeSkins;
};

CharSectionOptionIndex const& GetCharSectionOptionIndex()
{
    static CharSectionOptionIndex const index = []
    {
        CharSectionOptionIndex result;
        struct CompositeSkinBuild
        {
            std::unordered_map<std::string, uint32> skinToneByTexture;
            std::unordered_map<std::string, uint32> eyeColorByTexture;
        };
        std::unordered_map<uint64, CompositeSkinBuild> compositeBuilds;

        for (CharSectionsEntry const* section : sCharSectionsStore)
        {
            if (!section
                || section->VariationIndex > std::numeric_limits<uint8>::max()
                || section->ColorIndex > std::numeric_limits<uint8>::max())
            {
                continue;
            }

            uint64 contextKey = CustomizationContextKey(
                section->Race, section->Gender);
            if (section->BaseSection == 0
                && section->VariationIndex == 0
                && (section->Flags & CHAR_SECTION_SOURCE_CHARACTER_CREATION))
            {
                result.skins[contextKey].push_back(section->ColorIndex);

                // New private texture filenames carry logical IDs independently of raw DBC slots.
                // Preserve the older female-only grid when using an older matching DBC package.
                if (section->Race == RACE_VOID_ELF || section->Race == RACE_HIGH_ELF || section->Race == RACE_EREDAR)
                {
                    uint32 const color = section->ColorIndex;
                    uint32 skinTone = 0;
                    uint32 eyeColor = 0;
                    char const* texture = section->TextureName[0];
                    std::string_view const family = section->Race == RACE_VOID_ELF ? "voidelf" :
                        section->Race == RACE_HIGH_ELF ? "highelf" : "eredar";
                    bool const explicitPair = texture && CustomizationTextureKey::ParseSkin(
                        ToLower(texture), family, skinTone, eyeColor);
                    bool const legacyPair = section->Race == RACE_VOID_ELF && !explicitPair &&
                        section->Gender == GENDER_FEMALE &&
                        texture && ToLower(texture).find("voidelffemaleskin00_") != std::string::npos &&
                        (color == 100 || (color / 16 < 6 && color % 16 < 12));
                    if (explicitPair || legacyPair)
                    {
                        if (legacyPair)
                        {
                            skinTone = color == 100 ? 100 : color % 16;
                            eyeColor = color == 100 ? 0 : color / 16;
                        }
                        auto& options = result.compositeSkins[contextKey];
                        options.legacyVoidFemale = options.legacyVoidFemale || legacyPair;
                        options.skinTones.push_back(skinTone);
                        options.eyeColors.push_back(eyeColor);
                        options.skinToneByColor[color] = skinTone;
                        options.eyeColorByColor[color] = eyeColor;
                        options.colorBySkinToneAndEye[skinTone | (eyeColor << 8)] = color;
                    }
                    continue;
                }

                char const* skinTexture = section->TextureName[0];
                char const* eyeTexture = section->TextureName[1];
                if (skinTexture && *skinTexture && eyeTexture && *eyeTexture
                    && ToLower(eyeTexture).find("eye") != std::string::npos)
                {
                    auto& build = compositeBuilds[contextKey];
                    auto& options = result.compositeSkins[contextKey];
                    uint32 skinTone = build.skinToneByTexture.try_emplace(
                        skinTexture, section->ColorIndex).first->second;
                    uint32 eyeColor = build.eyeColorByTexture.try_emplace(
                        eyeTexture, section->ColorIndex).first->second;
                    options.skinTones.push_back(skinTone);
                    options.eyeColors.push_back(eyeColor);
                    options.skinToneByColor[section->ColorIndex] = skinTone;
                    options.eyeColorByColor[section->ColorIndex] = eyeColor;
                    options.colorBySkinToneAndEye[
                        skinTone | (eyeColor << 8)] = section->ColorIndex;
                }
            }
            else if (section->BaseSection == 1
                && (section->Flags & CHAR_SECTION_SOURCE_CHARACTER_CREATION))
            {
                result.facesBySkin[
                    CustomizationOptionKey(contextKey, section->ColorIndex)]
                    .push_back(section->VariationIndex);
            }
            else if (section->BaseSection == 3
                && (section->Flags & CHAR_SECTION_SOURCE_PLAYER))
            {
                result.hairColorsByStyle[
                    CustomizationOptionKey(contextKey, section->VariationIndex)]
                    .push_back(section->ColorIndex);
            }
        }

        auto normalize = [](auto& optionsByKey)
        {
            for (auto& [key, values] : optionsByKey)
            {
                (void)key;
                SortUnique(values);
            }
        };
        normalize(result.skins);
        normalize(result.facesBySkin);
        normalize(result.hairColorsByStyle);

        for (auto itr = result.compositeSkins.begin(); itr != result.compositeSkins.end();)
        {
            auto& options = itr->second;
            SortUnique(options.skinTones);
            SortUnique(options.eyeColors);
            size_t expectedCombinations = options.skinTones.size() * options.eyeColors.size();
            if (options.legacyVoidFemale)
                expectedCombinations = 12 * 6 + 1;
            if (options.eyeColors.size() < 2
                || options.colorBySkinToneAndEye.size() != expectedCombinations
                || (((itr->first & 0xFF) == RACE_VOID_ELF || (itr->first & 0xFF) == RACE_HIGH_ELF ||
                     (itr->first & 0xFF) == RACE_EREDAR) &&
                    options.skinToneByColor.size() != result.skins[itr->first].size()))
            {
                itr = result.compositeSkins.erase(itr);
            }
            else
                ++itr;
        }
        return result;
    }();
    return index;
}

CharSectionOptionIndex::CompositeSkinOptions const* GetCompositeSkinOptions(
    AppearanceContext const& context)
{
    CharSectionOptionIndex const& index = GetCharSectionOptionIndex();
    auto itr = index.compositeSkins.find(CustomizationContextKey(context));
    return itr == index.compositeSkins.end() ? nullptr : &itr->second;
}

std::vector<uint32> CollectSkinTones(AppearanceContext const& context)
{
    if (auto const* options = GetCompositeSkinOptions(context))
        return options->skinTones;

    return CollectCharSectionValues(
        context, 0, 0, -1, false,
        CHAR_SECTION_SOURCE_CHARACTER_CREATION);
}

std::vector<uint32> CollectEyeColors(AppearanceContext const& context)
{
    if (auto const* options = GetCompositeSkinOptions(context))
        return options->eyeColors;

    return {};
}

uint32 ProjectSkinTone(AppearanceContext const& context, uint32 color)
{
    if (auto const* options = GetCompositeSkinOptions(context))
    {
        auto itr = options->skinToneByColor.find(color);
        if (itr != options->skinToneByColor.end())
            return itr->second;
    }
    return color;
}

uint32 ProjectEyeColor(AppearanceContext const& context, uint32 color)
{
    if (auto const* options = GetCompositeSkinOptions(context))
    {
        auto itr = options->eyeColorByColor.find(color);
        if (itr != options->eyeColorByColor.end())
            return itr->second;
    }
    return 0;
}

bool ResolveSkinToneSelection(
    AppearanceContext const& context, uint32 currentColor,
    uint32 requestedSkinTone, uint8& selectedColor)
{
    if (requestedSkinTone > std::numeric_limits<uint8>::max())
        return false;
    auto const* options = GetCompositeSkinOptions(context);
    if (!options)
    {
        if (!HasCharSection(
                context, 0, 0, requestedSkinTone,
                CHAR_SECTION_SOURCE_CHARACTER_CREATION))
        {
            return false;
        }
        selectedColor = static_cast<uint8>(requestedSkinTone);
        return true;
    }

    auto eyeItr = options->eyeColorByColor.find(currentColor);
    if (eyeItr == options->eyeColorByColor.end())
        return false;

    auto colorItr = options->colorBySkinToneAndEye.find(
        requestedSkinTone | ((options->legacyVoidFemale && requestedSkinTone == 100 ? 0 : eyeItr->second) << 8));
    if (colorItr == options->colorBySkinToneAndEye.end())
        return false;

    selectedColor = static_cast<uint8>(colorItr->second);
    return true;
}

bool ResolveEyeColorSelection(
    AppearanceContext const& context, uint32 currentColor,
    uint32 requestedEyeColor, uint8& selectedColor)
{
    if (requestedEyeColor > std::numeric_limits<uint8>::max())
        return false;
    auto const* options = GetCompositeSkinOptions(context);
    if (!options)
        return false;

    auto skinItr = options->skinToneByColor.find(currentColor);
    if (skinItr == options->skinToneByColor.end())
        return false;

    auto colorItr = options->colorBySkinToneAndEye.find(
        skinItr->second | (requestedEyeColor << 8));
    if (colorItr == options->colorBySkinToneAndEye.end())
        return false;

    selectedColor = static_cast<uint8>(colorItr->second);
    return true;
}

std::vector<uint32> CollectCharSectionValues(
    AppearanceContext const& context, uint32 baseSection, int32 matchVariation,
    int32 matchColor, bool collectVariation, uint32 allowedSourceFlags)
{
    CharSectionOptionIndex const& index = GetCharSectionOptionIndex();
    uint64 contextKey = CustomizationContextKey(context);
    auto copyValues = [](auto const& optionsByKey, uint64 key)
    {
        auto itr = optionsByKey.find(key);
        return itr == optionsByKey.end() ? std::vector<uint32>{} : itr->second;
    };

    if (baseSection == 0 && matchVariation == 0 && matchColor < 0
        && !collectVariation
        && allowedSourceFlags == CHAR_SECTION_SOURCE_CHARACTER_CREATION)
    {
        return copyValues(index.skins, contextKey);
    }
    if (baseSection == 1 && matchVariation < 0 && matchColor >= 0
        && collectVariation
        && allowedSourceFlags == CHAR_SECTION_SOURCE_CHARACTER_CREATION)
    {
        return copyValues(
            index.facesBySkin,
            CustomizationOptionKey(contextKey, static_cast<uint32>(matchColor)));
    }
    if (baseSection == 3 && matchVariation >= 0 && matchColor < 0
        && !collectVariation && allowedSourceFlags == CHAR_SECTION_SOURCE_PLAYER)
    {
        return copyValues(
            index.hairColorsByStyle,
            CustomizationOptionKey(contextKey, static_cast<uint32>(matchVariation)));
    }

    std::vector<uint32> values;
    for (CharSectionsEntry const* section : sCharSectionsStore)
    {
        if (!IsSelectableCharSection(context, section, allowedSourceFlags)
            || section->BaseSection != baseSection
            || (matchVariation >= 0 && section->VariationIndex != static_cast<uint32>(matchVariation))
            || (matchColor >= 0 && section->ColorIndex != static_cast<uint32>(matchColor)))
        {
            continue;
        }

        uint32 value = collectVariation ? section->VariationIndex : section->ColorIndex;
        if (value <= std::numeric_limits<uint8>::max())
            values.push_back(value);
    }
    SortUnique(values);
    return values;
}

bool HasHairStyle(AppearanceContext const& context, uint32 variation)
{
    // The merged character DBCs carry later-expansion options that do not
    // exist in WotLK's BarberShopStyle table. The model geoset and matching
    // CharSections texture are the authoritative pair for live customization.
    return HasHairGeoset(context, variation)
        && !CollectCharSectionValues(
            context, 3, static_cast<int32>(variation), -1, false,
            CHAR_SECTION_SOURCE_PLAYER).empty();
}

std::vector<uint32> CollectHairStyles(AppearanceContext const& context)
{
    std::vector<uint32> values;
    for (CharHairGeosetsEntry const* hair : sCharHairGeosetsStore)
    {
        if (hair->Race == context.race && hair->Gender == context.gender
            && hair->Variation <= std::numeric_limits<uint8>::max())
        {
            values.push_back(hair->Variation);
        }
    }

    values.erase(
        std::remove_if(values.begin(), values.end(),
            [&context](uint32 variation)
            {
                return !HasHairStyle(context, variation);
            }),
        values.end());
    SortUnique(values);
    return values;
}

bool HasFacialStyle(AppearanceContext const& context, uint32 variation)
{
    return HasFacialStyleGeoset(context, variation);
}

std::vector<uint32> CollectFacialStyles(AppearanceContext const& context)
{
    std::vector<uint32> values;
    for (CharacterFacialHairStylesEntry const* facial : sCharacterFacialHairStylesStore)
    {
        if (facial->Race == context.race && facial->Gender == context.gender
            && facial->Variation <= std::numeric_limits<uint8>::max())
        {
            values.push_back(facial->Variation);
        }
    }

    values.erase(
        std::remove_if(values.begin(), values.end(),
            [&context](uint32 variation)
            {
                return !HasFacialStyleGeoset(context, variation);
            }),
        values.end());
    SortUnique(values);
    return values;
}

bool SelectAppearanceValue(std::vector<uint32> const& values, uint8 preferred, uint8& selected)
{
    if (values.empty())
        return false;

    auto itr = std::find(values.begin(), values.end(), preferred);
    selected = static_cast<uint8>(itr != values.end() ? *itr : values.front());
    return true;
}

bool ResolveAppearance(
    AppearanceContext const& context, AppearanceState const& preferred,
    AppearanceState& resolved)
{
    std::vector<uint32> skins = CollectCharSectionValues(
        context, 0, 0, -1, false, CHAR_SECTION_SOURCE_CHARACTER_CREATION);
    if (skins.empty())
        return false;

    auto selectSkinAndFace = [&](uint32 skin)
    {
        std::vector<uint32> faces = CollectCharSectionValues(
            context, 1, -1, static_cast<int32>(skin), true,
            CHAR_SECTION_SOURCE_CHARACTER_CREATION);
        if (faces.empty())
            return false;

        resolved.skin = static_cast<uint8>(skin);
        return SelectAppearanceValue(faces, preferred.face, resolved.face);
    };

    auto preferredSkin = std::find(skins.begin(), skins.end(), preferred.skin);
    bool foundSkinAndFace = preferredSkin != skins.end() && selectSkinAndFace(*preferredSkin);
    if (!foundSkinAndFace)
    {
        for (uint32 skin : skins)
        {
            if (skin != preferred.skin && selectSkinAndFace(skin))
            {
                foundSkinAndFace = true;
                break;
            }
        }
    }
    if (!foundSkinAndFace)
        return false;

    std::vector<uint32> hairStyles = CollectHairStyles(context);
    if (!SelectAppearanceValue(hairStyles, preferred.hairStyle, resolved.hairStyle))
        return false;

    std::vector<uint32> hairColors = CollectCharSectionValues(
        context, 3, resolved.hairStyle, -1, false, CHAR_SECTION_SOURCE_PLAYER);
    if (!SelectAppearanceValue(hairColors, preferred.hairColor, resolved.hairColor))
        return false;

    std::vector<uint32> facialStyles = CollectFacialStyles(context);
    return SelectAppearanceValue(facialStyles, preferred.facialStyle, resolved.facialStyle);
}

bool IsPlayableRace(uint32 race)
{
    switch (race)
    {
        case RACE_HUMAN:
        case RACE_ORC:
        case RACE_DWARF:
        case RACE_NIGHTELF:
        case RACE_UNDEAD_PLAYER:
        case RACE_TAUREN:
        case RACE_GNOME:
        case RACE_TROLL:
        case GOBLIN_RACE_ID:
        case RACE_BLOODELF:
        case RACE_DRAENEI:
        case BROKEN_RACE_ID:
        case TUSKARR_RACE_ID:
        case WORGEN_RACE_ID:
        case RACE_VOID_ELF:
        case RACE_DARK_IRON_DWARF:
        case RACE_HIGH_ELF:
        case RACE_EREDAR:
            return true;
        default:
            return false;
    }
}

bool IsSupportedRaceIllusion(uint32 race)
{
    return IsPlayableRace(race) || IsPresentationRace(race);
}

struct RaceIllusionState
{
    uint8 race = 0;
    uint8 sourceGender = GENDER_NONE;
    uint8 visualGender = GENDER_NONE;
    uint32 displayId = 0;
    AppearanceState sourceAppearance;
    AppearanceState appearance;
};

int32 GetBaseReputationForRace(
    FactionEntry const* factionEntry, uint8 race, uint32 classMask)
{
    if (!factionEntry || !race || race > 32)
        return 0;

    uint32 raceMask = 1u << (race - 1);
    for (uint8 i = 0; i < 4; ++i)
    {
        if ((factionEntry->BaseRepRaceMask[i] & raceMask
                || (!factionEntry->BaseRepRaceMask[i]
                    && factionEntry->BaseRepClassMask[i]))
            && (factionEntry->BaseRepClassMask[i] & classMask
                || !factionEntry->BaseRepClassMask[i]))
        {
            return factionEntry->BaseRepValue[i];
        }
    }

    return 0;
}

std::mutex g_raceIllusionMutex;
std::unordered_map<uint32, RaceIllusionState> g_raceIllusions;
std::unordered_map<uint32, RaceIllusionState> g_twoFormsPresentations;
std::unordered_set<uint32> g_ownerRaceClientRefreshes;
std::unordered_set<uint32> g_nativeTransportPresentationOwners;

bool BuildRaceIllusionState(
    Player const* player, uint8 race, RaceIllusionState& state,
    AppearanceState const* preferredAppearance = nullptr)
{
    if (!player || !IsSupportedRaceIllusion(race) || race == player->getRace(true))
        return false;

    uint8 sourceGender = player->GetByteValue(PLAYER_BYTES_3, PLAYER_BYTES_3_OFFSET_GENDER);
    ChrRacesEntry const* raceEntry = sChrRacesStore.LookupEntry(race);
    if (!raceEntry || (sourceGender != GENDER_MALE && sourceGender != GENDER_FEMALE))
        return false;

    // The 3.3.5 Tuskarr female display points at the male model, but its female
    // CharSections rows reference textures that are absent from the core client.
    // Keep the saved gender untouched and use the complete male presentation.
    uint8 visualGender = race == TUSKARR_RACE_ID ? GENDER_MALE : sourceGender;
    AppearanceContext context = {
        race,
        visualGender
    };
    AppearanceState sourceAppearance = GetAppearanceState(player);
    AppearanceState appearance;
    AppearanceState const& preferred = preferredAppearance
        ? *preferredAppearance
        : sourceAppearance;
    if (!ResolveAppearance(context, preferred, appearance))
        return false;

    uint32 displayId = visualGender == GENDER_FEMALE ? raceEntry->model_f : raceEntry->model_m;
    if (!displayId)
        return false;

    state = { race, sourceGender, visualGender, displayId, sourceAppearance, appearance };
    return true;
}

void CacheRaceIllusion(uint32 ownerId, RaceIllusionState const* state)
{
    std::lock_guard<std::mutex> lock(g_raceIllusionMutex);
    if (ownerId && state)
    {
        g_raceIllusions[ownerId] = *state;
        if (!RequiresNativeTransportPresentation(state->race))
            g_nativeTransportPresentationOwners.erase(ownerId);
    }
    else
    {
        g_raceIllusions.erase(ownerId);
        g_twoFormsPresentations.erase(ownerId);
        g_ownerRaceClientRefreshes.erase(ownerId);
        g_nativeTransportPresentationOwners.erase(ownerId);
    }
}

bool GetRaceIllusion(
    uint32 ownerId, RaceIllusionState& state,
    bool* nativeTransportPresentation = nullptr)
{
    std::lock_guard<std::mutex> lock(g_raceIllusionMutex);
    auto itr = g_raceIllusions.find(ownerId);
    if (itr == g_raceIllusions.end())
    {
        if (nativeTransportPresentation)
            *nativeTransportPresentation = false;
        return false;
    }

    state = itr->second;
    if (nativeTransportPresentation)
    {
        *nativeTransportPresentation =
            g_nativeTransportPresentationOwners.contains(ownerId);
    }
    return true;
}

bool IsTwoFormsPresentation(Player const* player)
{
    if (!player || player->getRace(true) != WORGEN_RACE_ID
        || player->getTransForm() != SPELL_TWO_FORMS_HUMAN_FORM
        || !player->HasAura(SPELL_TWO_FORMS_HUMAN_FORM)
        || player->HasAuraType(SPELL_AURA_CLONE_CASTER))
    {
        return false;
    }

    ChrRacesEntry const* human = sChrRacesStore.LookupEntry(RACE_HUMAN);
    uint8 gender = player->GetByteValue(PLAYER_BYTES_3, PLAYER_BYTES_3_OFFSET_GENDER);
    return human && (gender == GENDER_MALE || gender == GENDER_FEMALE)
        && player->GetDisplayId() == (gender == GENDER_FEMALE ? human->model_f : human->model_m);
}

bool GetVisualRacePresentation(
    Player const* player, RaceIllusionState& state,
    bool* nativeTransportPresentation = nullptr)
{
    if (!player)
        return false;

    uint32 ownerId = player->GetGUID().GetCounter();
    if (!IsTwoFormsPresentation(player))
        return GetRaceIllusion(ownerId, state, nativeTransportPresentation);

    // Two Forms is temporary. Keep its resolved Human appearance out of the
    // saved illusion preference and never write Human bytes to the character.
    if (nativeTransportPresentation)
        *nativeTransportPresentation = false;

    AppearanceState sourceAppearance = GetAppearanceState(player);
    uint8 sourceGender = player->GetByteValue(PLAYER_BYTES_3, PLAYER_BYTES_3_OFFSET_GENDER);
    {
        std::lock_guard<std::mutex> lock(g_raceIllusionMutex);
        auto itr = g_twoFormsPresentations.find(ownerId);
        if (itr != g_twoFormsPresentations.end()
            && itr->second.sourceGender == sourceGender
            && IsSameAppearance(itr->second.sourceAppearance, sourceAppearance))
        {
            state = itr->second;
            return true;
        }
    }

    if (!BuildRaceIllusionState(player, RACE_HUMAN, state))
        return false;

    std::lock_guard<std::mutex> lock(g_raceIllusionMutex);
    g_twoFormsPresentations[ownerId] = state;
    return true;
}

bool HasNonPlayableRaceIllusion(Player const* player)
{
    if (!player)
        return false;

    RaceIllusionState state;
    if (!GetRaceIllusion(player->GetGUID().GetCounter(), state))
        return false;

    ChrRacesEntry const* raceEntry = sChrRacesStore.LookupEntry(state.race);
    return !raceEntry || raceEntry->HasFlag(CHRRACES_FLAGS_NOT_PLAYABLE);
}

uint8 GetRaceIllusionRace(uint32 ownerId)
{
    RaceIllusionState state;
    return GetRaceIllusion(ownerId, state) ? state.race : 0;
}

void QueueOwnerRaceClientRefresh(uint32 ownerId)
{
    if (!ownerId)
        return;

    std::lock_guard<std::mutex> lock(g_raceIllusionMutex);
    g_ownerRaceClientRefreshes.insert(ownerId);
}

bool SetNativeTransportPresentationLocked(uint32 ownerId, bool useNative)
{
    if (useNative)
        return g_nativeTransportPresentationOwners.insert(ownerId).second;

    return g_nativeTransportPresentationOwners.erase(ownerId) != 0;
}

bool BeginNativeTransportPresentation(uint32 ownerId)
{
    if (!ownerId)
        return false;

    std::lock_guard<std::mutex> lock(g_raceIllusionMutex);
    auto itr = g_raceIllusions.find(ownerId);
    if (itr == g_raceIllusions.end()
        || !RequiresNativeTransportPresentation(itr->second.race))
    {
        return false;
    }

    return SetNativeTransportPresentationLocked(ownerId, true);
}

bool ConsumeRaceIllusionClientRefresh(Player const* player, bool& useNative)
{
    useNative = false;
    if (!player)
        return false;

    uint32 ownerId = player->GetGUID().GetCounter();
    bool isRiding = player->IsMounted() || player->GetVehicle();
    bool twoForms = IsTwoFormsPresentation(player);

    std::lock_guard<std::mutex> lock(g_raceIllusionMutex);
    bool refresh = g_ownerRaceClientRefreshes.erase(ownerId) != 0;
    auto itr = g_raceIllusions.find(ownerId);
    useNative = !twoForms && itr != g_raceIllusions.end()
        && RequiresNativeTransportPresentation(itr->second.race)
        && isRiding;
    return SetNativeTransportPresentationLocked(ownerId, useNative) || refresh;
}

bool MustUseNativeTransportPresentation(
    Player const* player, RaceIllusionState const& state,
    bool nativeTransportPresentation)
{
    return player && RequiresNativeTransportPresentation(state.race)
        && (nativeTransportPresentation || player->IsMounted() || player->GetVehicle());
}

void DeletePersistedRaceIllusion(uint32 ownerId)
{
    CharacterDatabase.DirectExecute(
        "DELETE FROM `custom_transmogrification_race_illusion` WHERE `Owner` = {}",
        ownerId);
}

void PersistRaceIllusion(Player* player, RaceIllusionState const* state);

void LoadRaceIllusion(Player* player)
{
    if (!player)
        return;

    uint32 ownerId = player->GetGUID().GetCounter();
    // Keep the optional module table out of the core connection's unconditional
    // prepared-statement set; otherwise disabling the module would still make
    // this schema a worldserver startup requirement.
    QueryResult result = CharacterDatabase.Query(
        "SELECT `Race`, `Skin`, `Face`, `HairStyle`, `HairColor`, `FacialStyle` "
        "FROM `custom_transmogrification_race_illusion` "
        "WHERE `Owner` = {} LIMIT 1",
        ownerId);

    if (!result)
    {
        CacheRaceIllusion(ownerId, nullptr);
        return;
    }

    Field* fields = result->Fetch();
    AppearanceState preferred;
    bool hasSavedAppearance = !fields[1].IsNull() && !fields[2].IsNull()
        && !fields[3].IsNull() && !fields[4].IsNull() && !fields[5].IsNull();
    if (hasSavedAppearance)
    {
        preferred.skin = fields[1].Get<uint8>();
        preferred.face = fields[2].Get<uint8>();
        preferred.hairStyle = fields[3].Get<uint8>();
        preferred.hairColor = fields[4].Get<uint8>();
        preferred.facialStyle = fields[5].Get<uint8>();
    }

    RaceIllusionState state;
    if (BuildRaceIllusionState(
            player, fields[0].Get<uint8>(), state,
            hasSavedAppearance ? &preferred : nullptr))
    {
        CacheRaceIllusion(ownerId, &state);
        if (!hasSavedAppearance || !IsSameAppearance(preferred, state.appearance))
            PersistRaceIllusion(player, &state);
    }
    else
    {
        CacheRaceIllusion(ownerId, nullptr);
        DeletePersistedRaceIllusion(ownerId);
    }
}

bool CanRenderRaceIllusion(Player const* player)
{
    return IsTwoFormsPresentation(player)
        || (player && player->GetDisplayId() == player->GetNativeDisplayId()
        && !player->HasAuraType(SPELL_AURA_TRANSFORM)
        && !player->HasAuraType(SPELL_AURA_CLONE_CASTER));
}

void ForceRaceIllusionUpdate(Player* player)
{
    if (!player || !player->IsInWorld())
        return;

    player->ForceValuesUpdateAtIndex(UNIT_FIELD_DISPLAYID);
    player->ForceValuesUpdateAtIndex(UNIT_FIELD_NATIVEDISPLAYID);
    // Keep the target race beside every model rebuild so the owner's and observers'
    // skin compositors retain the illusion race.
    player->ForceValuesUpdateAtIndex(UNIT_FIELD_BYTES_0);
    player->ForceValuesUpdateAtIndex(PLAYER_BYTES);
    player->ForceValuesUpdateAtIndex(PLAYER_BYTES_2);
    player->ForceValuesUpdateAtIndex(PLAYER_BYTES_3);
    player->ForceValuesUpdateAtIndex(PLAYER_FLAGS);
    player->ForceValuesUpdateAtIndex(PLAYER_VISIBLE_ITEM_8_ENTRYID);
}

void PersistRaceIllusion(Player* player, RaceIllusionState const* state)
{
    if (!player)
        return;

    // This preference has no Player::SaveToDB fallback. Match the module's
    // other live placement settings and commit before acknowledging the UI,
    // so an immediate reconnect cannot overtake an asynchronous write.
    uint32 ownerId = player->GetGUID().GetCounter();
    if (!state)
    {
        DeletePersistedRaceIllusion(ownerId);
        return;
    }

    CharacterDatabase.DirectExecute(
        "INSERT INTO `custom_transmogrification_race_illusion` "
        "(`Owner`, `Race`, `Skin`, `Face`, `HairStyle`, `HairColor`, `FacialStyle`) "
        "VALUES ({}, {}, {}, {}, {}, {}, {}) ON DUPLICATE KEY UPDATE "
        "`Race` = VALUES(`Race`), `Skin` = VALUES(`Skin`), "
        "`Face` = VALUES(`Face`), `HairStyle` = VALUES(`HairStyle`), "
        "`HairColor` = VALUES(`HairColor`), `FacialStyle` = VALUES(`FacialStyle`)",
        ownerId,
        static_cast<uint32>(state->race),
        static_cast<uint32>(state->appearance.skin),
        static_cast<uint32>(state->appearance.face),
        static_cast<uint32>(state->appearance.hairStyle),
        static_cast<uint32>(state->appearance.hairColor),
        static_cast<uint32>(state->appearance.facialStyle));
}

AppearanceContext GetEyeHaloContext(Player* player)
{
    AppearanceContext context = GetAppearanceContext(player);
    RaceIllusionState illusion;
    if (player && GetRaceIllusion(player->GetGUID().GetCounter(), illusion))
        context = { illusion.race, illusion.visualGender };
    return context;
}

void SyncEyeHalo(Player* player, uint32 diff = 0)
{
    if (!player)
        return;

    AppearanceContext context = GetAppearanceContext(player);
    bool const humanoid = CanRenderRaceIllusion(player);
    RaceIllusionState presentation;
    bool nativeTransportPresentation = false;
    // Follow the same outgoing model presentation as the race illusion, including
    // Two Forms and native transport fallbacks. Stored server display IDs stay native.
    if (humanoid && GetVisualRacePresentation(player, presentation, &nativeTransportPresentation)
        && !MustUseNativeTransportPresentation(player, presentation, nativeTransportPresentation))
    {
        context = { presentation.race, presentation.visualGender };
    }
    TransmogEyeHalo::Sync(player, context.race, context.gender, humanoid, diff);
}

void SendEyeHaloSnapshot(Player* player)
{
    if (!player)
        return;

    AppearanceContext const context = GetEyeHaloContext(player);
    SendAddonMessage(player, Acore::StringFormat(
        "CUSTOM_EYE_HALO|1|{}|{}|{}|{}",
        TransmogEyeHalo::GetTheme(player->GetGUID().GetCounter()),
        TransmogEyeHalo::Supports(context.race, context.gender) ? 1 : 0,
        static_cast<uint32>(player->getRace(true)),
        static_cast<uint32>(player->GetByteValue(PLAYER_BYTES_3, PLAYER_BYTES_3_OFFSET_GENDER))));
}

void HandleSetEyeHalo(Player* player, std::vector<std::string_view> const& fields)
{
    uint32 theme = 0;
    if (!player || fields.size() != 2 || !ParseUInt(fields[1], theme))
        return;

    AppearanceContext const context = GetEyeHaloContext(player);
    if ((!theme || TransmogEyeHalo::Supports(context.race, context.gender))
        && TransmogEyeHalo::SetTheme(player, theme))
    {
        SyncEyeHalo(player);
    }
    SendEyeHaloSnapshot(player);
}

void SendLoginCustomizeState(Player* player)
{
    if (!player)
        return;

    SendAddonMessage(player, Acore::StringFormat(
        "CUSTOM_LOGIN_STATE|{}",
        player->HasAtLoginFlag(AT_LOGIN_CUSTOMIZE) ? 1 : 0));
}

void SendCustomizerSnapshot(Player* player)
{
    if (!player)
        return;

    SyncEyeHalo(player);
    SendEyeHaloSnapshot(player);

    AppearanceState state = GetAppearanceState(player);
    AppearanceContext context = GetAppearanceContext(player);
    RaceIllusionState illusion;
    bool hasIllusion = GetRaceIllusion(player->GetGUID().GetCounter(), illusion);
    if (hasIllusion)
    {
        state = illusion.appearance;
        context.race = illusion.race;
        context.gender = illusion.visualGender;
    }

    uint32 const skinTone = ProjectSkinTone(context, state.skin);
    uint32 const eyeColor = ProjectEyeColor(context, state.skin);
    SendAddonMessage(player, Acore::StringFormat(
        "CUSTOM_BEGIN|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}",
        CUSTOMIZER_FORMAT_VERSION,
        static_cast<uint32>(player->getRace(true)),
        static_cast<uint32>(player->GetByteValue(
            PLAYER_BYTES_3, PLAYER_BYTES_3_OFFSET_GENDER)),
        static_cast<uint32>(context.race),
        static_cast<uint32>(context.gender),
        skinTone,
        static_cast<uint32>(state.face),
        static_cast<uint32>(state.hairStyle),
        static_cast<uint32>(state.hairColor),
        static_cast<uint32>(state.facialStyle),
        eyeColor,
        static_cast<uint32>(hasIllusion ? illusion.race : 0)));

    std::vector<uint32> skins = CollectSkinTones(context);
    std::vector<uint32> faces =
        CollectCharSectionValues(
            context, 1, -1, state.skin, true,
            CHAR_SECTION_SOURCE_CHARACTER_CREATION);
    std::vector<uint32> hairStyles = CollectHairStyles(context);
    std::vector<uint32> hairColors =
        CollectCharSectionValues(
            context, 3, state.hairStyle, -1, false,
            CHAR_SECTION_SOURCE_PLAYER);
    std::vector<uint32> facialStyles = CollectFacialStyles(context);
    std::vector<uint32> eyeColors = CollectEyeColors(context);
    if (auto const* composite = GetCompositeSkinOptions(context))
        if (composite->legacyVoidFemale && state.skin == 100)
            eyeColors = { 0 };

    SendIdChunks(player, "CUSTOM_OPTIONS|0|", skins);
    SendIdChunks(player, "CUSTOM_OPTIONS|1|", faces);
    SendIdChunks(player, "CUSTOM_OPTIONS|2|", hairStyles);
    SendIdChunks(player, "CUSTOM_OPTIONS|3|", hairColors);
    SendIdChunks(player, "CUSTOM_OPTIONS|4|", facialStyles);
    SendIdChunks(player, "CUSTOM_OPTIONS|5|", eyeColors);
    SendAddonMessage(player, Acore::StringFormat(
        "CUSTOM_END|{}", CUSTOMIZER_FORMAT_VERSION));
    SendLoginCustomizeState(player);
}

void PersistAppearance(Player* player)
{
    if (!player)
        return;

    CharacterDatabasePreparedStatement* stmt =
        CharacterDatabase.GetPreparedStatement(CHAR_UPD_GENDER_AND_APPEARANCE);
    stmt->SetData(0, player->GetByteValue(PLAYER_BYTES_3, PLAYER_BYTES_3_OFFSET_GENDER));
    stmt->SetData(1, player->GetByteValue(PLAYER_BYTES, PLAYER_BYTES_OFFSET_SKIN_ID));
    stmt->SetData(2, player->GetByteValue(PLAYER_BYTES, PLAYER_BYTES_OFFSET_FACE_ID));
    stmt->SetData(3, player->GetByteValue(PLAYER_BYTES, PLAYER_BYTES_OFFSET_HAIR_STYLE_ID));
    stmt->SetData(4, player->GetByteValue(PLAYER_BYTES, PLAYER_BYTES_OFFSET_HAIR_COLOR_ID));
    stmt->SetData(5, player->GetByteValue(PLAYER_BYTES_2, PLAYER_BYTES_2_OFFSET_FACIAL_STYLE));
    stmt->SetData(6, player->GetGUID().GetCounter());
    CharacterDatabase.Execute(stmt);
}

void SendChangedValues(Player* player)
{
    UpdateData updates;
    player->BuildValuesUpdateBlockForPlayer(&updates, player);
    if (updates.HasData())
    {
        WorldPacket values;
        updates.BuildPacket(values);
        player->SendDirectMessage(&values);
    }
}

struct CharacterCompositePresentation
{
    uint32 displayId = 0;
    uint32 alternateDisplayId = 0;
    uint32 unitBytes = 0;
    uint32 playerBytes = 0;
    uint32 playerBytes2 = 0;
    uint32 playerBytes3 = 0;
};

bool BuildCharacterCompositePresentation(
    Player* player, CharacterCompositePresentation& presentation)
{
    if (!player || !player->GetSession()
        || player->GetSession()->PlayerLoading()
        || player->IsMounted() || player->GetVehicle() || player->IsInFlight()
        || player->HasAuraType(SPELL_AURA_MOD_SHAPESHIFT)
        || !CanRenderRaceIllusion(player))
    {
        return false;
    }

    uint8 race = static_cast<uint8>(player->getRace(true));
    uint8 gender = player->GetByteValue(
        PLAYER_BYTES_3, PLAYER_BYTES_3_OFFSET_GENDER);
    AppearanceState appearance = GetAppearanceState(player);
    presentation.displayId = player->GetDisplayId();
    presentation.unitBytes = player->GetUInt32Value(UNIT_FIELD_BYTES_0);
    presentation.playerBytes = player->GetUInt32Value(PLAYER_BYTES);
    presentation.playerBytes2 = player->GetUInt32Value(PLAYER_BYTES_2);
    presentation.playerBytes3 = player->GetUInt32Value(PLAYER_BYTES_3);

    RaceIllusionState illusion;
    bool nativeTransportPresentation = false;
    if (GetVisualRacePresentation(
            player, illusion,
            &nativeTransportPresentation))
    {
        if (MustUseNativeTransportPresentation(
                player, illusion, nativeTransportPresentation))
        {
            return false;
        }

        race = illusion.race;
        gender = illusion.visualGender;
        appearance = illusion.appearance;
        presentation.displayId = illusion.displayId;
        presentation.unitBytes = (presentation.unitBytes & 0xFF00FF00u)
            | static_cast<uint32>(race)
            | (static_cast<uint32>(gender) << 16);
        presentation.playerBytes = static_cast<uint32>(appearance.skin)
            | (static_cast<uint32>(appearance.face) << 8)
            | (static_cast<uint32>(appearance.hairStyle) << 16)
            | (static_cast<uint32>(appearance.hairColor) << 24);
        presentation.playerBytes2 = (presentation.playerBytes2 & 0xFFFFFF00u)
            | static_cast<uint32>(appearance.facialStyle);
        presentation.playerBytes3 = (presentation.playerBytes3 & 0xFFFFFF00u)
            | static_cast<uint32>(gender);
    }

    ChrRacesEntry const* raceEntry = sChrRacesStore.LookupEntry(race);
    if (!raceEntry || !presentation.displayId)
        return false;

    presentation.alternateDisplayId = gender == GENDER_FEMALE
        ? raceEntry->model_m
        : raceEntry->model_f;
    return presentation.alternateDisplayId
        && presentation.alternateDisplayId != presentation.displayId;
}

void SendCharacterCompositeValues(
    Player* owner, Player* viewer,
    CharacterCompositePresentation const& presentation, bool alternate)
{
    if (!owner || !viewer)
        return;

    UpdateMask updateMask;
    updateMask.SetCount(owner->GetValuesCount());
    updateMask.SetBit(UNIT_FIELD_DISPLAYID);
    if (!alternate)
    {
        updateMask.SetBit(UNIT_FIELD_BYTES_0);
        updateMask.SetBit(PLAYER_BYTES);
        updateMask.SetBit(PLAYER_BYTES_2);
        updateMask.SetBit(PLAYER_BYTES_3);
    }

    ByteBuffer block(64);
    block << uint8(UPDATETYPE_VALUES);
    block << owner->GetPackGUID();
    block << uint8(updateMask.GetBlockCount());
    updateMask.AppendToPacket(&block);
    if (!alternate)
        block << presentation.unitBytes;
    block << (alternate ? presentation.alternateDisplayId : presentation.displayId);
    if (!alternate)
    {
        block << presentation.playerBytes;
        block << presentation.playerBytes2;
        block << presentation.playerBytes3;
    }

    UpdateData updates;
    updates.AddUpdateBlock(block);
    WorldPacket packet;
    updates.BuildPacket(packet);
    viewer->SendDirectMessage(&packet);
}

void SendCharacterCompositeRebuild(Player* owner, Player* viewer)
{
    CharacterCompositePresentation presentation;
    if (!BuildCharacterCompositePresentation(owner, presentation))
        return;

    // These are direct wire values only. Toggling to another valid display and
    // immediately restoring the authoritative presentation invalidates the
    // 3.3.5 world compositor without changing server-side display state.
    SendCharacterCompositeValues(owner, viewer, presentation, true);
    SendCharacterCompositeValues(owner, viewer, presentation, false);
}

void SendCharacterCompositeRebuild(Player* player)
{
    if (!player || !player->IsInWorld())
        return;

    SendCharacterCompositeRebuild(player, player);
    player->DoForAllVisiblePlayers([player](Player* viewer)
    {
        if (!viewer || viewer == player || !viewer->IsInWorld()
            || !viewer->HaveAtClient(player))
        {
            return;
        }

        SendCharacterCompositeRebuild(player, viewer);
    });
}

uint32 GetVisibleItemEntryForViewer(Player* owner, Player* viewer, uint8 slot)
{
    uint32 entry = owner->GetUInt32Value(VisibleFieldFromEquipmentSlot(slot));
    Item* item = owner->GetItemByPos(INVENTORY_SLOT_BAG_0, slot);
    if (!item)
        return entry;

    bool const hideTransmog =
        !sTransmogrification->IsEnabled()
        || viewer->GetPlayerSetting("mod-transmog", SETTING_HIDE_TRANSMOG).value;
    return hideTransmog ? item->GetEntry() : entry;
}

void SendNativeTransportPresentationValues(Player* owner, Player* viewer)
{
    if (!owner || !viewer)
        return;

    UpdateMask updateMask;
    updateMask.SetCount(owner->GetValuesCount());
    updateMask.SetBit(UNIT_FIELD_BYTES_0);
    updateMask.SetBit(UNIT_FIELD_DISPLAYID);
    updateMask.SetBit(UNIT_FIELD_NATIVEDISPLAYID);
    updateMask.SetBit(PLAYER_FLAGS);
    updateMask.SetBit(PLAYER_BYTES);
    updateMask.SetBit(PLAYER_BYTES_2);
    updateMask.SetBit(PLAYER_BYTES_3);
    updateMask.SetBit(PLAYER_VISIBLE_ITEM_8_ENTRYID);

    ByteBuffer block(96);
    block << uint8(UPDATETYPE_VALUES);
    block << owner->GetPackGUID();
    block << uint8(updateMask.GetBlockCount());
    updateMask.AppendToPacket(&block);
    // Update values must follow their strictly ascending field indexes.
    block << owner->GetUInt32Value(UNIT_FIELD_BYTES_0);
    block << owner->GetUInt32Value(UNIT_FIELD_DISPLAYID);
    block << owner->GetUInt32Value(UNIT_FIELD_NATIVEDISPLAYID);
    block << owner->GetUInt32Value(PLAYER_FLAGS);
    block << owner->GetUInt32Value(PLAYER_BYTES);
    block << owner->GetUInt32Value(PLAYER_BYTES_2);
    block << owner->GetUInt32Value(PLAYER_BYTES_3);
    block << GetVisibleItemEntryForViewer(owner, viewer, EQUIPMENT_SLOT_FEET);

    UpdateData updates;
    updates.AddUpdateBlock(block);
    WorldPacket packet;
    updates.BuildPacket(packet);
    viewer->SendDirectMessage(&packet);
}

void SendNativeTransportPresentationValues(Player* player)
{
    if (!player || !player->IsInWorld())
        return;

    SendNativeTransportPresentationValues(player, player);
    player->DoForAllVisiblePlayers([player](Player* viewer)
    {
        if (!viewer || viewer == player || !viewer->IsInWorld() || !viewer->HaveAtClient(player))
            return;

        SendNativeTransportPresentationValues(player, viewer);
    });
}

void SendForceDisplayUpdate(Player* player)
{
    WorldPacket refresh(SMSG_FORCE_DISPLAY_UPDATE, 0);
    player->SendDirectMessage(&refresh);
}

void ForceAppearanceRebuild(Player* player)
{
    if (!player || !player->IsInWorld())
        return;

    SendChangedValues(player);

    SendCharacterCompositeRebuild(player);

    // Keep the stock local invalidation after the explicit wire-only display
    // toggle; some client paths rebuild attachments from this opcode as well.
    SendForceDisplayUpdate(player);
}

void RefreshNativeTransportPresentation(Player* player, bool useNative)
{
    if (!player || !player->IsInWorld())
        return;

    ForceRaceIllusionUpdate(player);
    if (useNative)
    {
        // Mount and vehicle movement can precede the map's normal object-update
        // pass. Send the real player fields from the pre-transition hook so the
        // client never tries to attach a Tuskarr presentation.
        SendNativeTransportPresentationValues(player);
        SendForceDisplayUpdate(player);
    }
    else
        ForceAppearanceRebuild(player);

    player->GetReputationMgr().SendInitialReputations();
}

void PrepareNativeTransportPresentation(Unit* unit)
{
    if (!unit || !unit->IsPlayer())
        return;

    Player* player = unit->ToPlayer();
    if (IsTwoFormsPresentation(player))
        return;

    if (BeginNativeTransportPresentation(player->GetGUID().GetCounter()))
        RefreshNativeTransportPresentation(player, true);
}

struct VisibleWeaponValues
{
    uint32 entry = 0;
    uint32 enchantment = 0;
};

VisibleWeaponValues GetVisibleWeaponValuesForViewer(
    Player* owner, Player* viewer, uint8 slot)
{
    uint16 const enchantmentField = static_cast<uint16>(
        PLAYER_VISIBLE_ITEM_1_ENCHANTMENT + (slot * 2));
    VisibleWeaponValues values = {
        GetVisibleItemEntryForViewer(owner, viewer, slot),
        owner->GetUInt32Value(enchantmentField)
    };

    Item* item = owner->GetItemByPos(INVENTORY_SLOT_BAG_0, slot);
    if (!item)
        return values;

    bool const hideTransmog =
        !sTransmogrification->IsEnabled() ||
        viewer->GetPlayerSetting("mod-transmog", SETTING_HIDE_TRANSMOG).value;
    values.enchantment = sTransmogrification->GetVisibleEnchantments(item, slot, hideTransmog);
    return values;
}

void SendWeaponValuesUpdate(
    Player* owner,
    Player* viewer,
    VisibleWeaponValues const& mainHand,
    VisibleWeaponValues const& offHand)
{
    uint16 const mainHandEntryField = static_cast<uint16>(
        PLAYER_VISIBLE_ITEM_1_ENTRYID + (EQUIPMENT_SLOT_MAINHAND * 2));
    uint16 const mainHandEnchantmentField = static_cast<uint16>(
        PLAYER_VISIBLE_ITEM_1_ENCHANTMENT + (EQUIPMENT_SLOT_MAINHAND * 2));
    uint16 const offHandEntryField = static_cast<uint16>(
        PLAYER_VISIBLE_ITEM_1_ENTRYID + (EQUIPMENT_SLOT_OFFHAND * 2));
    uint16 const offHandEnchantmentField = static_cast<uint16>(
        PLAYER_VISIBLE_ITEM_1_ENCHANTMENT + (EQUIPMENT_SLOT_OFFHAND * 2));

    UpdateMask updateMask;
    updateMask.SetCount(owner->GetValuesCount());
    updateMask.SetBit(mainHandEntryField);
    updateMask.SetBit(mainHandEnchantmentField);
    updateMask.SetBit(offHandEntryField);
    updateMask.SetBit(offHandEnchantmentField);

    ByteBuffer block(80);
    block << uint8(UPDATETYPE_VALUES);
    block << owner->GetPackGUID();
    block << uint8(updateMask.GetBlockCount());
    updateMask.AppendToPacket(&block);
    // Update values must follow their strictly ascending field indexes.
    block << mainHand.entry;
    block << mainHand.enchantment;
    block << offHand.entry;
    block << offHand.enchantment;

    UpdateData updates;
    updates.AddUpdateBlock(block);
    WorldPacket packet;
    updates.BuildPacket(packet);
    viewer->SendDirectMessage(&packet);
}

void SendWeaponAttachmentRebuild(Player* owner, Player* viewer)
{
    VisibleWeaponValues const mainHand = GetVisibleWeaponValuesForViewer(
        owner, viewer, EQUIPMENT_SLOT_MAINHAND);
    VisibleWeaponValues const offHand = GetVisibleWeaponValuesForViewer(
        owner, viewer, EQUIPMENT_SLOT_OFFHAND);
    if (!mainHand.entry && !mainHand.enchantment &&
        !offHand.entry && !offHand.enchantment)
    {
        return;
    }

    VisibleWeaponValues const cleared;
    SendWeaponValuesUpdate(owner, viewer, cleared, cleared);
    SendWeaponValuesUpdate(owner, viewer, mainHand, offHand);
}

void ForceWeaponAttachmentRebuild(Player* player)
{
    if (!player || !player->IsInWorld())
        return;

    SendWeaponAttachmentRebuild(player, player);
    SendForceDisplayUpdate(player);

    player->DoForAllVisiblePlayers([player](Player* viewer)
    {
        if (!viewer || viewer == player || !viewer->IsInWorld() || !viewer->HaveAtClient(player))
            return;

        SendWeaponAttachmentRebuild(player, viewer);
    });

    // The temporary values exist only in direct packets. Server state, cached
    // update buffers, and normal remote object updates remain untouched.
}

void SetAppearanceFields(Player* player, AppearanceState const& state)
{
    player->SetByteValue(PLAYER_BYTES, PLAYER_BYTES_OFFSET_SKIN_ID, state.skin);
    player->SetByteValue(PLAYER_BYTES, PLAYER_BYTES_OFFSET_FACE_ID, state.face);
    player->SetByteValue(PLAYER_BYTES, PLAYER_BYTES_OFFSET_HAIR_STYLE_ID, state.hairStyle);
    player->SetByteValue(PLAYER_BYTES, PLAYER_BYTES_OFFSET_HAIR_COLOR_ID, state.hairColor);
    player->SetByteValue(PLAYER_BYTES_2, PLAYER_BYTES_2_OFFSET_FACIAL_STYLE, state.facialStyle);
}

void ApplyAppearance(Player* player, AppearanceState const& state)
{
    SetAppearanceFields(player, state);

    uint32 ownerId = player->GetGUID().GetCounter();
    RaceIllusionState savedIllusion;
    bool hasIllusion = GetRaceIllusion(ownerId, savedIllusion);
    bool illusionRemoved = false;
    if (hasIllusion)
    {
        RaceIllusionState illusion;
        if (BuildRaceIllusionState(
                player, savedIllusion.race, illusion,
                &savedIllusion.appearance))
        {
            CacheRaceIllusion(ownerId, &illusion);
            PersistRaceIllusion(player, &illusion);
        }
        else
        {
            CacheRaceIllusion(ownerId, nullptr);
            PersistRaceIllusion(player, nullptr);
            illusionRemoved = true;
        }
        ForceRaceIllusionUpdate(player);
    }

    ForceAppearanceRebuild(player);
    if (illusionRemoved)
        player->GetReputationMgr().SendInitialReputations();
    PersistAppearance(player);
}

void HandleSetCustomizerGender(
    Player* player, std::vector<std::string_view> const& fields)
{
    uint32 requestedGender = 0;
    if (!player || fields.size() != 2 || !ParseUInt(fields[1], requestedGender)
        || requestedGender > GENDER_FEMALE)
    {
        return;
    }

    uint8 gender = static_cast<uint8>(requestedGender);
    uint8 currentGender = player->GetByteValue(
        PLAYER_BYTES_3, PLAYER_BYTES_3_OFFSET_GENDER);
    if (gender == currentGender)
    {
        SendCustomizerSnapshot(player);
        return;
    }

    AppearanceContext targetContext = {
        static_cast<uint8>(player->getRace(true)),
        gender
    };
    AppearanceState appearance;
    if (!ResolveAppearance(targetContext, GetAppearanceState(player), appearance))
    {
        SendCustomizerSnapshot(player);
        return;
    }

    uint32 ownerId = player->GetGUID().GetCounter();
    RaceIllusionState savedIllusion;
    bool hasIllusion = GetRaceIllusion(ownerId, savedIllusion);
    bool illusionRemoved = false;
    CacheRaceIllusion(ownerId, nullptr);

    player->SetByteValue(UNIT_FIELD_BYTES_0, 2, gender);
    player->SetByteValue(PLAYER_BYTES_3, PLAYER_BYTES_3_OFFSET_GENDER, gender);
    SetAppearanceFields(player, appearance);
    player->InitDisplayIds();
    player->RestoreDisplayId();

    if (hasIllusion)
    {
        RaceIllusionState illusion;
        if (BuildRaceIllusionState(
                player, savedIllusion.race, illusion,
                &savedIllusion.appearance))
        {
            CacheRaceIllusion(ownerId, &illusion);
            PersistRaceIllusion(player, &illusion);
        }
        else
        {
            PersistRaceIllusion(player, nullptr);
            illusionRemoved = true;
        }
    }

    ForceRaceIllusionUpdate(player);
    ForceAppearanceRebuild(player);
    if (illusionRemoved)
        player->GetReputationMgr().SendInitialReputations();
    PersistAppearance(player);
    sCharacterCache->UpdateCharacterData(player->GetGUID(), player->GetName(), gender);
    SendCustomizerSnapshot(player);
}

void HandleSetRaceIllusion(
    Player* player, std::vector<std::string_view> const& fields)
{
    uint32 requestedRace = 0;
    if (!player || fields.size() != 2 || !ParseUInt(fields[1], requestedRace)
        || (requestedRace && !IsSupportedRaceIllusion(requestedRace)))
    {
        return;
    }

    if (requestedRace == player->getRace(true))
        requestedRace = 0;

    uint32 ownerId = player->GetGUID().GetCounter();
    RaceIllusionState state;
    if (requestedRace && !BuildRaceIllusionState(
            player, static_cast<uint8>(requestedRace), state))
    {
        SendCustomizerSnapshot(player);
        return;
    }

    if (requestedRace)
        CacheRaceIllusion(ownerId, &state);
    else
        CacheRaceIllusion(ownerId, nullptr);

    PersistRaceIllusion(player, requestedRace ? &state : nullptr);
    ForceRaceIllusionUpdate(player);
    ForceAppearanceRebuild(player);
    player->GetReputationMgr().SendInitialReputations();
    SendCustomizerSnapshot(player);
}

void HandleSetCustomizerPart(
    Player* player, std::vector<std::string_view> const& fields)
{
    uint32 partValue = 0;
    uint32 value = 0;
    if (!player || fields.size() != 3
        || !ParseUInt(fields[1], partValue)
        || !ParseUInt(fields[2], value))
    {
        return;
    }

    if (partValue > static_cast<uint32>(CustomizerPart::EyeColor)
        || value > std::numeric_limits<uint8>::max())
    {
        SendCustomizerSnapshot(player);
        return;
    }

    uint32 ownerId = player->GetGUID().GetCounter();
    RaceIllusionState illusion;
    bool hasIllusion = GetRaceIllusion(ownerId, illusion);
    AppearanceState state = hasIllusion ? illusion.appearance : GetAppearanceState(player);
    AppearanceContext context = hasIllusion
        ? AppearanceContext {
            illusion.race,
            illusion.visualGender
        }
        : GetAppearanceContext(player);
    auto ensureValidFace = [&]()
    {
        if (HasCharSection(
                context, 1, state.face, state.skin,
                CHAR_SECTION_SOURCE_CHARACTER_CREATION))
        {
            return true;
        }

        std::vector<uint32> faces = CollectCharSectionValues(
            context, 1, -1, state.skin, true,
            CHAR_SECTION_SOURCE_CHARACTER_CREATION);
        if (faces.empty())
            return false;

        state.face = static_cast<uint8>(faces.front());
        return true;
    };

    switch (static_cast<CustomizerPart>(partValue))
    {
        case CustomizerPart::Skin:
        {
            uint8 selectedColor = 0;
            if (!ResolveSkinToneSelection(
                    context, state.skin, value, selectedColor))
            {
                SendCustomizerSnapshot(player);
                return;
            }
            state.skin = selectedColor;
            if (!ensureValidFace())
            {
                SendCustomizerSnapshot(player);
                return;
            }
            break;
        }
        case CustomizerPart::Face:
            if (!HasCharSection(
                    context, 1, value, state.skin,
                    CHAR_SECTION_SOURCE_CHARACTER_CREATION))
            {
                SendCustomizerSnapshot(player);
                return;
            }
            state.face = static_cast<uint8>(value);
            break;
        case CustomizerPart::HairStyle:
        {
            if (!HasHairStyle(context, value))
            {
                SendCustomizerSnapshot(player);
                return;
            }
            state.hairStyle = static_cast<uint8>(value);
            if (!HasCharSection(
                    context, 3, state.hairStyle, state.hairColor,
                    CHAR_SECTION_SOURCE_PLAYER))
            {
                std::vector<uint32> colors =
                    CollectCharSectionValues(
                        context, 3, state.hairStyle, -1, false,
                        CHAR_SECTION_SOURCE_PLAYER);
                if (colors.empty())
                {
                    SendCustomizerSnapshot(player);
                    return;
                }
                state.hairColor = static_cast<uint8>(colors.front());
            }
            break;
        }
        case CustomizerPart::HairColor:
            if (!HasCharSection(
                    context, 3, state.hairStyle, value,
                    CHAR_SECTION_SOURCE_PLAYER))
            {
                SendCustomizerSnapshot(player);
                return;
            }
            state.hairColor = static_cast<uint8>(value);
            break;
        case CustomizerPart::FacialStyle:
            if (!HasFacialStyle(context, value))
            {
                SendCustomizerSnapshot(player);
                return;
            }
            state.facialStyle = static_cast<uint8>(value);
            break;
        case CustomizerPart::EyeColor:
        {
            uint8 selectedColor = 0;
            if (!ResolveEyeColorSelection(
                    context, state.skin, value, selectedColor))
            {
                SendCustomizerSnapshot(player);
                return;
            }
            state.skin = selectedColor;
            if (!ensureValidFace())
            {
                SendCustomizerSnapshot(player);
                return;
            }
            break;
        }
    }

    if (hasIllusion)
    {
        illusion.appearance = state;
        illusion.sourceAppearance = GetAppearanceState(player);
        CacheRaceIllusion(ownerId, &illusion);
        PersistRaceIllusion(player, &illusion);
        ForceRaceIllusionUpdate(player);
        ForceAppearanceRebuild(player);
    }
    else
        ApplyAppearance(player, state);
    SendCustomizerSnapshot(player);
}

void HandleQueueLoginCustomize(
    Player* player, std::vector<std::string_view> const& fields)
{
    if (!player || fields.size() != 1)
        return;

    // This bridge action is deliberately self-scoped. It accepts no character
    // name or GUID and does not expose the GM command's arbitrary-target path.
    player->SetAtLoginFlag(AT_LOGIN_CUSTOMIZE);

    CharacterDatabasePreparedStatement* stmt =
        CharacterDatabase.GetPreparedStatement(CHAR_UPD_ADD_AT_LOGIN_FLAG);
    stmt->SetData(0, static_cast<uint16>(AT_LOGIN_CUSTOMIZE));
    stmt->SetData(1, player->GetGUID().GetCounter());
    CharacterDatabase.DirectExecute(stmt);

    SendLoginCustomizeState(player);
}

bool MatchesSearch(ItemTemplate const* itemTemplate, std::string const& loweredSearch)
{
    if (loweredSearch.empty())
        return true;

    return ToLower(itemTemplate->Name1).find(loweredSearch) != std::string::npos;
}

bool IsValidAppearanceForTarget(
    Player* player, Item* targetItem, ItemTemplate const* sourceTemplate,
    std::string const& loweredSearch)
{
    if (!player || !targetItem || !sourceTemplate)
        return false;

    if (sTransmogrification->GetFakeEntry(targetItem->GetGUID()) == sourceTemplate->ItemId)
        return false;

    if (!MatchesSearch(sourceTemplate, loweredSearch))
        return false;

    return sTransmogrification->CanTransmogrifyItemWithItem(player, targetItem->GetTemplate(), sourceTemplate);
}

void SortAppearanceEntries(std::vector<uint32>& entries)
{
    if (!sConfigMgr->GetOption<bool>("Transmogrification.EnableSortByQualityAndName", true))
        return;

    std::sort(entries.begin(), entries.end(), [](uint32 left, uint32 right)
    {
        ItemTemplate const* leftTemplate = sObjectMgr->GetItemTemplate(left);
        ItemTemplate const* rightTemplate = sObjectMgr->GetItemTemplate(right);

        if (!leftTemplate || !rightTemplate)
            return left < right;

        int leftQuality = 7 - static_cast<int>(leftTemplate->Quality);
        int rightQuality = 7 - static_cast<int>(rightTemplate->Quality);
        return std::tie(leftQuality, leftTemplate->Name1, leftTemplate->ItemId) <
               std::tie(rightQuality, rightTemplate->Name1, rightTemplate->ItemId);
    });
}

std::vector<uint32> GetAvailableAppearanceEntries(Player* player, Item* targetItem, std::string_view search)
{
    std::vector<uint32> entries;
    if (!sTransmogrification->IsEnabled() || !player || !targetItem)
        return entries;

    std::string loweredSearch = ToLower(search);
    std::unordered_set<uint32> seen;

    auto tryAddTemplate = [&](ItemTemplate const* sourceTemplate)
    {
        if (!sourceTemplate)
            return;

        uint32 itemId = sourceTemplate->ItemId;
        if (seen.find(itemId) != seen.end())
            return;

        if (!IsValidAppearanceForTarget(player, targetItem, sourceTemplate, loweredSearch))
            return;

        seen.insert(itemId);
        entries.push_back(itemId);
    };

    if (sTransmogrification->GetUseCollectionSystem())
    {
        uint32 accountId = player->GetSession()->GetAccountId();
        auto itr = sTransmogrification->collectionCache.find(accountId);
        if (itr != sTransmogrification->collectionCache.end())
        {
            for (uint32 itemId : itr->second)
                tryAddTemplate(sObjectMgr->GetItemTemplate(itemId));
        }
    }
    else
    {
        for (uint8 slot = EQUIPMENT_SLOT_START; slot < EQUIPMENT_SLOT_END; ++slot)
            if (Item* item = player->GetItemByPos(INVENTORY_SLOT_BAG_0, slot))
                tryAddTemplate(item->GetTemplate());

        for (uint8 slot = INVENTORY_SLOT_ITEM_START; slot < INVENTORY_SLOT_ITEM_END; ++slot)
            if (Item* item = player->GetItemByPos(INVENTORY_SLOT_BAG_0, slot))
                tryAddTemplate(item->GetTemplate());

        for (uint8 bagPos = INVENTORY_SLOT_BAG_START; bagPos < INVENTORY_SLOT_BAG_END; ++bagPos)
        {
            Bag* bag = player->GetBagByPos(bagPos);
            if (!bag)
                continue;

            for (uint32 slot = 0; slot < bag->GetBagSize(); ++slot)
                if (Item* item = player->GetItemByPos(bagPos, slot))
                    tryAddTemplate(item->GetTemplate());
        }
    }

    SortAppearanceEntries(entries);
    return entries;
}

bool PlayerHasSourceItem(Player* player, uint32 itemEntry)
{
    for (uint8 slot = EQUIPMENT_SLOT_START; slot < EQUIPMENT_SLOT_END; ++slot)
        if (Item* item = player->GetItemByPos(INVENTORY_SLOT_BAG_0, slot))
            if (item->GetEntry() == itemEntry)
                return true;

    for (uint8 slot = INVENTORY_SLOT_ITEM_START; slot < INVENTORY_SLOT_ITEM_END; ++slot)
        if (Item* item = player->GetItemByPos(INVENTORY_SLOT_BAG_0, slot))
            if (item->GetEntry() == itemEntry)
                return true;

    for (uint8 bagPos = INVENTORY_SLOT_BAG_START; bagPos < INVENTORY_SLOT_BAG_END; ++bagPos)
    {
        Bag* bag = player->GetBagByPos(bagPos);
        if (!bag)
            continue;

        for (uint32 slot = 0; slot < bag->GetBagSize(); ++slot)
            if (Item* item = player->GetItemByPos(bagPos, slot))
                if (item->GetEntry() == itemEntry)
                    return true;
    }

    return false;
}

bool PlayerCanUseSourceEntry(Player* player, Item* targetItem, uint32 itemEntry)
{
    ItemTemplate const* sourceTemplate = sObjectMgr->GetItemTemplate(itemEntry);
    if (!IsValidAppearanceForTarget(player, targetItem, sourceTemplate, ""))
        return false;

    if (sTransmogrification->GetUseCollectionSystem())
    {
        uint32 accountId = player->GetSession()->GetAccountId();
        auto itr = sTransmogrification->collectionCache.find(accountId);
        return itr != sTransmogrification->collectionCache.end() && itr->second.find(itemEntry) != itr->second.end();
    }

    return PlayerHasSourceItem(player, itemEntry);
}

void SendTransmogSnapshot(Player* player)
{
    if (!player)
        return;

    for (uint8 slot = EQUIPMENT_SLOT_START; slot < EQUIPMENT_SLOT_END; ++slot)
    {
        if (!IsAddonSupportedEquipmentSlot(slot))
            continue;

        uint32 visibleField = VisibleFieldFromEquipmentSlot(slot);
        if (!sTransmogrification->IsEnabled())
        {
            SendAddonMessage(player, Acore::StringFormat("CLEAR|{}", visibleField));
            if (IsEnchantVisualEquipmentSlot(slot))
                SendAddonMessage(player, Acore::StringFormat("ENCHANT_CLEAR|{}", visibleField));
            continue;
        }

        Item* item = player->GetItemByPos(INVENTORY_SLOT_BAG_0, slot);
        if (!item)
        {
            SendAddonMessage(player, Acore::StringFormat("CLEAR|{}", visibleField));
            if (IsEnchantVisualEquipmentSlot(slot))
                SendAddonMessage(player, Acore::StringFormat("ENCHANT_CLEAR|{}", visibleField));
            continue;
        }

        uint32 fakeEntry = sTransmogrification->GetFakeEntry(item->GetGUID());
        if (fakeEntry)
        {
            uint32 clientEntry = fakeEntry == HIDDEN_ITEM_ID ? 0 : fakeEntry;
            SendAddonMessage(player, Acore::StringFormat("SET|{}|{}|{}", visibleField, clientEntry, item->GetEntry()));
        }
        else
            SendAddonMessage(player, Acore::StringFormat("CLEAR|{}", visibleField));

        if (!IsEnchantVisualEquipmentSlot(slot))
            continue;

        uint32 fakeEnchant = sTransmogrification->GetFakeEnchant(item->GetGUID());
        if (sTransmogrification->CanApplyEnchantVisual(item, slot, fakeEnchant))
            SendAddonMessage(player, Acore::StringFormat("ENCHANT_SET|{}|{}", visibleField, fakeEnchant));
        else
            SendAddonMessage(player, Acore::StringFormat("ENCHANT_CLEAR|{}", visibleField));
    }
}

void SendEnchantVisualTab(Player* player, uint32 page, Item* targetItem, uint8 slot)
{
    if (page == 0)
        page = 1;

    std::vector<uint32> entries;
    if (sTransmogrification->IsEnabled() && sTransmogrification->GetEnableEnchantVisuals() &&
        targetItem && IsEnchantVisualEquipmentSlot(slot) &&
        targetItem->GetTemplate() && targetItem->GetTemplate()->Class == ITEM_CLASS_WEAPON)
    {
        entries = sTransmogrification->GetAllowedEnchantVisuals();
        if (std::find(entries.begin(), entries.end(), NO_ENCHANT_VISUAL_ID) == entries.end())
            entries.insert(entries.begin(), NO_ENCHANT_VISUAL_ID);
    }

    size_t offset = (page - 1) * TRANSMOG_ADDON_PAGE_SIZE;
    size_t end = std::min(entries.size(), offset + TRANSMOG_ADDON_PAGE_SIZE);
    bool hasMorePages = entries.size() > end;
    std::string csv = offset < entries.size() ? JoinIds(entries, offset, end) : "";

    for (size_t i = offset; i < end; ++i)
    {
        SendAddonMessage(player, Acore::StringFormat(
            "ENCHANT_NAME|{}|{}", entries[i],
            EncodeAddonText(GetEnchantVisualName(player, entries[i]))));
    }

    SendAddonMessage(player, Acore::StringFormat("ENCHANT_TAB|{}|{}|{}", page, hasMorePages ? 1 : 0, csv));
}

void SendTab(Player* player, uint32 page, std::vector<uint32> const& entries)
{
    if (page == 0)
        page = 1;

    size_t offset = (page - 1) * TRANSMOG_ADDON_PAGE_SIZE;
    size_t end = std::min(entries.size(), offset + TRANSMOG_ADDON_PAGE_SIZE);
    bool hasMorePages = entries.size() > end;
    std::string csv = offset < entries.size() ? JoinIds(entries, offset, end) : "";

    SendAddonMessage(player, Acore::StringFormat("TAB|{}|{}|{}", page, hasMorePages ? 1 : 0, csv));
}

void SendNotification(Player* player, TransmogStrings result)
{
    if (!player || !player->GetSession())
        return;

    WorldSession* session = player->GetSession();
    if (result == LANG_TRANSMOG_OK)
        session->SendAreaTriggerMessage("{}", *session->GetModuleString("mod-transmog", LANG_TRANSMOG_OK));
    else
        ChatHandler(session).SendNotification(*session->GetModuleString("mod-transmog", result));
}

void HandleSetCurrentSlotItemIDs(Player* player, std::vector<std::string_view> const& fields, bool withSearch)
{
    uint32 visibleField = 0;
    uint32 page = 1;

    if (fields.size() < 3 || !ParseUInt(fields[1], visibleField) || !ParseUInt(fields[2], page))
        return;

    uint8 slot = EquipmentSlotFromVisibleField(visibleField);
    if (slot >= EQUIPMENT_SLOT_END)
        return;

    Item* targetItem = player->GetItemByPos(INVENTORY_SLOT_BAG_0, slot);
    std::string_view search = withSearch && fields.size() >= 4 ? fields[3] : std::string_view();
    SendTab(player, page, GetAvailableAppearanceEntries(player, targetItem, search));
}

void HandleSetCurrentEnchantVisualIDs(Player* player, std::vector<std::string_view> const& fields)
{
    uint32 visibleField = 0;
    uint32 page = 1;

    if (fields.size() < 3 || !ParseUInt(fields[1], visibleField) || !ParseUInt(fields[2], page))
        return;

    uint8 slot = EquipmentSlotFromVisibleField(visibleField);
    if (slot >= EQUIPMENT_SLOT_END)
        return;

    Item* targetItem = player->GetItemByPos(INVENTORY_SLOT_BAG_0, slot);
    SendEnchantVisualTab(player, page, targetItem, slot);
}

void HandleEquipTransmogItem(Player* player, std::vector<std::string_view> const& fields)
{
    if (!sTransmogrification->IsEnabled())
    {
        SendTransmogSnapshot(player);
        return;
    }

    if (fields.size() < 3)
        return;

    uint32 visibleField = 0;
    if (!ParseUInt(fields[2], visibleField))
        return;

    uint8 slot = EquipmentSlotFromVisibleField(visibleField);
    if (slot >= EQUIPMENT_SLOT_END)
        return;

    Item* targetItem = player->GetItemByPos(INVENTORY_SLOT_BAG_0, slot);
    if (!targetItem)
    {
        SendNotification(player, LANG_TRANSMOG_MISSING_DEST_ITEM);
        SendTransmogSnapshot(player);
        return;
    }

    TransmogStrings result = LANG_TRANSMOG_INVALID_SRC_ENTRY;
    if (fields[1].empty())
    {
        result = sTransmogrification->Transmogrify(player, ObjectGuid::Empty, slot);
    }
    else
    {
        uint32 itemEntry = 0;
        if (!ParseUInt(fields[1], itemEntry))
            return;

        if (itemEntry == 0)
        {
            if (sTransmogrification->GetAllowHiddenTransmog())
                result = sTransmogrification->Transmogrify(player, UINT_MAX, slot);
        }
        else if (PlayerCanUseSourceEntry(player, targetItem, itemEntry))
        {
            result = sTransmogrification->Transmogrify(player, itemEntry, slot);
        }
    }

    SendNotification(player, result);
    if (result == LANG_TRANSMOG_OK &&
        sTransmogrification->ShowSetDisclaimer &&
        !player->GetPlayerSetting("mod-transmog", SETTING_HIDE_SET_DISCLAIMER).value &&
        targetItem->GetTemplate()->ItemSet)
    {
        WorldSession* session = player->GetSession();
        ChatHandler(session).PSendSysMessage(
            "{}", *session->GetModuleString(
                "mod-transmog", LANG_TRANSMOG_SET_DISCLAIMER));
    }

    if ((result == LANG_TRANSMOG_OK || result == LANG_TRANSMOG_UNTRANSMOG_OK) &&
        IsEnchantVisualEquipmentSlot(slot))
    {
        SendSheathSnapshot(player);
        BroadcastRemoteAppearanceSnapshot(player);
        ForceWeaponAttachmentRebuild(player);
    }
    SendTransmogSnapshot(player);
}

void HandleSetEnchantVisual(Player* player, std::vector<std::string_view> const& fields)
{
    if (!sTransmogrification->IsEnabled() || !sTransmogrification->GetEnableEnchantVisuals())
    {
        SendTransmogSnapshot(player);
        return;
    }

    if (fields.size() < 3)
        return;

    uint32 visibleField = 0;
    if (!ParseUInt(fields[2], visibleField))
        return;

    uint8 slot = EquipmentSlotFromVisibleField(visibleField);
    if (!IsEnchantVisualEquipmentSlot(slot))
        return;

    Item* targetItem = player->GetItemByPos(INVENTORY_SLOT_BAG_0, slot);
    if (!targetItem)
    {
        SendNotification(player, LANG_TRANSMOG_MISSING_DEST_ITEM);
        SendTransmogSnapshot(player);
        return;
    }

    TransmogStrings result = LANG_TRANSMOG_INVALID_SRC_ENTRY;
    uint32 enchantId = 0;
    if (fields[1].empty() || (ParseUInt(fields[1], enchantId) && enchantId == 0))
    {
        sTransmogrification->DeleteFakeEnchant(player, slot, targetItem);
        result = LANG_TRANSMOG_UNTRANSMOG_OK;
    }
    else if (ParseUInt(fields[1], enchantId) && sTransmogrification->CanApplyEnchantVisual(targetItem, slot, enchantId))
    {
        sTransmogrification->SetFakeEnchant(player, enchantId, slot, targetItem);
        result = LANG_TRANSMOG_OK;
    }

    SendNotification(player, result);
    if (result == LANG_TRANSMOG_OK || result == LANG_TRANSMOG_UNTRANSMOG_OK)
    {
        SendSheathSnapshot(player);
        BroadcastRemoteAppearanceSnapshot(player);
        ForceWeaponAttachmentRebuild(player);
    }
    SendTransmogSnapshot(player);
}

void HandleGetItemsWithSameAppearance(Player* player, std::vector<std::string_view> const& fields)
{
    uint32 itemEntry = 0;
    if (fields.size() < 2 || !ParseUInt(fields[1], itemEntry))
        return;

    ItemTemplate const* sourceTemplate = sObjectMgr->GetItemTemplate(itemEntry);
    if (!sourceTemplate)
        return;

    std::vector<uint32> matchingEntries;
    ItemTemplateContainer const* itemTemplates = sObjectMgr->GetItemTemplateStore();
    for (ItemTemplateContainer::const_iterator itr = itemTemplates->begin(); itr != itemTemplates->end(); ++itr)
    {
        ItemTemplate const& itemTemplate = itr->second;
        if (itemTemplate.ItemId != itemEntry &&
            itemTemplate.DisplayInfoID == sourceTemplate->DisplayInfoID &&
            (itemTemplate.Class == ITEM_CLASS_ARMOR || itemTemplate.Class == ITEM_CLASS_WEAPON))
        {
            matchingEntries.push_back(itemTemplate.ItemId);
        }
    }

    std::sort(matchingEntries.begin(), matchingEntries.end());
    SendIdChunks(player, Acore::StringFormat("MATCH|{}|", itemEntry), matchingEntries);
}

void HandleSyncCollectedAppearances(Player* player)
{
    if (!sTransmogrification->GetUseCollectionSystem())
    {
        SendAddonMessage(player, "COLL_BEGIN|0");
        SendAddonMessage(player, "COLL_END|0");
        return;
    }

    uint32 accountId = player->GetSession()->GetAccountId();
    std::vector<uint32> entries;
    auto itr = sTransmogrification->collectionCache.find(accountId);
    if (itr != sTransmogrification->collectionCache.end())
        entries.assign(itr->second.begin(), itr->second.end());

    std::sort(entries.begin(), entries.end());

    SendAddonMessage(player, Acore::StringFormat("COLL_BEGIN|{}", entries.size()));
    SendIdChunks(player, "COLL_ITEMS|", entries);
    SendAddonMessage(player, Acore::StringFormat("COLL_END|{}", entries.size()));
}

void HandleSetBackSheathFlip(
    Player* player, std::vector<std::string_view> const& fields)
{
    uint32 enabledValue = 0;
    if (!player || fields.size() != 2 ||
        !ParseUInt(fields[1], enabledValue) || enabledValue > 1)
    {
        return;
    }

    const uint32 ownerId = player->GetGUID().GetCounter();
    const bool enabled = enabledValue == 1;
    CacheBackSheathFlip(ownerId, enabled);
    SendSheathSnapshot(player);
    BroadcastRemoteAppearanceSnapshot(player);
    ForceWeaponAttachmentRebuild(player);

    PersistWeaponPlacementOptions(Acore::StringFormat(
        "INSERT INTO `custom_transmogrification_character_options` "
        "(`Owner`, `BackSheathFlip`) VALUES ({}, {}) "
        "ON DUPLICATE KEY UPDATE "
        "`BackSheathFlip` = VALUES(`BackSheathFlip`)",
        ownerId, enabled ? 1 : 0));
}

void HandleSetHandWeaponFlip(
    Player* player, std::vector<std::string_view> const& fields)
{
    uint32 hand = 0;
    uint32 enabledValue = 0;
    if (!player || fields.size() != 3 ||
        !ParseUInt(fields[1], hand) || hand < 1 || hand > 2 ||
        !ParseUInt(fields[2], enabledValue) || enabledValue > 1)
    {
        return;
    }

    const uint32 ownerId = player->GetGUID().GetCounter();
    const bool enabled = enabledValue == 1;
    HandWeaponFlipState state = GetHandWeaponFlipState(ownerId);
    if (hand == 1)
        state.mainHand = enabled;
    else
        state.offHand = enabled;

    CacheHandWeaponFlipState(ownerId, state);
    SendSheathSnapshot(player);
    BroadcastRemoteAppearanceSnapshot(player);
    ForceWeaponAttachmentRebuild(player);

    PersistWeaponPlacementOptions(Acore::StringFormat(
        "INSERT INTO `custom_transmogrification_character_options` "
        "(`Owner`, `MainHandWeaponFlip`, `OffHandWeaponFlip`) "
        "VALUES ({}, {}, {}) "
        "ON DUPLICATE KEY UPDATE "
        "`MainHandWeaponFlip` = VALUES(`MainHandWeaponFlip`), "
        "`OffHandWeaponFlip` = VALUES(`OffHandWeaponFlip`)",
        ownerId,
        state.mainHand ? 1 : 0,
        state.offHand ? 1 : 0));
}

void HandleSetReverseGrip(
    Player* player, std::vector<std::string_view> const& fields)
{
    uint32 hand = 0;
    uint32 enabledValue = 0;
    if (!player || fields.size() != 3 ||
        !ParseUInt(fields[1], hand) || hand < 1 || hand > 2 ||
        !ParseUInt(fields[2], enabledValue) || enabledValue > 1)
    {
        return;
    }

    const uint32 ownerId = player->GetGUID().GetCounter();
    const bool enabled = enabledValue == 1;
    HandWeaponFlipState state = GetHandWeaponFlipState(ownerId);
    if (hand == 1)
        state.mainHandReverse = enabled;
    else
        state.offHandReverse = enabled;

    CacheHandWeaponFlipState(ownerId, state);
    SendSheathSnapshot(player);
    BroadcastRemoteAppearanceSnapshot(player);
    ForceWeaponAttachmentRebuild(player);

    PersistWeaponPlacementOptions(Acore::StringFormat(
        "INSERT INTO `custom_transmogrification_character_options` "
        "(`Owner`, `MainHandReverseGrip`, `OffHandReverseGrip`) "
        "VALUES ({}, {}, {}) "
        "ON DUPLICATE KEY UPDATE "
        "`MainHandReverseGrip` = VALUES(`MainHandReverseGrip`), "
        "`OffHandReverseGrip` = VALUES(`OffHandReverseGrip`)",
        ownerId,
        state.mainHandReverse ? 1 : 0,
        state.offHandReverse ? 1 : 0));
}

void HandleApplyWeaponOptions(
    Player* player, std::vector<std::string_view> const& fields)
{
    uint32 version = 0;
    uint32 backSheathValue = 0;
    uint32 mainHandValue = 0;
    uint32 offHandValue = 0;
    uint32 mainHandReverseValue = 0;
    uint32 offHandReverseValue = 0;
    if (!player || fields.size() != 7 ||
        !ParseUInt(fields[1], version) || version != WEAPON_OPTIONS_FORMAT_VERSION ||
        !ParseUInt(fields[2], backSheathValue) || backSheathValue > 1 ||
        !ParseUInt(fields[3], mainHandValue) || mainHandValue > 1 ||
        !ParseUInt(fields[4], offHandValue) || offHandValue > 1 ||
        !ParseUInt(fields[5], mainHandReverseValue) || mainHandReverseValue > 1 ||
        !ParseUInt(fields[6], offHandReverseValue) || offHandReverseValue > 1)
    {
        return;
    }

    const uint32 ownerId = player->GetGUID().GetCounter();
    const bool backSheath = backSheathValue == 1;
    const HandWeaponFlipState handState = {
        mainHandValue == 1,
        offHandValue == 1,
        mainHandReverseValue == 1,
        offHandReverseValue == 1
    };

    // Publish the authoritative live state before persistence so presentation
    // is not ordered behind the synchronous multi-worker fallback.
    CacheBackSheathFlip(ownerId, backSheath);
    CacheHandWeaponFlipState(ownerId, handState);
    SendSheathSnapshot(player);
    BroadcastRemoteAppearanceSnapshot(player);
    ForceWeaponAttachmentRebuild(player);

    PersistWeaponPlacementOptions(Acore::StringFormat(
        "INSERT INTO `custom_transmogrification_character_options` "
        "(`Owner`, `BackSheathFlip`, `MainHandWeaponFlip`, `OffHandWeaponFlip`, "
        "`MainHandReverseGrip`, `OffHandReverseGrip`) "
        "VALUES ({}, {}, {}, {}, {}, {}) "
        "ON DUPLICATE KEY UPDATE "
        "`BackSheathFlip` = VALUES(`BackSheathFlip`), "
        "`MainHandWeaponFlip` = VALUES(`MainHandWeaponFlip`), "
        "`OffHandWeaponFlip` = VALUES(`OffHandWeaponFlip`), "
        "`MainHandReverseGrip` = VALUES(`MainHandReverseGrip`), "
        "`OffHandReverseGrip` = VALUES(`OffHandReverseGrip`)",
        ownerId,
        backSheath ? 1 : 0,
        handState.mainHand ? 1 : 0,
        handState.offHand ? 1 : 0,
        handState.mainHandReverse ? 1 : 0,
        handState.offHandReverse ? 1 : 0));
}

void SendTransmogCosts(Player* player, uint32 requestId)
{
    bool enabled = sTransmogrification->IsEnabled();
    bool requireToken = sTransmogrification->GetRequireToken();
    SendAddonMessage(player, Acore::StringFormat("COST_BEGIN|{}|{}|{}|{}", requestId, enabled ? 1 : 0,
        requireToken ? sTransmogrification->GetTokenEntry() : 0,
        requireToken ? sTransmogrification->GetTokenAmount() : 0));

    if (enabled)
    {
        for (uint8 slot = EQUIPMENT_SLOT_START; slot < EQUIPMENT_SLOT_END; ++slot)
        {
            if (!IsAddonSupportedEquipmentSlot(slot))
                continue;

            Item* item = player->GetItemByPos(INVENTORY_SLOT_BAG_0, slot);
            if (!item)
                continue;

            // Match Transmogrify's destination-item price and integer rounding.
            int32 cost = sTransmogrification->GetSpecialPrice(item->GetTemplate());
            cost *= sTransmogrification->GetScaledCostModifier();
            cost += sTransmogrification->GetCopperCost();
            cost = std::max<int32>(0, cost);
            int32 hiddenCost = sTransmogrification->GetHiddenTransmogIsFree() ? 0 : cost;
            SendAddonMessage(player, Acore::StringFormat("COST_SLOT|{}|{}|{}|{}|{}",
                requestId, slot + 1, item->GetEntry(), cost, hiddenCost));
        }
    }

    SendAddonMessage(player, Acore::StringFormat("COST_END|{}", requestId));
}

void HandleAddonRequest(Player* player, std::string_view payload)
{
    if (HandleTransmogAccountSets(player, payload))
        return;

    std::vector<std::string_view> fields = Split(payload, '|');
    if (fields.empty())
        return;

    std::string_view command = fields[0];

    if (command == "LoadPlayer" || command == "SetTransmogItemIDs" || command == "OnUnequipItem")
        SendTransmogSnapshot(player);
    else if (command == "LoadTransmogCosts" && fields.size() == 2)
    {
        uint32 requestId = 0;
        if (ParseUInt(fields[1], requestId))
            SendTransmogCosts(player, requestId);
    }
    else if (command == "SetCurrentSlotItemIDs")
        HandleSetCurrentSlotItemIDs(player, fields, false);
    else if (command == "SetSearchCurrentSlotItemIDs")
        HandleSetCurrentSlotItemIDs(player, fields, true);
    else if (command == "SetCurrentEnchantVisualIDs")
        HandleSetCurrentEnchantVisualIDs(player, fields);
    else if (command == "EquipTransmogItem")
        HandleEquipTransmogItem(player, fields);
    else if (command == "SetEnchantVisual")
        HandleSetEnchantVisual(player, fields);
    else if (command == "GetItemsWithSameAppearance")
        HandleGetItemsWithSameAppearance(player, fields);
    else if (command == "SyncCollectedAppearances")
        HandleSyncCollectedAppearances(player);
    else if (command == "LoadSheaths")
        SendSheathSnapshot(player);
    else if (command == "LoadNearbySheaths" && fields.size() == 2)
    {
        uint32 requestId = 0;
        if (ParseUInt(fields[1], requestId))
            SendNearbySheathSnapshot(player, requestId);
    }
    else if (command == "SetBackSheathFlip")
        HandleSetBackSheathFlip(player, fields);
    else if (command == "SetHandWeaponFlip")
        HandleSetHandWeaponFlip(player, fields);
    else if (command == "SetReverseGrip")
        HandleSetReverseGrip(player, fields);
    else if (command == "ApplyWeaponOptions")
        HandleApplyWeaponOptions(player, fields);
    else if (command == "LoadCustomizer" && fields.size() == 1)
    {
        if (GetRaceIllusionRace(player->GetGUID().GetCounter()))
        {
            ForceRaceIllusionUpdate(player);
            ForceAppearanceRebuild(player);
            player->GetReputationMgr().SendInitialReputations();
        }
        SendCustomizerSnapshot(player);
    }
    else if (command == "SetCustomizerPart")
        HandleSetCustomizerPart(player, fields);
    else if (command == "SetEyeHalo")
        HandleSetEyeHalo(player, fields);
    else if (command == "SetCustomizerGender")
        HandleSetCustomizerGender(player, fields);
    else if (command == "SetRaceIllusion")
        HandleSetRaceIllusion(player, fields);
    else if (command == "QueueLoginCustomize")
        HandleQueueLoginCustomize(player, fields);
}
}

class transmog_addon_bridge_player_script : public PlayerScript
{
public:
    transmog_addon_bridge_player_script() : PlayerScript("transmog_addon_bridge_player_script", {
        PLAYERHOOK_CAN_PLAYER_USE_PRIVATE_CHAT,
        PLAYERHOOK_ON_LOAD_FROM_DB,
        PLAYERHOOK_ON_LOGIN,
        PLAYERHOOK_ON_UPDATE,
        PLAYERHOOK_ON_BEFORE_SEND_REPUTATION_STANDING,
        PLAYERHOOK_ON_DELETE,
        PLAYERHOOK_ON_DELETE_FROM_DB,
        PLAYERHOOK_ON_BEFORE_TELEPORT,
        PLAYERHOOK_ON_PLAYER_RESURRECT,
        PLAYERHOOK_CAN_USE_BARBER_SHOP,
        PLAYERHOOK_ON_LOGOUT
    }) { }

    void OnPlayerLoadFromDB(Player* player) override
    {
        LoadRaceIllusion(player);
        TransmogEyeHalo::Load(player);
    }

    bool OnPlayerCanUseChat(Player* player, uint32 type, uint32 language, std::string& msg, Player* receiver) override
    {
        if (type != CHAT_MSG_WHISPER || language != LANG_ADDON || !player || receiver != player)
            return true;

        std::string_view raw(msg);
        std::string_view prefix(TRANSMOG_ADDON_PREFIX);

        if (!StartsWith(raw, prefix) || raw.size() <= prefix.size() || raw[prefix.size()] != '\t')
            return true;

        HandleAddonRequest(player, raw.substr(prefix.size() + 1));
        return false;
    }

    void OnPlayerLogin(Player* player) override
    {
        if (player)
        {
            const uint32 ownerId = player->GetGUID().GetCounter();
            WeaponPlacementState state = LoadWeaponPlacementState(ownerId);
            CacheBackSheathFlip(ownerId, state.backSheath);
            CacheHandWeaponFlipState(ownerId, state.hand);
            if (GetRaceIllusionRace(ownerId) || IsTwoFormsPresentation(player)
                || player->getRace(true) == RACE_TUSKARR)
            {
                ForceRaceIllusionUpdate(player);
                QueueOwnerRaceClientRefresh(ownerId);
            }
            SyncEyeHalo(player);
        }
    }

    void OnPlayerUpdate(Player* player, uint32 diff) override
    {
        SyncEyeHalo(player, diff);
        bool useNative = false;
        if (!ConsumeRaceIllusionClientRefresh(player, useNative))
            return;

        RefreshNativeTransportPresentation(player, useNative);
    }

    void OnPlayerBeforeSendReputationStanding(
        Player* player, uint32 factionId, int32& standing) override
    {
        RaceIllusionState illusion;
        bool nativeTransportPresentation = false;
        if (!player || !GetVisualRacePresentation(
                player, illusion,
                &nativeTransportPresentation)
            || MustUseNativeTransportPresentation(
                player, illusion, nativeTransportPresentation))
        {
            return;
        }

        FactionEntry const* factionEntry = sFactionStore.LookupEntry(factionId);
        if (!factionEntry)
            return;

        // The client adds the Faction.dbc base selected by its visible race to
        // this stored delta. Rebase only the wire value so its final standing
        // remains identical to the server's real-race standing.
        int32 actualBase = player->GetReputationMgr().GetBaseReputation(factionEntry);
        int32 illusionBase = GetBaseReputationForRace(
            factionEntry, illusion.race, player->getClassMask());
        int64 adjustedStanding = static_cast<int64>(standing) + actualBase - illusionBase;
        adjustedStanding = std::clamp(
            adjustedStanding,
            static_cast<int64>(std::numeric_limits<int32>::min()),
            static_cast<int64>(std::numeric_limits<int32>::max()));
        standing = static_cast<int32>(adjustedStanding);
    }

    void OnPlayerDelete(ObjectGuid guid, uint32 /*accountId*/) override
    {
        const uint32 ownerId = guid.GetCounter();
        CacheBackSheathFlip(ownerId, false);
        CacheHandWeaponFlipState(ownerId, {});
        CacheRaceIllusion(ownerId, nullptr);
        TransmogEyeHalo::Forget(ownerId);
    }

    void OnPlayerDeleteFromDB(
        CharacterDatabaseTransaction trans, uint32 ownerId) override
    {
        auto* statement = CharacterDatabase.GetPreparedStatement(CHAR_DEL_TRANSMOG_EYE_HALO);
        statement->SetData(0, ownerId);
        trans->Append(statement);
        trans->Append(
            "DELETE FROM `custom_transmogrification_character_options` "
            "WHERE `Owner` = {}",
            ownerId);
        trans->Append(
            "DELETE FROM `custom_transmogrification_race_illusion` "
            "WHERE `Owner` = {}",
            ownerId);
    }

    bool OnPlayerBeforeTeleport(
        Player* player, uint32 mapId, float /*x*/, float /*y*/, float /*z*/,
        float /*orientation*/, uint32 /*options*/, Unit* /*target*/) override
    {
        if (player && player->GetMapId() != mapId)
            BroadcastRemoteAppearanceClear(player);
        return true;
    }

    void OnPlayerResurrect(Player* player, float /*restorePercent*/, bool& /*applySickness*/) override
    {
        if (player)
            TransmogEyeHalo::QueueSync(player->GetGUID().GetCounter());
        if (player && GetRaceIllusionRace(player->GetGUID().GetCounter()))
            ForceRaceIllusionUpdate(player);
    }

    bool OnPlayerCanUseBarberShop(Player* player) override
    {
        return !HasNonPlayableRaceIllusion(player);
    }

    void OnPlayerLogout(Player* player) override
    {
        if (!player)
            return;

        const uint32 ownerId = player->GetGUID().GetCounter();
        BroadcastRemoteAppearanceClear(player);
        CacheBackSheathFlip(ownerId, false);
        CacheHandWeaponFlipState(ownerId, {});
        CacheRaceIllusion(ownerId, nullptr);
        TransmogEyeHalo::Forget(ownerId);
    }
};

class transmog_race_illusion_unit_script : public UnitScript
{
public:
    transmog_race_illusion_unit_script() : UnitScript("transmog_race_illusion_unit_script", true, {
        UNITHOOK_ON_BEFORE_MOUNT,
        UNITHOOK_ON_BEFORE_ENTER_VEHICLE,
        UNITHOOK_SHOULD_TRACK_VALUES_UPDATE_POS_BY_INDEX,
        UNITHOOK_ON_PATCH_VALUES_UPDATE,
        UNITHOOK_ON_DISPLAYID_CHANGE,
        UNITHOOK_ON_UNIT_DEATH
    }) { }

    void OnBeforeMount(Unit* unit) override
    {
        PrepareNativeTransportPresentation(unit);
    }

    void OnBeforeEnterVehicle(Unit* unit) override
    {
        PrepareNativeTransportPresentation(unit);
    }

    bool ShouldTrackValuesUpdatePosByIndex(
        Unit const* unit, uint8 /*updateType*/, uint16 index) override
    {
        if (!unit->IsPlayer())
            return false;

        return index == UNIT_FIELD_NATIVEDISPLAYID
            || index == UNIT_FIELD_BYTES_0
            || index == PLAYER_BYTES
            || index == PLAYER_BYTES_2
            || index == PLAYER_BYTES_3
            || index == PLAYER_FLAGS
            || index == PLAYER_VISIBLE_ITEM_8_ENTRYID;
    }

    void OnPatchValuesUpdate(
        Unit const* unit, ByteBuffer& valuesUpdateBuf,
        BuildValuesCachePosPointers& posPointers, Player* target) override
    {
        if (!unit->IsPlayer())
            return;

        Player const* player = unit->ToPlayer();
        // Native playable Tuskarr uses the same equipment presentation as its existing illusion.
        // Only rewrite outgoing visuals; the equipped items, stats and saved hide preferences stay intact.
        if (player->getRace(true) == RACE_TUSKARR
            && !GetRaceIllusionRace(player->GetGUID().GetCounter()) && CanRenderRaceIllusion(player))
        {
            auto flags = posPointers.other.find(PLAYER_FLAGS);
            if (flags != posPointers.other.end())
                valuesUpdateBuf.put(flags->second, player->GetUInt32Value(PLAYER_FLAGS)
                    | PLAYER_FLAGS_HIDE_HELM | PLAYER_FLAGS_HIDE_CLOAK);

            auto feet = posPointers.other.find(PLAYER_VISIBLE_ITEM_8_ENTRYID);
            if (feet != posPointers.other.end())
                valuesUpdateBuf.put(feet->second, uint32(0));
        }

        RaceIllusionState state;
        bool nativeTransportPresentation = false;
        if (!GetVisualRacePresentation(
                player, state,
                &nativeTransportPresentation))
            return;

        if (MustUseNativeTransportPresentation(
                player, state, nativeTransportPresentation))
        {
            return;
        }

        AppearanceState sourceAppearance = GetAppearanceState(player);
        uint8 sourceGender = player->GetByteValue(
            PLAYER_BYTES_3, PLAYER_BYTES_3_OFFSET_GENDER);
        if (!IsTwoFormsPresentation(player)
            && (state.sourceGender != sourceGender
                || !IsSameAppearance(state.sourceAppearance, sourceAppearance)))
        {
            RaceIllusionState refreshedState;
            if (!BuildRaceIllusionState(
                    player, state.race, refreshedState,
                    &state.appearance))
            {
                uint32 ownerId = player->GetGUID().GetCounter();
                CacheRaceIllusion(ownerId, nullptr);
                DeletePersistedRaceIllusion(ownerId);
                QueueOwnerRaceClientRefresh(ownerId);
                return;
            }

            CacheRaceIllusion(player->GetGUID().GetCounter(), &refreshedState);
            state = refreshedState;
        }

        auto nativeDisplay = posPointers.other.find(UNIT_FIELD_NATIVEDISPLAYID);
        if (nativeDisplay != posPointers.other.end())
            valuesUpdateBuf.put(nativeDisplay->second, state.displayId);

        auto unitBytes = posPointers.other.find(UNIT_FIELD_BYTES_0);
        if (unitBytes != posPointers.other.end())
        {
            uint32 value = player->GetUInt32Value(UNIT_FIELD_BYTES_0);
            value = (value & 0xFF00FF00u) | static_cast<uint32>(state.race)
                | (static_cast<uint32>(state.visualGender) << 16);
            valuesUpdateBuf.put(unitBytes->second, value);

            if (target == player && player->GetSession()->PlayerLoading())
                QueueOwnerRaceClientRefresh(player->GetGUID().GetCounter());
        }

        if (!CanRenderRaceIllusion(player))
            return;

        if (state.race == TUSKARR_RACE_ID)
        {
            auto playerFlags = posPointers.other.find(PLAYER_FLAGS);
            if (playerFlags != posPointers.other.end())
            {
                uint32 value = player->GetUInt32Value(PLAYER_FLAGS)
                    | PLAYER_FLAGS_HIDE_HELM | PLAYER_FLAGS_HIDE_CLOAK;
                valuesUpdateBuf.put(playerFlags->second, value);
            }

            auto feetEntry = posPointers.other.find(PLAYER_VISIBLE_ITEM_8_ENTRYID);
            if (feetEntry != posPointers.other.end())
                valuesUpdateBuf.put(feetEntry->second, uint32(0));
        }

        if (posPointers.UnitFieldDisplayPos >= 0)
            valuesUpdateBuf.put(posPointers.UnitFieldDisplayPos, state.displayId);

        auto appearanceBytes = posPointers.other.find(PLAYER_BYTES);
        if (appearanceBytes != posPointers.other.end())
        {
            uint32 value = static_cast<uint32>(state.appearance.skin)
                | (static_cast<uint32>(state.appearance.face) << 8)
                | (static_cast<uint32>(state.appearance.hairStyle) << 16)
                | (static_cast<uint32>(state.appearance.hairColor) << 24);
            valuesUpdateBuf.put(appearanceBytes->second, value);
        }

        auto appearanceBytes2 = posPointers.other.find(PLAYER_BYTES_2);
        if (appearanceBytes2 != posPointers.other.end())
        {
            uint32 value = player->GetUInt32Value(PLAYER_BYTES_2);
            value = (value & 0xFFFFFF00u) | static_cast<uint32>(state.appearance.facialStyle);
            valuesUpdateBuf.put(appearanceBytes2->second, value);
        }

        // PLAYER_BYTES_3 is the persistent player gender source. Rewriting only
        // UNIT_FIELD_BYTES_0 leaves female owners on the absent Tuskarr female
        // CharSections rows, which makes the otherwise valid male model render white.
        auto playerBytes3 = posPointers.other.find(PLAYER_BYTES_3);
        if (playerBytes3 != posPointers.other.end())
        {
            uint32 value = player->GetUInt32Value(PLAYER_BYTES_3);
            value = (value & 0xFFFFFF00u) | static_cast<uint32>(state.visualGender);
            valuesUpdateBuf.put(playerBytes3->second, value);
        }
    }

    void OnDisplayIdChange(Unit* unit, uint32 /*displayId*/) override
    {
        if (unit->IsPlayer())
        {
            Player* player = unit->ToPlayer();
            // The aura handler sets display before its transform id. Queue a
            // rebuild for the next update, after apply/remove is complete.
            TransmogEyeHalo::QueueSync(player->GetGUID().GetCounter());
            if (player->getRace(true) == WORGEN_RACE_ID)
            {
                ForceRaceIllusionUpdate(player);
                QueueOwnerRaceClientRefresh(player->GetGUID().GetCounter());
            }
            else if (GetRaceIllusionRace(player->GetGUID().GetCounter()) || player->getRace(true) == RACE_TUSKARR)
                ForceRaceIllusionUpdate(player);
        }
    }

    void OnUnitDeath(Unit* unit, Unit* /*killer*/) override
    {
        if (unit->IsPlayer())
        {
            Player* player = unit->ToPlayer();
            TransmogEyeHalo::QueueSync(player->GetGUID().GetCounter());
            if (GetRaceIllusionRace(player->GetGUID().GetCounter()))
                ForceRaceIllusionUpdate(player);
        }
    }
};

bool SendRaceIllusionCloneData(
    WorldSession* session, Unit* unit, ObjectGuid const& guid)
{
    if (!session || !unit || !unit->HasCloneCasterAura())
        return false;

    Unit::AuraEffectList const& cloneAuras = unit->GetAuraEffectsByType(SPELL_AURA_CLONE_CASTER);
    if (cloneAuras.empty())
        return false;

    Unit* caster = cloneAuras.front()->GetCaster();
    if (!caster || !caster->IsPlayer())
        return false;

    Player* player = caster->ToPlayer();
    RaceIllusionState state;
    bool nativeTransportPresentation = false;
    if (!GetVisualRacePresentation(
            player, state,
            &nativeTransportPresentation)
        || MustUseNativeTransportPresentation(
            player, state, nativeTransportPresentation)
        || !CanRenderRaceIllusion(player))
    {
        return false;
    }

    WorldPacket data(SMSG_MIRRORIMAGE_DATA, 68);
    data << guid;
    data << uint32(state.displayId);
    data << uint8(state.race);
    data << uint8(state.visualGender);
    data << uint8(player->getClass());
    data << uint8(state.appearance.skin);
    data << uint8(state.appearance.face);
    data << uint8(state.appearance.hairStyle);
    data << uint8(state.appearance.hairColor);
    data << uint8(state.appearance.facialStyle);
    data << uint32(player->GetGuildId());

    static EquipmentSlots const itemSlots[] = {
        EQUIPMENT_SLOT_HEAD,
        EQUIPMENT_SLOT_SHOULDERS,
        EQUIPMENT_SLOT_BODY,
        EQUIPMENT_SLOT_CHEST,
        EQUIPMENT_SLOT_WAIST,
        EQUIPMENT_SLOT_LEGS,
        EQUIPMENT_SLOT_FEET,
        EQUIPMENT_SLOT_WRISTS,
        EQUIPMENT_SLOT_HANDS,
        EQUIPMENT_SLOT_BACK,
        EQUIPMENT_SLOT_TABARD,
        EQUIPMENT_SLOT_END
    };

    bool const hidePresentationEquipment = state.race == TUSKARR_RACE_ID;
    for (EquipmentSlots const* itr = &itemSlots[0]; *itr != EQUIPMENT_SLOT_END; ++itr)
    {
        if (*itr == EQUIPMENT_SLOT_HEAD
            && (hidePresentationEquipment || player->HasPlayerFlag(PLAYER_FLAGS_HIDE_HELM)))
        {
            data << uint32(0);
        }
        else if (*itr == EQUIPMENT_SLOT_BACK
            && (hidePresentationEquipment || player->HasPlayerFlag(PLAYER_FLAGS_HIDE_CLOAK)))
        {
            data << uint32(0);
        }
        else if (*itr == EQUIPMENT_SLOT_FEET && hidePresentationEquipment)
        {
            data << uint32(0);
        }
        else if (Item const* item = player->GetItemByPos(INVENTORY_SLOT_BAG_0, *itr))
        {
            uint32 displayInfoId = item->GetTemplate()->DisplayInfoID;
            sScriptMgr->OnGlobalMirrorImageDisplayItem(item, displayInfoId);
            data << displayInfoId;
        }
        else
            data << uint32(0);
    }

    session->SendPacket(&data);
    return true;
}

class transmog_race_illusion_global_script : public GlobalScript
{
public:
    transmog_race_illusion_global_script() : GlobalScript(
        "transmog_race_illusion_global_script", {
            GLOBALHOOK_ON_BEFORE_MIRRORIMAGE_DATA_REQUEST
        }) { }

    bool OnBeforeMirrorImageDataRequest(
        WorldSession* session, Unit* unit, ObjectGuid const& guid) override
    {
        return SendRaceIllusionCloneData(session, unit, guid);
    }
};

void AddSC_transmog_addon_bridge()
{
    // Cache the pool topology before gameplay; config reloads cannot resize it.
    (void)GetCharacterDatabaseAsyncWorkerThreads();
    new transmog_addon_bridge_player_script();
    new transmog_race_illusion_unit_script();
    new transmog_race_illusion_global_script();
}
