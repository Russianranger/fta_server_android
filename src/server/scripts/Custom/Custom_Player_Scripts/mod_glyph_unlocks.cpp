/*
 * AzerothCore module: mod_glyph_unlocks
 *
 * Purpose:
 *  - Centralize glyph unlock level thresholds
 *  - Recompute PLAYER_GLYPHS_ENABLED on login and level changes
 *  - Initialize glyph slots (from GlyphSlot.dbc) safely
 *  - Provide server-backed level 70 extra glyph slots for the ExtraGlyphSlots addon
 *
 * Notes:
 *  - If you changed the *order/type* of which slot is major/minor, fix GlyphSlot.dbc accordingly.
 *  - This module assumes client uses classic WotLK 3.3.5 bit layout for PLAYER_GLYPHS_ENABLED:
 *      Bit0 0x01 -> slot index 0 (Major#1)
 *      Bit1 0x02 -> slot index 1 (Minor#1)
 *      Bit2 0x04 -> slot index 2 (Major#2)
 *      Bit3 0x08 -> slot index 3 (Minor#2)
 *      Bit4 0x10 -> slot index 4 (Major#3)
 *      Bit5 0x20 -> slot index 5 (Minor#3)
 */

#include "Bag.h"
#include "Chat.h"
#include "Config.h"
#include "DatabaseEnv.h"
#include "DBCStores.h"
#include "DBCStructure.h"
#include "Item.h"
#include "Log.h"
#include "ObjectMgr.h"
#include "Player.h"
#include "ScriptMgr.h"
#include "SharedDefines.h"
#include "SpellAuras.h"
#include "SpellDefines.h"
#include "SpellInfo.h"
#include "SpellMgr.h"
#include "StringFormat.h"
#include "World.h"
#include "WorldPacket.h"
#include "WorldSession.h"

#include <algorithm>
#include <array>
#include <cerrno>
#include <cctype>
#include <cstdlib>
#include <limits>
#include <string>
#include <string_view>
#include <vector>

namespace
{
    constexpr uint8 GLYPH_SLOT_COUNT = 6;
    constexpr uint8 EXTRA_GLYPH_REQUIRED_LEVEL = 70;
    constexpr uint8 EXTRA_GLYPH_SLOT_COUNT = 2;
    constexpr char const* EXTRA_GLYPH_ADDON_PREFIX = "XGLYPH";

    enum ExtraGlyphSlot : uint8
    {
        EXTRA_GLYPH_SLOT_MAJOR = 0,
        EXTRA_GLYPH_SLOT_MINOR = 1,
        EXTRA_GLYPH_SLOT_INVALID = 0xFF
    };

    struct GlyphUnlockConfig
    {
        uint8 Major1;
        uint8 Minor1;
        uint8 Major2;
        uint8 Minor2;
        uint8 Major3;
        uint8 Minor3;
        bool  RemoveDisabledGlyphAuras;
        uint8 ExtraGlyphRequiredItemQuality;
    };

    struct ExtraGlyphSpecState
    {
        std::array<uint32, EXTRA_GLYPH_SLOT_COUNT> Glyphs = {};
    };

    struct GlyphItemInfo
    {
        uint32 ItemEntry = 0;
        uint32 ApplySpellId = 0;
        uint32 GlyphId = 0;
        uint32 GlyphSpellId = 0;
        uint32 TypeFlags = 0;
    };

    GlyphUnlockConfig g_cfg;
    bool g_extraGlyphStorageAvailable = false;

    bool ParseUInt32(std::string_view text, uint32& value)
    {
        value = 0;

        if (text.empty())
            return false;

        for (char c : text)
            if (!std::isdigit(static_cast<unsigned char>(c)))
                return false;

        std::string buffer(text);

        errno = 0;
        char* end = nullptr;
        unsigned long parsed = std::strtoul(buffer.c_str(), &end, 10);

        if (errno == ERANGE || !end || *end != '\0' || parsed > std::numeric_limits<uint32>::max())
            return false;

        value = uint32(parsed);
        return true;
    }

    std::string ToLower(std::string_view text)
    {
        std::string out(text.begin(), text.end());
        for (char& c : out)
            c = char(std::tolower(static_cast<unsigned char>(c)));
        return out;
    }

    std::vector<std::string_view> SplitPipe(std::string_view text)
    {
        std::vector<std::string_view> fields;
        std::size_t start = 0;

        while (start <= text.size())
        {
            std::size_t end = text.find('|', start);
            if (end == std::string_view::npos)
            {
                fields.push_back(text.substr(start));
                break;
            }

            fields.push_back(text.substr(start, end - start));
            start = end + 1;
        }

        return fields;
    }

    std::string CleanAddonField(std::string text)
    {
        for (char& c : text)
            if (c == '|' || c == '\t' || c == '\r' || c == '\n')
                c = ' ';

        return text;
    }

    char const* ExtraGlyphSlotToken(ExtraGlyphSlot slot)
    {
        switch (slot)
        {
            case EXTRA_GLYPH_SLOT_MAJOR:
                return "MAJOR";
            case EXTRA_GLYPH_SLOT_MINOR:
                return "MINOR";
            default:
                return "UNKNOWN";
        }
    }

    char const* ItemQualityToken(uint8 quality)
    {
        switch (quality)
        {
            case ITEM_QUALITY_POOR:
                return "poor/gray";
            case ITEM_QUALITY_NORMAL:
                return "common/white";
            case ITEM_QUALITY_UNCOMMON:
                return "uncommon/green";
            case ITEM_QUALITY_RARE:
                return "rare/blue";
            case ITEM_QUALITY_EPIC:
                return "epic/purple";
            case ITEM_QUALITY_LEGENDARY:
                return "legendary/orange";
            case ITEM_QUALITY_ARTIFACT:
                return "artifact";
            case ITEM_QUALITY_HEIRLOOM:
                return "heirloom";
            default:
                return "invalid";
        }
    }

    ExtraGlyphSlot ParseExtraGlyphSlot(std::string_view token)
    {
        std::string key = ToLower(token);

        if (key == "major")
            return EXTRA_GLYPH_SLOT_MAJOR;

        if (key == "minor")
            return EXTRA_GLYPH_SLOT_MINOR;

        return EXTRA_GLYPH_SLOT_INVALID;
    }

    bool IsExtraGlyphEligible(Player const* player)
    {
        return player && player->GetLevel() >= EXTRA_GLYPH_REQUIRED_LEVEL;
    }

    uint32 GetGlyphsEnabledMaskForLevel(uint8 level)
    {
        uint32 mask = 0;

        if (level >= g_cfg.Major1) mask |= 0x01;
        if (level >= g_cfg.Minor1) mask |= 0x02;
        if (level >= g_cfg.Major2) mask |= 0x04;
        if (level >= g_cfg.Minor2) mask |= 0x08;
        if (level >= g_cfg.Major3) mask |= 0x10;
        if (level >= g_cfg.Minor3) mask |= 0x20;

        return mask;
    }

    uint32 GetGlyphsEnabledMaskForLevel_Export(uint8 level)
    {
        return GetGlyphsEnabledMaskForLevel(level);
    }

    void RemoveGlyphAuraAndTriggers(Player* player, uint32 spellId)
    {
        if (!player || !spellId)
            return;

        player->RemoveAurasDueToSpell(spellId);

        Unit::AuraMap& ownedAuras = player->GetOwnedAuras();
        for (Unit::AuraMap::iterator iter = ownedAuras.begin(); iter != ownedAuras.end();)
        {
            Aura* aura = iter->second;
            if (SpellInfo const* triggeredByAuraSpellInfo = aura->GetTriggeredByAuraSpellInfo())
            {
                if (triggeredByAuraSpellInfo->Id == spellId)
                {
                    player->RemoveOwnedAura(iter);
                    continue;
                }
            }

            ++iter;
        }
    }

    uint32 GetGlyphSpellId(uint32 glyphId)
    {
        if (GlyphPropertiesEntry const* glyph = sGlyphPropertiesStore.LookupEntry(glyphId))
            return glyph->SpellId;

        return 0;
    }

    SpellInfo const* GetGlyphSpellInfo(uint32 glyphId)
    {
        if (uint32 spellId = GetGlyphSpellId(glyphId))
            return sSpellMgr->GetSpellInfo(spellId);

        return nullptr;
    }

    bool IsNativeGlyphSpellActive(Player const* player, uint32 spellId)
    {
        if (!player || !spellId)
            return false;

        for (uint8 slot = 0; slot < GLYPH_SLOT_COUNT; ++slot)
            if (uint32 glyphId = player->GetGlyph(slot))
                if (GetGlyphSpellId(glyphId) == spellId)
                    return true;

        return false;
    }

    bool ExtraGlyphStateHasSpell(ExtraGlyphSpecState const& state, uint32 spellId, ExtraGlyphSlot ignoredSlot = EXTRA_GLYPH_SLOT_INVALID)
    {
        if (!spellId)
            return false;

        for (uint8 slot = 0; slot < EXTRA_GLYPH_SLOT_COUNT; ++slot)
        {
            if (slot == uint8(ignoredSlot))
                continue;

            if (GetGlyphSpellId(state.Glyphs[slot]) == spellId)
                return true;
        }

        return false;
    }

    void EnsureGlyphSlotsInitialized(Player* player)
    {
        if (!player)
            return;

        for (uint32 i = 0; i < sGlyphSlotStore.GetNumRows(); ++i)
        {
            if (GlyphSlotEntry const* gs = sGlyphSlotStore.LookupEntry(i))
            {
                if (gs->Order && gs->Order <= GLYPH_SLOT_COUNT)
                {
                    uint8 slotIndex = uint8(gs->Order - 1u);
                    if (player->GetGlyphSlot(slotIndex) != gs->Id)
                        player->SetGlyphSlot(slotIndex, gs->Id);
                }
            }
        }
    }

    bool GetExtraGlyphTypeFlags(ExtraGlyphSlot slot, uint32& typeFlags)
    {
        typeFlags = 0;
        uint32 wantedOrder = 0;

        switch (slot)
        {
            case EXTRA_GLYPH_SLOT_MAJOR:
                wantedOrder = 1;
                break;
            case EXTRA_GLYPH_SLOT_MINOR:
                wantedOrder = 2;
                break;
            default:
                return false;
        }

        for (uint32 i = 0; i < sGlyphSlotStore.GetNumRows(); ++i)
            if (GlyphSlotEntry const* glyphSlot = sGlyphSlotStore.LookupEntry(i))
                if (glyphSlot->Order == wantedOrder)
                {
                    typeFlags = glyphSlot->TypeFlags;
                    return true;
                }

        return false;
    }

    void RemoveAurasFromDisabledGlyphs(Player* player, uint32 enabledMask)
    {
        if (!player || !g_cfg.RemoveDisabledGlyphAuras)
            return;

        for (uint8 i = 0; i < GLYPH_SLOT_COUNT; ++i)
        {
            bool slotEnabled = (enabledMask & (1u << i)) != 0;
            if (slotEnabled)
                continue;

            if (uint32 glyphId = player->GetGlyph(i))
            {
                if (GlyphPropertiesEntry const* gp = sGlyphPropertiesStore.LookupEntry(glyphId))
                {
                    if (gp->SpellId)
                    {
                        RemoveGlyphAuraAndTriggers(player, gp->SpellId);
                        player->SendLearnPacket(gp->SpellId, false);
                    }
                }

                player->SetGlyph(i, 0, true);
            }
        }
    }

    void UpdateGlyphUnlocks(Player* player)
    {
        if (!player)
            return;

        EnsureGlyphSlotsInitialized(player);

        uint8 level = player->GetLevel();
        uint32 mask = GetGlyphsEnabledMaskForLevel(level);

        RemoveAurasFromDisabledGlyphs(player, mask);

        player->SetUInt32Value(PLAYER_GLYPHS_ENABLED, mask);

        LOG_DEBUG("entities.player", "mod_glyph_unlocks: Player {} level {} -> glyph mask 0x{:X}",
            player->GetGUID().ToString(), level, mask);
    }

    void SendExtraGlyphAddon(Player* player, std::string const& payload)
    {
        if (!player || !player->GetSession())
            return;

        std::string message = Acore::StringFormat("{}\t{}", EXTRA_GLYPH_ADDON_PREFIX, payload);

        WorldPacket packet;
        ChatHandler::BuildChatPacket(packet, CHAT_MSG_WHISPER, LANG_ADDON, player, player, message);
        player->GetSession()->SendPacket(&packet);
    }

    void SendExtraGlyphError(Player* player, std::string const& message)
    {
        SendExtraGlyphAddon(player, Acore::StringFormat("ERR|{}", CleanAddonField(message)));
    }

    void SendExtraGlyphOk(Player* player, std::string const& message)
    {
        SendExtraGlyphAddon(player, Acore::StringFormat("OK|{}", CleanAddonField(message)));
    }

    void SaveExtraGlyphSlot(ObjectGuid::LowType guid, uint8 spec, ExtraGlyphSlot slot, uint32 glyphId)
    {
        if (!g_extraGlyphStorageAvailable || slot == EXTRA_GLYPH_SLOT_INVALID)
            return;

        if (!glyphId)
        {
            CharacterDatabase.Execute("DELETE FROM `character_extra_glyphs` WHERE `guid` = {} AND `talentGroup` = {} AND `slot` = {}",
                uint32(guid), uint32(spec), uint32(slot));
            return;
        }

        CharacterDatabase.Execute("REPLACE INTO `character_extra_glyphs` (`guid`, `talentGroup`, `slot`, `glyph`) VALUES ({}, {}, {}, {})",
            uint32(guid), uint32(spec), uint32(slot), glyphId);
    }

    ExtraGlyphSpecState LoadExtraGlyphState(ObjectGuid::LowType guid, uint8 spec)
    {
        ExtraGlyphSpecState state;

        if (!g_extraGlyphStorageAvailable)
            return state;

        QueryResult result = CharacterDatabase.Query("SELECT `slot`, `glyph` FROM `character_extra_glyphs` WHERE `guid` = {} AND `talentGroup` = {}",
            uint32(guid), uint32(spec));

        if (!result)
            return state;

        do
        {
            Field* fields = result->Fetch();
            uint8 slot = fields[0].Get<uint8>();

            if (slot < EXTRA_GLYPH_SLOT_COUNT)
                state.Glyphs[slot] = fields[1].Get<uint32>();
        } while (result->NextRow());

        return state;
    }

    std::array<ExtraGlyphSpecState, MAX_TALENT_SPECS> LoadAllExtraGlyphStates(ObjectGuid::LowType guid)
    {
        std::array<ExtraGlyphSpecState, MAX_TALENT_SPECS> states = {};

        if (!g_extraGlyphStorageAvailable)
            return states;

        QueryResult result = CharacterDatabase.Query("SELECT `talentGroup`, `slot`, `glyph` FROM `character_extra_glyphs` WHERE `guid` = {}",
            uint32(guid));

        if (!result)
            return states;

        do
        {
            Field* fields = result->Fetch();
            uint8 spec = fields[0].Get<uint8>();
            uint8 slot = fields[1].Get<uint8>();

            if (spec < MAX_TALENT_SPECS && slot < EXTRA_GLYPH_SLOT_COUNT)
                states[spec].Glyphs[slot] = fields[2].Get<uint32>();
        } while (result->NextRow());

        return states;
    }

    std::string GetGlyphDisplayName(uint32 glyphId)
    {
        if (SpellInfo const* spellInfo = GetGlyphSpellInfo(glyphId))
            if (spellInfo->SpellName[DEFAULT_LOCALE] && *spellInfo->SpellName[DEFAULT_LOCALE])
                return CleanAddonField(spellInfo->SpellName[DEFAULT_LOCALE]);

        return "";
    }

    std::string BuildSlotPayloadValue(uint32 glyphId)
    {
        if (!glyphId)
            return "0|||0";

        uint32 spellId = GetGlyphSpellId(glyphId);
        return Acore::StringFormat("{}||{}|{}", spellId, GetGlyphDisplayName(glyphId), glyphId);
    }

    void SendExtraGlyphState(Player* player)
    {
        if (!player)
            return;

        if (!g_extraGlyphStorageAvailable)
        {
            SendExtraGlyphError(player, "Extra glyph storage is not installed. Run the characters DB update.");
            return;
        }

        if (!IsExtraGlyphEligible(player))
        {
            SendExtraGlyphAddon(player, "CLEAR|MAJOR");
            SendExtraGlyphAddon(player, "CLEAR|MINOR");
            return;
        }

        ExtraGlyphSpecState state = LoadExtraGlyphState(player->GetGUID().GetCounter(), player->GetActiveSpec());
        SendExtraGlyphAddon(player, Acore::StringFormat("FULL|{}|{}",
            BuildSlotPayloadValue(state.Glyphs[EXTRA_GLYPH_SLOT_MAJOR]),
            BuildSlotPayloadValue(state.Glyphs[EXTRA_GLYPH_SLOT_MINOR])));
    }

    void RemoveExtraGlyphSpellIfUnused(Player* player, uint32 spellId, ExtraGlyphSpecState const& activeState)
    {
        if (!player || !spellId)
            return;

        if (IsNativeGlyphSpellActive(player, spellId) || ExtraGlyphStateHasSpell(activeState, spellId))
            return;

        RemoveGlyphAuraAndTriggers(player, spellId);
        player->SendLearnPacket(spellId, false);
    }

    bool ApplyExtraGlyphAura(Player* player, uint32 glyphId)
    {
        if (!player || !glyphId)
            return false;

        SpellInfo const* spellInfo = GetGlyphSpellInfo(glyphId);
        if (!spellInfo)
            return false;

        player->SendLearnPacket(spellInfo->Id, true);

        if (!player->HasAura(spellInfo->Id))
        {
            SpellCastResult result = player->CastSpell(player, spellInfo->Id, TriggerCastFlags(TRIGGERED_FULL_MASK & ~(TRIGGERED_IGNORE_SHAPESHIFT | TRIGGERED_IGNORE_CASTER_AURASTATE)));
            if (result != SPELL_CAST_OK)
            {
                player->SendLearnPacket(spellInfo->Id, false);
                return false;
            }
        }

        return true;
    }

    void RefreshExtraGlyphAuras(Player* player, bool sendState)
    {
        if (!player || !g_extraGlyphStorageAvailable)
            return;

        ObjectGuid::LowType guid = player->GetGUID().GetCounter();
        uint8 activeSpec = player->GetActiveSpec();
        std::array<ExtraGlyphSpecState, MAX_TALENT_SPECS> allStates = LoadAllExtraGlyphStates(guid);
        ExtraGlyphSpecState& activeState = allStates[activeSpec];

        if (!IsExtraGlyphEligible(player))
        {
            for (ExtraGlyphSpecState const& state : allStates)
                for (uint32 glyphId : state.Glyphs)
                    RemoveExtraGlyphSpellIfUnused(player, GetGlyphSpellId(glyphId), ExtraGlyphSpecState());

            if (sendState)
                SendExtraGlyphState(player);

            return;
        }

        for (uint8 slot = 0; slot < EXTRA_GLYPH_SLOT_COUNT; ++slot)
        {
            uint32 glyphId = activeState.Glyphs[slot];
            if (!glyphId)
                continue;

            uint32 spellId = GetGlyphSpellId(glyphId);
            if (!spellId || !sSpellMgr->GetSpellInfo(spellId))
            {
                SaveExtraGlyphSlot(guid, activeSpec, ExtraGlyphSlot(slot), 0);
                activeState.Glyphs[slot] = 0;
                continue;
            }

            if (IsNativeGlyphSpellActive(player, spellId) || ExtraGlyphStateHasSpell(activeState, spellId, ExtraGlyphSlot(slot)))
            {
                SaveExtraGlyphSlot(guid, activeSpec, ExtraGlyphSlot(slot), 0);
                activeState.Glyphs[slot] = 0;
                RemoveExtraGlyphSpellIfUnused(player, spellId, activeState);
                SendExtraGlyphError(player, "Duplicate extra glyph removed; that glyph is already active.");
            }
        }

        for (ExtraGlyphSpecState const& state : allStates)
            for (uint32 glyphId : state.Glyphs)
            {
                uint32 spellId = GetGlyphSpellId(glyphId);
                if (!spellId)
                    continue;

                if (!ExtraGlyphStateHasSpell(activeState, spellId))
                    RemoveExtraGlyphSpellIfUnused(player, spellId, activeState);
            }

        for (uint32 glyphId : activeState.Glyphs)
        {
            if (!glyphId)
                continue;

            uint32 spellId = GetGlyphSpellId(glyphId);
            if (spellId && !IsNativeGlyphSpellActive(player, spellId))
                ApplyExtraGlyphAura(player, glyphId);
        }

        if (sendState)
            SendExtraGlyphState(player);
    }

    bool ExtractGlyphInfoFromItem(Item* item, GlyphItemInfo& info)
    {
        info = {};

        if (!item)
            return false;

        ItemTemplate const* proto = item->GetTemplate();
        if (!proto || proto->Class != ITEM_CLASS_GLYPH)
            return false;

        for (uint8 i = 0; i < MAX_ITEM_PROTO_SPELLS; ++i)
        {
            if (proto->Spells[i].SpellId <= 0)
                continue;

            SpellInfo const* spellInfo = sSpellMgr->GetSpellInfo(uint32(proto->Spells[i].SpellId));
            if (!spellInfo)
                continue;

            for (uint8 eff = 0; eff < MAX_SPELL_EFFECTS; ++eff)
            {
                if (spellInfo->Effects[eff].Effect != SPELL_EFFECT_APPLY_GLYPH)
                    continue;

                uint32 glyphId = uint32(spellInfo->Effects[eff].MiscValue);
                GlyphPropertiesEntry const* glyph = sGlyphPropertiesStore.LookupEntry(glyphId);
                SpellInfo const* glyphSpell = GetGlyphSpellInfo(glyphId);
                if (!glyph || !glyphSpell)
                    continue;

                info.ItemEntry = item->GetEntry();
                info.ApplySpellId = spellInfo->Id;
                info.GlyphId = glyphId;
                info.GlyphSpellId = glyph->SpellId;
                info.TypeFlags = glyph->TypeFlags;
                return true;
            }
        }

        return false;
    }

    bool GlyphItemMatchesRequest(GlyphItemInfo const& info, uint32 cursorId)
    {
        return cursorId == info.ItemEntry ||
            cursorId == info.ApplySpellId ||
            cursorId == info.GlyphId ||
            cursorId == info.GlyphSpellId;
    }

    Item* FindMatchingGlyphItem(Player* player, uint32 cursorId, GlyphItemInfo& info)
    {
        if (!player || !cursorId)
            return nullptr;

        if (Item* item = player->GetItemByEntry(cursorId))
            if (ExtractGlyphInfoFromItem(item, info))
                return item;

        for (uint8 slot = INVENTORY_SLOT_ITEM_START; slot < INVENTORY_SLOT_ITEM_END; ++slot)
        {
            if (Item* item = player->GetItemByPos(INVENTORY_SLOT_BAG_0, slot))
                if (ExtractGlyphInfoFromItem(item, info) && GlyphItemMatchesRequest(info, cursorId))
                    return item;
        }

        for (uint8 bagSlot = INVENTORY_SLOT_BAG_START; bagSlot < INVENTORY_SLOT_BAG_END; ++bagSlot)
        {
            Bag* bag = player->GetBagByPos(bagSlot);
            if (!bag)
                continue;

            for (uint32 slot = 0; slot < bag->GetBagSize(); ++slot)
                if (Item* item = bag->GetItemByPos(slot))
                    if (ExtractGlyphInfoFromItem(item, info) && GlyphItemMatchesRequest(info, cursorId))
                        return item;
        }

        return nullptr;
    }

    bool ValidateExtraGlyphRequest(Player* player, ExtraGlyphSlot slot, Item* item, GlyphItemInfo const& info, std::string& error)
    {
        if (!player)
        {
            error = "Invalid player.";
            return false;
        }

        if (!g_extraGlyphStorageAvailable)
        {
            error = "Extra glyph storage is not installed. Run the characters DB update.";
            return false;
        }

        if (!IsExtraGlyphEligible(player))
        {
            error = Acore::StringFormat("Extra glyph slots unlock at level {}.", uint32(EXTRA_GLYPH_REQUIRED_LEVEL));
            return false;
        }

        if (slot == EXTRA_GLYPH_SLOT_INVALID)
        {
            error = "Invalid extra glyph slot.";
            return false;
        }

        if (!item || !info.GlyphId || !info.GlyphSpellId)
        {
            error = "Use a glyph item first, then choose an extra glyph slot.";
            return false;
        }

        ItemTemplate const* proto = item->GetTemplate();
        if (!proto)
        {
            error = "Invalid glyph item.";
            return false;
        }

        if (proto->SubClass != player->getClass())
        {
            error = "That glyph is for another class.";
            return false;
        }

        if (g_cfg.ExtraGlyphRequiredItemQuality && proto->Quality < g_cfg.ExtraGlyphRequiredItemQuality)
        {
            error = Acore::StringFormat("Extra glyph slots require {} or better glyph items.", ItemQualityToken(g_cfg.ExtraGlyphRequiredItemQuality));
            return false;
        }

        InventoryResult itemUseResult = player->CanUseItem(item);
        if (itemUseResult != EQUIP_ERR_OK)
        {
            error = "You cannot use that glyph item.";
            return false;
        }

        if (player->IsInCombat())
        {
            error = "You cannot change extra glyphs in combat.";
            return false;
        }

        uint32 slotTypeFlags = 0;
        bool slotTypeFound = GetExtraGlyphTypeFlags(slot, slotTypeFlags);

        if (!slotTypeFound)
        {
            error = "Extra glyph slot type data is unavailable.";
            return false;
        }

        if (info.TypeFlags != slotTypeFlags)
        {
            error = Acore::StringFormat("That is not a {} glyph.", slot == EXTRA_GLYPH_SLOT_MAJOR ? "major" : "minor");
            return false;
        }

        ExtraGlyphSpecState state = LoadExtraGlyphState(player->GetGUID().GetCounter(), player->GetActiveSpec());

        if (IsNativeGlyphSpellActive(player, info.GlyphSpellId) || ExtraGlyphStateHasSpell(state, info.GlyphSpellId, slot) || player->HasAura(info.GlyphSpellId))
        {
            error = "That glyph is already active.";
            return false;
        }

        return true;
    }

    void HandleApplyExtraGlyph(Player* player, std::vector<std::string_view> const& fields)
    {
        if (!player)
            return;

        if (fields.size() < 4)
        {
            SendExtraGlyphError(player, "Invalid apply request.");
            return;
        }

        ExtraGlyphSlot slot = ParseExtraGlyphSlot(fields[1]);
        uint32 cursorId = 0;
        ParseUInt32(fields[3], cursorId);

        GlyphItemInfo glyphInfo;
        Item* glyphItem = FindMatchingGlyphItem(player, cursorId, glyphInfo);

        std::string error;
        if (!ValidateExtraGlyphRequest(player, slot, glyphItem, glyphInfo, error))
        {
            SendExtraGlyphError(player, error);
            return;
        }

        ObjectGuid::LowType guid = player->GetGUID().GetCounter();
        uint8 spec = player->GetActiveSpec();
        ExtraGlyphSpecState previousState = LoadExtraGlyphState(guid, spec);
        uint32 oldGlyphId = previousState.Glyphs[uint8(slot)];
        uint32 oldSpellId = GetGlyphSpellId(oldGlyphId);

        ExtraGlyphSpecState newState = previousState;
        newState.Glyphs[uint8(slot)] = glyphInfo.GlyphId;

        if (oldSpellId && oldSpellId != glyphInfo.GlyphSpellId)
            RemoveExtraGlyphSpellIfUnused(player, oldSpellId, newState);

        SaveExtraGlyphSlot(guid, spec, slot, glyphInfo.GlyphId);

        if (!ApplyExtraGlyphAura(player, glyphInfo.GlyphId))
        {
            SaveExtraGlyphSlot(guid, spec, slot, oldGlyphId);
            SendExtraGlyphError(player, "The glyph aura could not be applied.");
            RefreshExtraGlyphAuras(player, true);
            return;
        }

        uint32 consumeCount = 1;
        player->DestroyItemCount(glyphItem, consumeCount, true);

        SendExtraGlyphOk(player, Acore::StringFormat("{} extra glyph applied.", slot == EXTRA_GLYPH_SLOT_MAJOR ? "Major" : "Minor"));
        SendExtraGlyphState(player);
    }

    void HandleRemoveExtraGlyph(Player* player, std::vector<std::string_view> const& fields)
    {
        if (!player)
            return;

        if (fields.size() < 2)
        {
            SendExtraGlyphError(player, "Invalid remove request.");
            return;
        }

        if (!g_extraGlyphStorageAvailable)
        {
            SendExtraGlyphError(player, "Extra glyph storage is not installed. Run the characters DB update.");
            return;
        }

        if (!IsExtraGlyphEligible(player))
        {
            SendExtraGlyphError(player, Acore::StringFormat("Extra glyph slots unlock at level {}.", uint32(EXTRA_GLYPH_REQUIRED_LEVEL)));
            return;
        }

        ExtraGlyphSlot slot = ParseExtraGlyphSlot(fields[1]);
        if (slot == EXTRA_GLYPH_SLOT_INVALID)
        {
            SendExtraGlyphError(player, "Invalid extra glyph slot.");
            return;
        }

        ObjectGuid::LowType guid = player->GetGUID().GetCounter();
        uint8 spec = player->GetActiveSpec();
        ExtraGlyphSpecState state = LoadExtraGlyphState(guid, spec);
        uint32 oldGlyphId = state.Glyphs[uint8(slot)];

        if (!oldGlyphId)
        {
            SendExtraGlyphAddon(player, Acore::StringFormat("CLEAR|{}", ExtraGlyphSlotToken(slot)));
            SendExtraGlyphOk(player, "That extra glyph slot is already empty.");
            return;
        }

        state.Glyphs[uint8(slot)] = 0;
        SaveExtraGlyphSlot(guid, spec, slot, 0);
        RemoveExtraGlyphSpellIfUnused(player, GetGlyphSpellId(oldGlyphId), state);

        SendExtraGlyphAddon(player, Acore::StringFormat("CLEAR|{}", ExtraGlyphSlotToken(slot)));
        SendExtraGlyphOk(player, Acore::StringFormat("{} extra glyph removed.", slot == EXTRA_GLYPH_SLOT_MAJOR ? "Major" : "Minor"));
        SendExtraGlyphState(player);
    }

    bool HandleExtraGlyphAddonMessage(Player* player, uint32 type, uint32 language, std::string& msg, Player* receiver)
    {
        if (!player || !receiver || player != receiver || type != CHAT_MSG_WHISPER || language != LANG_ADDON)
            return true;

        constexpr std::string_view prefix = "XGLYPH\t";
        if (msg.size() < prefix.size() || msg.compare(0, prefix.size(), prefix) != 0)
            return true;

        std::string_view payload(msg.data() + prefix.size(), msg.size() - prefix.size());
        std::vector<std::string_view> fields = SplitPipe(payload);

        if (fields.empty())
            return false;

        std::string command = ToLower(fields[0]);

        if (command == "req")
        {
            RefreshExtraGlyphAuras(player, false);
            SendExtraGlyphState(player);
            return false;
        }

        if (command == "apply")
        {
            HandleApplyExtraGlyph(player, fields);
            return false;
        }

        if (command == "remove")
        {
            HandleRemoveExtraGlyph(player, fields);
            return false;
        }

        SendExtraGlyphError(player, "Unknown extra glyph request.");
        return false;
    }

    void CheckExtraGlyphStorage()
    {
        QueryResult result = CharacterDatabase.Query(
            "SELECT 1 FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'character_extra_glyphs' LIMIT 1");

        g_extraGlyphStorageAvailable = bool(result);

        if (!g_extraGlyphStorageAvailable)
            LOG_ERROR("server.loading", "mod_glyph_unlocks: character_extra_glyphs is missing. ExtraGlyphSlots addon requests will be rejected until the characters DB update is applied.");
    }

    void LoadGlyphConfig()
    {
        g_cfg.Major1 = uint8(sConfigMgr->GetOption<uint32>("Glyph.Unlock.Major1Level", 10));
        g_cfg.Minor1 = uint8(sConfigMgr->GetOption<uint32>("Glyph.Unlock.Minor1Level", 10));
        g_cfg.Major2 = uint8(sConfigMgr->GetOption<uint32>("Glyph.Unlock.Major2Level", 30));
        g_cfg.Minor2 = uint8(sConfigMgr->GetOption<uint32>("Glyph.Unlock.Minor2Level", 20));
        g_cfg.Major3 = uint8(sConfigMgr->GetOption<uint32>("Glyph.Unlock.Major3Level", 40));
        g_cfg.Minor3 = uint8(sConfigMgr->GetOption<uint32>("Glyph.Unlock.Minor3Level", 60));
        g_cfg.RemoveDisabledGlyphAuras = sConfigMgr->GetOption<bool>("Glyph.Unlock.RemoveDisabledGlyphAuras", true);
        uint32 extraGlyphRequiredItemQuality = sConfigMgr->GetOption<uint32>("Glyph.ExtraSlots.RequiredItemQuality", 0);
        if (extraGlyphRequiredItemQuality >= MAX_ITEM_QUALITY)
        {
            LOG_WARN("server.loading", "mod_glyph_unlocks: Glyph.ExtraSlots.RequiredItemQuality={} is invalid. Disabling the extra glyph item quality gate.",
                extraGlyphRequiredItemQuality);
            extraGlyphRequiredItemQuality = 0;
        }
        g_cfg.ExtraGlyphRequiredItemQuality = uint8(extraGlyphRequiredItemQuality);

        LOG_INFO("server.loading", "mod_glyph_unlocks: thresholds M1/Mn1/M2/Mn2/M3/Mn3 = {}/{}/{}/{}/{}/{}  (clean={}, extraQualityGate={})",
            uint32(g_cfg.Major1), uint32(g_cfg.Minor1), uint32(g_cfg.Major2),
            uint32(g_cfg.Minor2), uint32(g_cfg.Major3), uint32(g_cfg.Minor3),
            g_cfg.RemoveDisabledGlyphAuras ? "true" : "false",
            g_cfg.ExtraGlyphRequiredItemQuality ? ItemQualityToken(g_cfg.ExtraGlyphRequiredItemQuality) : "disabled");
    }
}

// A tiny export shim to let other units reuse the same function without headers.
extern "C" uint32 mod_glyph_unlocks_GetMaskForLevel(uint8 level)
{
    return GetGlyphsEnabledMaskForLevel_Export(level);
}

class mod_glyph_unlocks_WorldScript : public WorldScript
{
public:
    mod_glyph_unlocks_WorldScript() : WorldScript("mod_glyph_unlocks_WorldScript") {}

    void OnStartup() override
    {
        LoadGlyphConfig();
        CheckExtraGlyphStorage();
    }

    void OnAfterConfigLoad(bool /*reload*/) override
    {
        LoadGlyphConfig();
    }
};

class mod_glyph_unlocks_PlayerScript : public PlayerScript
{
public:
    mod_glyph_unlocks_PlayerScript() : PlayerScript("mod_glyph_unlocks_PlayerScript") {}

    void OnPlayerLogin(Player* player) override
    {
        UpdateGlyphUnlocks(player);
        RefreshExtraGlyphAuras(player, false);
    }

    void OnPlayerLevelChanged(Player* player, uint8 /*oldLevel*/) override
    {
        UpdateGlyphUnlocks(player);
        RefreshExtraGlyphAuras(player, true);
    }

    void OnPlayerAfterSpecSlotChanged(Player* player, uint8 /*newSlot*/) override
    {
        RefreshExtraGlyphAuras(player, true);
    }

    void OnPlayerDelete(ObjectGuid guid, uint32 /*accountId*/) override
    {
        if (!g_extraGlyphStorageAvailable)
            return;

        CharacterDatabase.Execute("DELETE FROM `character_extra_glyphs` WHERE `guid` = {}", uint32(guid.GetCounter()));
    }

    bool OnPlayerCanUseChat(Player* player, uint32 type, uint32 language, std::string& msg, Player* receiver) override
    {
        return HandleExtraGlyphAddonMessage(player, type, language, msg, receiver);
    }
};

void Addmod_glyph_unlocksScripts()
{
    new mod_glyph_unlocks_WorldScript();
    new mod_glyph_unlocks_PlayerScript();
}
