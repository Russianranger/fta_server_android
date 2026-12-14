#include <algorithm>
#include <cmath>
#include <cstdint>
#include <ctime>
#include <string>
#include <unordered_map>

#include "Bag.h"
#include "CellImpl.h"
#include "Chat.h"
#include "CommandScript.h"
#include "Common.h"
#include "GameObject.h"
#include "GridNotifiers.h"
#include "Item.h"
#include "Log.h"
#include "Map.h"
#include "ObjectMgr.h"
#include "Player.h"
#include "Random.h"
#include "ScriptMgr.h"
#include "Spell.h"
#include "SpellInfo.h"
#include "SpellMgr.h"
#include "StringFormat.h"

using namespace Acore::ChatCommands;

namespace
{
    static uint32 constexpr PICK_LOCK_SPELL_ID = 502623;

    // Main tuning knobs.
    static uint8  constexpr CATCHES_TO_UNLOCK = 3;
    static uint8  constexpr MAX_STRIKES = 3;

    static int32 constexpr TRACK_VALUE_MAX = 1000;
    static int32 constexpr TARGET_MIN_CENTER = 150;
    static int32 constexpr TARGET_MAX_CENTER = 850;

    // Bigger = easier.
    static int32 constexpr BASE_TARGET_HALF_WIDTH = 96;

    // Each successful catch tightens the next zone a little.
    static int32 constexpr HALF_WIDTH_SHRINK_PER_CATCH = 10;
    static int32 constexpr MIN_TARGET_HALF_WIDTH = 68;

    // Soft grace band outside the real zone.
    static int32 constexpr GLANCE_EXTRA_WIDTH = 24;

    // Failure cooldown after a full loss.
    static uint32 constexpr FAILURE_LOCKOUT_SECONDS = 15;

    // Nearby chest lookup range.
    static float constexpr CHEST_SEARCH_RANGE = 6.0f;

    enum class GoblinLockTargetType : uint8
    {
        Item = 0,
        Chest = 1
    };

    struct GoblinLockSession
    {
        GoblinLockTargetType targetType = GoblinLockTargetType::Item;

        ObjectGuid itemGuid = ObjectGuid::Empty;
        uint8 serverBag = 0;
        uint8 serverSlot = 0;
        uint32 itemEntry = 0;

        ObjectGuid goGuid = ObjectGuid::Empty;
        uint32 goEntry = 0;
        uint32 goMapId = 0;
        uint32 goInstanceId = 0;

        uint32 lockId = 0;
        uint8 catchesDone = 0;
        uint8 catchesNeeded = CATCHES_TO_UNLOCK;
        uint8 strikes = 0;
        uint8 maxStrikes = MAX_STRIKES;
        int32 targetCenter = 500;
        int32 targetHalfWidth = BASE_TARGET_HALF_WIDTH;
    };

    static std::unordered_map<uint32, GoblinLockSession> s_sessions;
    static std::unordered_map<uint32, time_t> s_failureLockouts;

    static uint32 GetPlayerKey(Player const* player)
    {
        return player ? player->GetGUID().GetCounter() : 0;
    }

    static std::string GetQualityColorHex(uint32 quality)
    {
        switch (quality)
        {
        case ITEM_QUALITY_POOR:      return "ff9d9d9d";
        case ITEM_QUALITY_NORMAL:    return "ffffffff";
        case ITEM_QUALITY_UNCOMMON:  return "ff1eff00";
        case ITEM_QUALITY_RARE:      return "ff0070dd";
        case ITEM_QUALITY_EPIC:      return "ffa335ee";
        case ITEM_QUALITY_LEGENDARY: return "ffff8000";
        case ITEM_QUALITY_ARTIFACT:  return "ffe6cc80";
        case ITEM_QUALITY_HEIRLOOM:  return "ffe6cc80";
        default:                     return "ffffffff";
        }
    }

    static std::string GetTargetTypeToken(GoblinLockTargetType type)
    {
        return type == GoblinLockTargetType::Chest ? "CHEST" : "ITEM";
    }

    static std::string BuildClientItemLink(Player* player, ItemTemplate const* proto)
    {
        if (!proto)
            return "|cffffffff[Unknown Item]|r";

        uint32 linkLevel = player ? player->GetLevel() : 80;
        return Acore::StringFormat(
            "|c{}|Hitem:{}:0:0:0:0:0:0:{}|h[{}]|h|r",
            GetQualityColorHex(proto->Quality),
            proto->ItemId,
            linkLevel,
            proto->Name1
        );
    }

    static uint32 GetGameObjectLockId(GameObject const* go)
    {
        if (!go)
            return 0;

        GameObjectTemplate const* info = go->GetGOInfo();
        if (!info || info->type != GAMEOBJECT_TYPE_CHEST)
            return 0;

        return info->chest.lockId;
    }

    static std::string BuildClientChestLabel(GameObject const* go)
    {
        if (!go || !go->GetGOInfo() || !go->GetGOInfo()->name[0])
            return "|cffffd100[Locked Chest]|r";

        return Acore::StringFormat("|cffffd100[{}]|r", go->GetGOInfo()->name);
    }

    static void SendProtocolLine(ChatHandler* handler, std::string const& payload)
    {
        if (!handler || !handler->GetSession())
            return;

        handler->SendSysMessage(payload);
    }

    static void ClearSession(Player* player)
    {
        s_sessions.erase(GetPlayerKey(player));
    }

    static void SetFailureLockout(Player* player)
    {
        if (!player)
            return;

        s_failureLockouts[GetPlayerKey(player)] = time(nullptr) + FAILURE_LOCKOUT_SECONDS;
    }

    static bool GetRemainingFailureLockout(Player* player, uint32& remainingSeconds)
    {
        remainingSeconds = 0;

        if (!player)
            return false;

        auto itr = s_failureLockouts.find(GetPlayerKey(player));
        if (itr == s_failureLockouts.end())
            return false;

        time_t now = time(nullptr);
        if (itr->second <= now)
        {
            s_failureLockouts.erase(itr);
            return false;
        }

        remainingSeconds = uint32(itr->second - now);
        if (remainingSeconds == 0)
            remainingSeconds = 1;

        return true;
    }

    static bool ResolveClientBagSlot(Player* player, uint32 clientBag, uint32 clientSlot, uint8& serverBag, uint8& serverSlot)
    {
        if (!player)
            return false;

        if (clientBag == 0)
        {
            uint32 backpackSlots = (INVENTORY_SLOT_ITEM_END - INVENTORY_SLOT_ITEM_START);
            if (clientSlot < 1 || clientSlot > backpackSlots)
                return false;

            serverBag = INVENTORY_SLOT_BAG_0;
            serverSlot = uint8(INVENTORY_SLOT_ITEM_START + (clientSlot - 1));
            return true;
        }

        if (clientBag >= 1 && clientBag <= 4)
        {
            uint8 bagPos = uint8(INVENTORY_SLOT_BAG_START + (clientBag - 1));
            Bag* bag = player->GetBagByPos(bagPos);
            if (!bag)
                return false;

            if (clientSlot < 1 || clientSlot > bag->GetBagSize())
                return false;

            serverBag = bagPos;
            serverSlot = uint8(clientSlot - 1);
            return true;
        }

        return false;
    }

    static Item* FindPlayerItemByLuaBagSlot(Player* player, uint32 luaBag, uint32 luaSlot, uint8& serverBag, uint8& serverSlot)
    {
        if (!ResolveClientBagSlot(player, luaBag, luaSlot, serverBag, serverSlot))
            return nullptr;

        return player->GetItemByPos(serverBag, serverSlot);
    }

    static Item* ResolveSessionItem(Player* player, GoblinLockSession const& session)
    {
        if (!player || session.itemGuid.IsEmpty())
            return nullptr;

        Item* item = player->GetItemByPos(session.serverBag, session.serverSlot);
        if (!item)
            return nullptr;

        if (item->GetGUID() != session.itemGuid)
            return nullptr;

        if (item->GetEntry() != session.itemEntry)
            return nullptr;

        return item;
    }

    class NearestLockedChestInRangeCheck
    {
    public:
        NearestLockedChestInRangeCheck(Player* player, float range)
            : _player(player), _range(range)
        {
        }

        bool operator()(GameObject* go)
        {
            if (!_player || !go)
                return false;

            if (!go->IsInWorld() || !go->isSpawned() || go->GetGoState() != GO_STATE_READY)
                return false;

            if (!_player->IsWithinDistInMap(go, _range))
                return false;

            GameObjectTemplate const* info = go->GetGOInfo();
            if (!info || info->type != GAMEOBJECT_TYPE_CHEST || info->chest.lockId == 0)
                return false;

            _range = _player->GetExactDist(go);
            return true;
        }

    private:
        Player* _player = nullptr;
        float _range = CHEST_SEARCH_RANGE;
    };

    static GameObject* FindNearestLockedChest(Player* player, float range)
    {
        if (!player)
            return nullptr;

        GameObject* go = nullptr;
        NearestLockedChestInRangeCheck check(player, range);
        Acore::GameObjectLastSearcher<NearestLockedChestInRangeCheck> searcher(player, go, check);
        Cell::VisitObjects(player, searcher, range);
        return go;
    }

    static GameObject* ResolveSessionChest(Player* player, GoblinLockSession const& session)
    {
        if (!player || session.goGuid.IsEmpty())
            return nullptr;

        if (player->GetMapId() != session.goMapId || player->GetInstanceId() != session.goInstanceId)
            return nullptr;

        Map* map = player->GetMap();
        if (!map)
            return nullptr;

        GameObject* go = map->GetGameObject(session.goGuid);
        if (!go)
            return nullptr;

        if (go->GetEntry() != session.goEntry)
            return nullptr;

        if (!go->IsInWorld() || !go->isSpawned())
            return nullptr;

        return go;
    }

    static int32 ComputeHalfWidth(uint8 catchesDone)
    {
        int32 width = BASE_TARGET_HALF_WIDTH - (int32(catchesDone) * HALF_WIDTH_SHRINK_PER_CATCH);
        if (width < MIN_TARGET_HALF_WIDTH)
            width = MIN_TARGET_HALF_WIDTH;
        return width;
    }

    static int32 RollTargetCenter(int32 halfWidth)
    {
        int32 minCenter = TARGET_MIN_CENTER + halfWidth;
        int32 maxCenter = TARGET_MAX_CENTER - halfWidth;

        if (maxCenter <= minCenter)
            return (TARGET_MIN_CENTER + TARGET_MAX_CENTER) / 2;

        return int32(urand(uint32(minCenter), uint32(maxCenter)));
    }

    static void RollNextTarget(GoblinLockSession& session)
    {
        session.targetHalfWidth = ComputeHalfWidth(session.catchesDone);
        session.targetCenter = RollTargetCenter(session.targetHalfWidth);
    }

    static SpellCastResult CheckLockpickCast(Player* player, Item* item, GameObject* go)
    {
        if (!player || (!item && !go))
            return SPELL_FAILED_BAD_TARGETS;

        SpellInfo const* spellInfo = sSpellMgr->GetSpellInfo(PICK_LOCK_SPELL_ID);
        if (!spellInfo)
        {
            LOG_ERROR("scripts", "GoblinGambitLockpick: spell {} was not found.", PICK_LOCK_SPELL_ID);
            return SPELL_FAILED_SPELL_UNAVAILABLE;
        }

        Spell* spell = new Spell(player, spellInfo, TRIGGERED_NONE, ObjectGuid::Empty);

        if (item)
        {
            spell->m_targets.SetItemTarget(item);
        }
        else
        {
            spell->m_targets.SetGOTarget(go);
        }

        SpellCastResult result = spell->CheckCast(false);
        spell->finish(false);
        delete spell;

        return result;
    }

    static std::string GetCheckCastErrorText(SpellCastResult result)
    {
        switch (result)
        {
        case SPELL_FAILED_LOW_CASTLEVEL:
            return "Your lockpicking skill is too low.";
        case SPELL_FAILED_BAD_TARGETS:
            return "That lock can no longer be picked.";
        case SPELL_FAILED_TRY_AGAIN:
            return "That lock is not ready yet.";
        case SPELL_FAILED_OUT_OF_RANGE:
            return "Move closer to the lock.";
        case SPELL_FAILED_NOT_HERE:
            return "You are no longer in position to pick that lock.";
        case SPELL_FAILED_SPELL_UNAVAILABLE:
            return "The lockpick spell is missing on the server.";
        default:
            return "The core refused to start lockpicking on that target.";
        }
    }

    static bool UnlockItemWithCoreSpell(Player* player, Item* item)
    {
        if (!player || !item)
            return false;

        SpellInfo const* spellInfo = sSpellMgr->GetSpellInfo(PICK_LOCK_SPELL_ID);
        if (!spellInfo)
            return false;

        SpellCastTargets targets;
        targets.SetItemTarget(item);

        SpellCastResult result = player->CastSpell(targets, spellInfo, nullptr, TRIGGERED_FULL_MASK);
        return result == SPELL_CAST_OK;
    }

    static bool UnlockChestWithCoreSpell(Player* player, GameObject* go)
    {
        if (!player || !go)
            return false;

        SpellCastResult result = player->CastSpell(go, PICK_LOCK_SPELL_ID, false);
        return result == SPELL_CAST_OK;
    }

    static void SendReady(ChatHandler* handler, GoblinLockSession const& session, std::string const& displayText)
    {
        SendProtocolLine(handler, Acore::StringFormat(
            "GGLOCK_READY {} {} {} {} {} {} {} {}",
            GetTargetTypeToken(session.targetType),
            uint32(session.catchesNeeded),
            uint32(session.catchesDone),
            uint32(session.strikes),
            uint32(session.maxStrikes),
            uint32(session.targetCenter),
            uint32(session.targetHalfWidth),
            displayText));
    }

    static void SendUpdate(ChatHandler* handler, GoblinLockSession const& session, char const* resultToken, std::string const& displayText)
    {
        SendProtocolLine(handler, Acore::StringFormat(
            "GGLOCK_UPDATE {} {} {} {} {} {} {} {} {}",
            GetTargetTypeToken(session.targetType),
            uint32(session.catchesNeeded),
            uint32(session.catchesDone),
            uint32(session.strikes),
            uint32(session.maxStrikes),
            uint32(session.targetCenter),
            uint32(session.targetHalfWidth),
            resultToken,
            displayText));
    }

    static void SendSuccess(ChatHandler* handler, GoblinLockTargetType type, std::string const& displayText)
    {
        SendProtocolLine(handler, Acore::StringFormat(
            "GGLOCK_SUCCESS {} {}",
            GetTargetTypeToken(type),
            displayText));
    }
}

class goblin_gambit_lockpick_playerscript : public PlayerScript
{
public:
    goblin_gambit_lockpick_playerscript() : PlayerScript("goblin_gambit_lockpick_playerscript") {}

    void OnPlayerLogout(Player* player) override
    {
        ClearSession(player);
    }
};

class goblin_gambit_lockpick_commandscript : public CommandScript
{
public:
    goblin_gambit_lockpick_commandscript() : CommandScript("goblin_gambit_lockpick_commandscript") {}

    ChatCommandTable GetCommands() const override
    {
        static ChatCommandTable ggLockCommandTable =
        {
            { "inspect",       HandleInspectCommand,       SEC_PLAYER, Console::No },
            { "inspectnearby", HandleInspectNearbyCommand, SEC_PLAYER, Console::No },
            { "catch",         HandleCatchCommand,         SEC_PLAYER, Console::No },
            { "cancel",        HandleCancelCommand,        SEC_PLAYER, Console::No },
        };

        static ChatCommandTable commandTable =
        {
            { "gglock", ggLockCommandTable }
        };

        return commandTable;
    }

    static bool HandleInspectCommand(ChatHandler* handler, uint32 bag, uint32 slot)
    {
        Player* player = handler ? handler->GetSession()->GetPlayer() : nullptr;
        if (!player)
            return false;

        uint32 remainingLockout = 0;
        if (GetRemainingFailureLockout(player, remainingLockout))
        {
            SendProtocolLine(handler, Acore::StringFormat("GGLOCK_COOLDOWN {}", remainingLockout));
            return false;
        }

        uint8 serverBag = 0;
        uint8 serverSlot = 0;
        Item* item = FindPlayerItemByLuaBagSlot(player, bag, slot, serverBag, serverSlot);
        if (!item)
        {
            SendProtocolLine(handler, "GGLOCK_ERROR That item was not found.");
            return false;
        }

        ItemTemplate const* proto = item->GetTemplate();
        if (!proto)
        {
            SendProtocolLine(handler, "GGLOCK_ERROR That item template is missing.");
            return false;
        }

        if (proto->LockID == 0)
        {
            SendProtocolLine(handler, "GGLOCK_ERROR That item is not locked.");
            return false;
        }

        SpellCastResult precheck = CheckLockpickCast(player, item, nullptr);
        if (precheck != SPELL_CAST_OK)
        {
            SendProtocolLine(handler, Acore::StringFormat("GGLOCK_ERROR {}", GetCheckCastErrorText(precheck)));
            return false;
        }

        GoblinLockSession session;
        session.targetType = GoblinLockTargetType::Item;
        session.itemGuid = item->GetGUID();
        session.serverBag = serverBag;
        session.serverSlot = serverSlot;
        session.itemEntry = item->GetEntry();
        session.lockId = proto->LockID;
        session.catchesDone = 0;
        session.catchesNeeded = CATCHES_TO_UNLOCK;
        session.strikes = 0;
        session.maxStrikes = MAX_STRIKES;
        RollNextTarget(session);

        s_sessions[GetPlayerKey(player)] = session;
        SendReady(handler, session, BuildClientItemLink(player, proto));
        return true;
    }

    static bool HandleInspectNearbyCommand(ChatHandler* handler)
    {
        Player* player = handler ? handler->GetSession()->GetPlayer() : nullptr;
        if (!player)
            return false;

        uint32 remainingLockout = 0;
        if (GetRemainingFailureLockout(player, remainingLockout))
        {
            SendProtocolLine(handler, Acore::StringFormat("GGLOCK_COOLDOWN {}", remainingLockout));
            return false;
        }

        GameObject* go = FindNearestLockedChest(player, CHEST_SEARCH_RANGE);
        if (!go)
        {
            SendProtocolLine(handler, "GGLOCK_ERROR No locked chest was found nearby.");
            return false;
        }

        uint32 lockId = GetGameObjectLockId(go);
        if (lockId == 0)
        {
            SendProtocolLine(handler, "GGLOCK_ERROR That chest is not locked.");
            return false;
        }

        SpellCastResult precheck = CheckLockpickCast(player, nullptr, go);
        if (precheck != SPELL_CAST_OK)
        {
            SendProtocolLine(handler, Acore::StringFormat("GGLOCK_ERROR {}", GetCheckCastErrorText(precheck)));
            return false;
        }

        GoblinLockSession session;
        session.targetType = GoblinLockTargetType::Chest;
        session.goGuid = go->GetGUID();
        session.goEntry = go->GetEntry();
        session.goMapId = player->GetMapId();
        session.goInstanceId = player->GetInstanceId();
        session.lockId = lockId;
        session.catchesDone = 0;
        session.catchesNeeded = CATCHES_TO_UNLOCK;
        session.strikes = 0;
        session.maxStrikes = MAX_STRIKES;
        RollNextTarget(session);

        s_sessions[GetPlayerKey(player)] = session;
        SendReady(handler, session, BuildClientChestLabel(go));
        return true;
    }

    static bool HandleCatchCommand(ChatHandler* handler, int32 pos)
    {
        Player* player = handler ? handler->GetSession()->GetPlayer() : nullptr;
        if (!player)
            return false;

        auto itr = s_sessions.find(GetPlayerKey(player));
        if (itr == s_sessions.end())
        {
            uint32 remainingLockout = 0;
            if (GetRemainingFailureLockout(player, remainingLockout))
            {
                SendProtocolLine(handler, Acore::StringFormat("GGLOCK_COOLDOWN {}", remainingLockout));
            }
            else
            {
                SendProtocolLine(handler, "GGLOCK_ERROR No active lock is loaded.");
            }

            return false;
        }

        GoblinLockSession& session = itr->second;

        Item* item = nullptr;
        GameObject* chest = nullptr;
        ItemTemplate const* proto = nullptr;
        std::string displayText;

        if (session.targetType == GoblinLockTargetType::Item)
        {
            item = ResolveSessionItem(player, session);
            if (!item)
            {
                s_sessions.erase(itr);
                SendProtocolLine(handler, "GGLOCK_ERROR The item moved or no longer exists.");
                return false;
            }

            proto = item->GetTemplate();
            if (!proto || proto->LockID == 0)
            {
                s_sessions.erase(itr);
                SendProtocolLine(handler, "GGLOCK_ERROR That item is no longer locked.");
                return false;
            }

            displayText = BuildClientItemLink(player, proto);
        }
        else
        {
            chest = ResolveSessionChest(player, session);
            if (!chest)
            {
                s_sessions.erase(itr);
                SendProtocolLine(handler, "GGLOCK_ERROR That chest is no longer available.");
                return false;
            }

            if (!player->IsWithinDistInMap(chest, CHEST_SEARCH_RANGE + 1.0f))
            {
                s_sessions.erase(itr);
                SendProtocolLine(handler, "GGLOCK_ERROR Move back within range of the chest.");
                return false;
            }

            displayText = BuildClientChestLabel(chest);
        }

        pos = std::max<int32>(0, std::min<int32>(TRACK_VALUE_MAX, pos));
        int32 diff = std::abs(pos - session.targetCenter);

        if (diff <= session.targetHalfWidth)
        {
            ++session.catchesDone;

            if (session.catchesDone >= session.catchesNeeded)
            {
                SpellCastResult precheck = CheckLockpickCast(player, item, chest);
                if (precheck != SPELL_CAST_OK)
                {
                    SendProtocolLine(handler, Acore::StringFormat("GGLOCK_ERROR {}", GetCheckCastErrorText(precheck)));
                    s_sessions.erase(itr);
                    return false;
                }

                bool unlocked = item ? UnlockItemWithCoreSpell(player, item) : UnlockChestWithCoreSpell(player, chest);
                if (unlocked)
                {
                    SendSuccess(handler, session.targetType, displayText);
                    s_sessions.erase(itr);
                    return true;
                }

                SendProtocolLine(handler, item ? "GGLOCK_ERROR The core refused to unlock that item." : "GGLOCK_ERROR The core refused to unlock that chest.");
                s_sessions.erase(itr);
                return false;
            }

            RollNextTarget(session);
            SendUpdate(handler, session, "SNAG", displayText);
            return true;
        }

        bool isGlance = (diff <= (session.targetHalfWidth + GLANCE_EXTRA_WIDTH));
        ++session.strikes;

        if (session.strikes >= session.maxStrikes)
        {
            SetFailureLockout(player);
            s_sessions.erase(itr);

            uint32 remainingLockout = 0;
            GetRemainingFailureLockout(player, remainingLockout);
            SendProtocolLine(handler, Acore::StringFormat("GGLOCK_COOLDOWN {}", remainingLockout));
            return true;
        }

        RollNextTarget(session);
        SendUpdate(handler, session, isGlance ? "GLANCE" : "MISS", displayText);
        return true;
    }

    static bool HandleCancelCommand(ChatHandler* handler)
    {
        Player* player = handler ? handler->GetSession()->GetPlayer() : nullptr;
        if (!player)
            return false;

        ClearSession(player);
        SendProtocolLine(handler, "GGLOCK_ERROR Lock session cleared.");
        return true;
    }
};

void AddSC_lockpick_game()
{
    new goblin_gambit_lockpick_commandscript();
    new goblin_gambit_lockpick_playerscript();
}
