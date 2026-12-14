/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify it
 * under the terms of the GNU General Public License, version 2 or later.
 */

#include "Chat.h"
#include "Config.h"
#include "Creature.h"
#include "DatabaseEnv.h"
#include "GameObject.h"
#include "Item.h"
#include "ItemTemplate.h"
#include "Log.h"
#include "LootMgr.h"
#include "ObjectAccessor.h"
#include "ObjectMgr.h"
#include "Player.h"
#include "Random.h"
#include "ScriptMgr.h"
#include "SpellInfo.h"
#include "SpellMgr.h"
#include "SpellScript.h"
#include "World.h"
#include "WorldSession.h"
#include "botcommon.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <limits>
#include <map>
#include <set>

namespace
{
    constexpr char DiscoveryStateKey[] = "WorldDiscoveries.State";
    constexpr char DiscoveryLootStateKey[] = "WorldDiscoveries.LootState";
    enum DiscoveryItems : uint32
    {
        ITEM_HEARTHSPARK = 990420,
        ITEM_INKBLOT_TWIG = 990423
    };

    enum DiscoverySpells : uint32
    {
        SPELL_HEARTHSPARK = 903420,
        SPELL_INKBLOT_TWIG = 903423
    };
    using DiscoveryKey = uint32; // Persistent saved spawn GUID; the template entry is metadata.

    struct DiscoveryTemplate
    {
        uint32 MinXP;
        uint32 MaxXP;
    };

    // Loaded before sessions start; only read by map threads afterwards.
    std::map<uint32, DiscoveryTemplate> DiscoveryTemplates;
    std::atomic<float> DiscoveryXPMultiplier{ 1.0f };

    struct DiscoveryState : DataMap::Base
    {
        std::set<DiscoveryKey> Claimed;
        ObjectGuid PendingLoot;
        DiscoveryKey PendingKey = 0;
        uint32 PendingEntry = 0;
        uint32 PendingXP = 0;
        uint64 LootGeneration = 0;
        uint32 MoneyBeforeLoot = 0;
        bool PendingMoney = false;
    };

    struct DiscoveryLootState : DataMap::Base
    {
        std::set<ObjectGuid> Viewers;
        uint64 Generation = 1;
        bool HasClaim = false;
    };

    void ClearDiscoveryVisit(Player* player, ObjectGuid source, uint64 generation)
    {
        DiscoveryState* state = player->CustomData.Get<DiscoveryState>(DiscoveryStateKey);
        if (!state || state->PendingLoot != source || state->LootGeneration != generation)
            return;

        state->PendingLoot.Clear();
        state->PendingKey = 0;
        state->PendingEntry = 0;
        state->PendingXP = 0;
        state->PendingMoney = false;
        state->LootGeneration = 0;
    }

    void ResetReleasedDiscovery(GameObject* object)
    {
        DiscoveryLootState* lootState = object->CustomData.Get<DiscoveryLootState>(DiscoveryLootStateKey);
        if (!lootState || lootState->Viewers.empty() || !object->GetSpawnId()
            || !DiscoveryTemplates.contains(object->GetEntry()))
            return;

        ObjectGuid source = object->GetGUID();
        bool released = false;
        for (auto viewer = lootState->Viewers.begin(); viewer != lootState->Viewers.end();)
        {
            Player* player = ObjectAccessor::GetPlayer(*object, *viewer);
            if (player && player->GetLootGUID() == source)
            {
                ++viewer;
                continue;
            }

            released = true;
            if (!lootState->HasClaim)
            {
                // Merely looking must not allow a player to reroll the contents.
                if (player)
                    ClearDiscoveryVisit(player, source, lootState->Generation);
                viewer = lootState->Viewers.erase(viewer);
            }
            else
                ++viewer;
        }

        if (!released || !lootState->HasClaim)
            return;

        uint64 generation = lootState->Generation++;
        lootState->HasClaim = false;
        for (ObjectGuid viewer : lootState->Viewers)
        {
            if (Player* player = ObjectAccessor::GetPlayer(*object, viewer))
            {
                // Close other views before replacing their slot list. An eligible
                // player can reopen immediately; saved spawn claims stay intact.
                if (player->GetLootGUID() == source)
                {
                    player->SetLootGUID(ObjectGuid::Empty);
                    player->SendLootRelease(source);
                    player->RemoveUnitFlag(UNIT_FLAG_LOOTING);
                }
                ClearDiscoveryVisit(player, source, generation);
            }
        }
        lootState->Viewers.clear();

        // The next eligible open uses the normal FillLoot path and a fresh batch.
        // Keeping this saved object ready also preserves its persistent claim GUID.
        object->loot.clear();
        object->SetLootState(GO_READY);
        object->SetGoState(GO_STATE_READY);
        object->RemoveGameObjectFlag(GO_FLAG_IN_USE);
    }

    uint32 ContentValue(LootItem const& item)
    {
        ItemTemplate const* itemTemplate = sObjectMgr->GetItemTemplate(item.itemid);
        if (!itemTemplate)
            return 0;

        constexpr uint32 QualityValue[] = { 2, 3, 6, 10, 16, 24, 24, 24 };
        uint32 value = QualityValue[std::min<uint32>(itemTemplate->Quality, 7)];
        switch (itemTemplate->Class)
        {
            case ITEM_CLASS_CONTAINER:  value += 4; break;
            case ITEM_CLASS_WEAPON:     value += 4; break;
            case ITEM_CLASS_ARMOR:      value += 3; break;
            case ITEM_CLASS_CONSUMABLE: value += 2; break;
            case ITEM_CLASS_RECIPE:     value += 5; break;
            case ITEM_CLASS_TRADE_GOODS: value += 1; break;
            default: break;
        }

        // A stack is a useful find, but a pile of copper must not become an XP farm.
        return value + std::min(itemTemplate->RequiredLevel / 10, 6u)
            + std::min<uint32>(item.count > 0 ? item.count - 1 : 0, 3);
    }
}

class world_discoveries_world : public WorldScript
{
public:
    world_discoveries_world() : WorldScript("world_discoveries_world",
        { WORLDHOOK_ON_AFTER_CONFIG_LOAD, WORLDHOOK_ON_STARTUP }) { }

    void OnAfterConfigLoad(bool /*reload*/) override
    {
        float multiplier = sConfigMgr->GetOption<float>("WorldDiscoveries.XPMultiplier", 1.0f);
        if (!std::isfinite(multiplier) || multiplier < 0.0f)
        {
            LOG_ERROR("server.loading", "World Discoveries: invalid XP multiplier; using 1.0.");
            multiplier = 1.0f;
        }

        DiscoveryXPMultiplier.store(multiplier, std::memory_order_relaxed);
        LOG_INFO("server.loading", "World Discoveries: XP multiplier is {}.", multiplier);
    }

    void OnStartup() override
    {
        PreparedQueryResult result = WorldDatabase.Query(
            WorldDatabase.GetPreparedStatement(WORLD_SEL_WORLD_DISCOVERY_TEMPLATES));
        if (result)
        {
            do
            {
                Field* fields = result->Fetch();
                uint32 entry = fields[0].Get<uint32>();
                GameObjectTemplate const* objectTemplate = sObjectMgr->GetGameObjectTemplate(entry);
                uint32 minXP = fields[1].Get<uint32>();
                uint32 maxXP = fields[2].Get<uint32>();
                if (!objectTemplate || objectTemplate->type != GAMEOBJECT_TYPE_CHEST
                    || minXP == 0 || minXP > maxXP || maxXP > 100)
                {
                    LOG_ERROR("server.loading", "World Discoveries: invalid template {} ignored.", entry);
                    continue;
                }

                DiscoveryTemplates.emplace(entry, DiscoveryTemplate{ minXP, maxXP });
            } while (result->NextRow());
        }

        LOG_INFO("server.loading", "World Discoveries: registered {} lootable discovery templates.",
            DiscoveryTemplates.size());
    }
};

class world_discoveries_objects : public AllGameObjectScript
{
public:
    world_discoveries_objects() : AllGameObjectScript("world_discoveries_objects") { }

    void OnGameObjectLootStateChanged(GameObject* object, uint32 state, Unit* /*unit*/) override
    {
        // DoLootRelease clears the closing player's loot GUID before both states.
        // Run before the normal fully-looted despawn or partially-looted retention.
        if (state == GO_ACTIVATED || state == GO_JUST_DEACTIVATED)
            ResetReleasedDiscovery(object);
    }

    void OnGameObjectUpdate(GameObject* object, uint32 /*diff*/) override
    {
        // Also release abandoned windows after disconnects or out-of-range closes.
        ResetReleasedDiscovery(object);
    }
};

class world_discoveries_loot : public GlobalScript
{
public:
    world_discoveries_loot() : GlobalScript("world_discoveries_loot",
        { GLOBALHOOK_ON_ALLOWED_TO_LOOT_CONTAINER_CHECK, GLOBALHOOK_ON_ALLOWED_FOR_PLAYER_LOOT_CHECK }) { }

    bool OnAllowedToLootContainerCheck(Player const* player, ObjectGuid source) override
    {
        if (!IsConsumedDiscovery(player, source))
            return false;

        GameObject* object = ObjectAccessor::GetGameObject(*player, source);
        ChatHandler(player->GetSession()).PSendSysMessage("You have already looted this World Discovery: {}.",
            object->GetName());
        // This GlobalScript hook returns true to veto opening the container.
        return true;
    }

    bool OnAllowedForPlayerLootCheck(Player const* player, ObjectGuid source) override
    {
        return IsConsumedDiscovery(player, source);
    }

private:
    bool IsConsumedDiscovery(Player const* player, ObjectGuid source)
    {
        if (!source.IsGameObject())
            return false;

        GameObject* object = ObjectAccessor::GetGameObject(*player, source);
        if (!object || !object->GetSpawnId() || !DiscoveryTemplates.contains(object->GetEntry()))
            return false;

        DiscoveryState* state = player->CustomData.Get<DiscoveryState>(DiscoveryStateKey);
        if (!state)
            return true;

        DiscoveryKey key = object->GetSpawnId();
        if (!state->Claimed.contains(key))
            return false;

        // Finish the first window, but never reuse it for a respawned loot batch.
        DiscoveryLootState* lootState = object->CustomData.Get<DiscoveryLootState>(DiscoveryLootStateKey);
        return player->GetLootGUID() != source || state->PendingLoot != source || state->PendingKey != key
            || state->PendingEntry != object->GetEntry()
            || !lootState || state->LootGeneration != lootState->Generation;
    }
};

class world_discoveries_player : public PlayerScript
{
public:
    world_discoveries_player() : PlayerScript("world_discoveries_player",
        { PLAYERHOOK_ON_LOGIN, PLAYERHOOK_ON_BEFORE_SEND_LOOT, PLAYERHOOK_ON_LOOT_ITEM,
            PLAYERHOOK_ON_DELETE_FROM_DB, PLAYERHOOK_ON_BEFORE_LOOT_MONEY }) { }

    void OnPlayerLogin(Player* player) override
    {
        DiscoveryState* state = player->CustomData.GetDefault<DiscoveryState>(DiscoveryStateKey);
        CharacterDatabasePreparedStatement* statement = CharacterDatabase.GetPreparedStatement(
            CHAR_SEL_WORLD_DISCOVERY_CLAIMS);
        statement->SetData(0, player->GetGUID().GetCounter());
        // One indexed read at login prevents rewards racing an asynchronous claim load.
        if (PreparedQueryResult result = CharacterDatabase.Query(statement))
        {
            do
            {
                Field* fields = result->Fetch();
                state->Claimed.insert(fields[0].Get<uint32>());
            } while (result->NextRow());
        }
    }

    void OnPlayerBeforeSendLoot(Player* player, ObjectGuid lootGuid, Loot* loot) override
    {
        DiscoveryState* state = player->CustomData.Get<DiscoveryState>(DiscoveryStateKey);
        if (!state)
            return;

        state->PendingXP = 0;
        state->PendingLoot.Clear();
        state->PendingKey = 0;
        state->PendingEntry = 0;
        state->PendingMoney = false;
        state->LootGeneration = 0;
        if (!loot || !lootGuid.IsGameObject())
            return;

        GameObject* object = ObjectAccessor::GetGameObject(*player, lootGuid);
        if (!object || !object->GetSpawnId())
            return;

        auto discovery = DiscoveryTemplates.find(object->GetEntry());
        DiscoveryKey key = object->GetSpawnId();
        if (discovery == DiscoveryTemplates.end() || state->Claimed.contains(key))
            return;

        DiscoveryLootState* lootState = object->CustomData.GetDefault<DiscoveryLootState>(DiscoveryLootStateKey);
        lootState->Viewers.insert(player->GetGUID());
        uint32 value = 0;
        auto countContents = [&](std::vector<LootItem> const& contents)
        {
            for (LootItem const& item : contents)
                if (!item.is_looted && !item.is_blocked && item.AllowedForPlayer(player, lootGuid))
                    value += ContentValue(item);
        };
        countContents(loot->items);
        countContents(loot->quest_items);
        state->PendingLoot = lootGuid;
        state->PendingKey = key;
        state->PendingEntry = object->GetEntry();
        state->LootGeneration = lootState->Generation;
        state->PendingXP = value ? std::clamp(value, discovery->second.MinXP, discovery->second.MaxXP) : 0;
    }

    void OnPlayerLootItem(Player* player, Item* item, uint32 count, ObjectGuid lootGuid) override
    {
        DiscoveryState* state = player->CustomData.Get<DiscoveryState>(DiscoveryStateKey);
        if (!state || !item || !count)
            return;

        ClaimDiscovery(player, state, lootGuid);
    }

    void OnPlayerBeforeLootMoney(Player* player, Loot* loot) override
    {
        DiscoveryState* state = player->CustomData.Get<DiscoveryState>(DiscoveryStateKey);
        if (!state)
            return;

        state->PendingMoney = loot && loot->gold && player->GetLootGUID() == state->PendingLoot;
        state->MoneyBeforeLoot = player->GetMoney();
    }

    void OnPlayerDeleteFromDB(CharacterDatabaseTransaction transaction, uint32 guid) override
    {
        CharacterDatabasePreparedStatement* statement = CharacterDatabase.GetPreparedStatement(
            CHAR_DEL_WORLD_DISCOVERY_CLAIMS);
        statement->SetData(0, guid);
        transaction->Append(statement);
    }

    static void ClaimDiscovery(Player* player, DiscoveryState* state, ObjectGuid lootGuid)
    {
        if (state->PendingLoot != lootGuid || state->Claimed.contains(state->PendingKey))
            return;

        GameObject* object = ObjectAccessor::GetGameObject(*player, lootGuid);
        if (!object || object->GetSpawnId() != state->PendingKey || object->GetEntry() != state->PendingEntry)
            return;

        DiscoveryLootState* lootState = object->CustomData.Get<DiscoveryLootState>(DiscoveryLootStateKey);
        if (!lootState || state->LootGeneration != lootState->Generation)
            return;

        uint32 xp = 0;
        if (state->PendingXP && player->IsAlive() && !player->IsMaxLevel() && !player->IsBeingTeleportedFar()
            && !player->HasPlayerFlag(PLAYER_FLAGS_NO_XP_GAIN) && !player->HasPlayerFlag(PLAYER_FLAGS_NO_PLAY_TIME)
            && sScriptMgr->OnPlayerCanAreaExploreAndOutdoor(player))
        {
            double scaledXP = double(state->PendingXP) * sWorld->getRate(RATE_XP_EXPLORE)
                * DiscoveryXPMultiplier.load(std::memory_order_relaxed);
            xp = uint32(std::clamp(scaledXP, 0.0, double(std::numeric_limits<uint32>::max())));
            sScriptMgr->OnPlayerGiveXP(player, xp, nullptr, PlayerXPSource::XPSOURCE_EXPLORE);
            uint32 oldXP = player->GetUInt32Value(PLAYER_XP);
            uint8 oldLevel = player->GetLevel();
            if (xp)
                player->GiveXP(xp, nullptr);
            // A declined XP reward must still consume the successful loot visit.
            if (oldXP == player->GetUInt32Value(PLAYER_XP) && oldLevel == player->GetLevel())
                xp = 0;
        }

        state->Claimed.insert(state->PendingKey);
        lootState->HasClaim = true;
        CharacterDatabaseTransaction transaction = CharacterDatabase.BeginTransaction();
        CharacterDatabasePreparedStatement* statement = CharacterDatabase.GetPreparedStatement(
            CHAR_INS_WORLD_DISCOVERY_CLAIM);
        statement->SetData(0, player->GetGUID().GetCounter());
        statement->SetData(1, state->PendingKey);
        statement->SetData(2, state->PendingEntry);
        statement->SetData(3, xp);
        transaction->Append(statement);
        // Persist the loot claim even when the character cannot receive XP.
        player->SaveToDB(transaction, false, false);
        CharacterDatabase.CommitTransaction(transaction);
        state->PendingXP = 0;
        ChatHandler(player->GetSession()).PSendSysMessage("World Discovery: {}.", object->GetName());
    }
};

class world_discoveries_money : public LootScript
{
public:
    world_discoveries_money() : LootScript("world_discoveries_money", { LOOTHOOK_ON_LOOT_MONEY }) { }

    void OnLootMoney(Player* player, uint32 gold) override
    {
        DiscoveryState* state = player->CustomData.Get<DiscoveryState>(DiscoveryStateKey);
        if (!state || !state->PendingMoney)
            return;

        state->PendingMoney = false;
        if (gold && player->GetMoney() > state->MoneyBeforeLoot)
            world_discoveries_player::ClaimDiscovery(player, state, player->GetLootGUID());
    }
};

// Shoot is a magic-class spell and skips the core's melee/ranged weapon proc path.
class spell_world_discovery_wand_shot : public SpellScript
{
    PrepareSpellScript(spell_world_discovery_wand_shot);

    bool Validate(SpellInfo const* spellInfo) override
    {
        return spellInfo->DmgClass == SPELL_DAMAGE_CLASS_MAGIC
            && ValidateSpellInfo({ SPELL_HEARTHSPARK, SPELL_INKBLOT_TWIG });
    }

    void HandleAfterHit()
    {
        Unit* caster = GetCaster();
        Unit* target = GetHitUnit();
        if (!target || !target->IsAlive() || GetHitDamage() <= 0)
            return;

        Player* player = caster->ToPlayer();
        Creature* bot = caster->ToCreature();
        Item* item = player ? player->GetItemByPos(INVENTORY_SLOT_BAG_0, EQUIPMENT_SLOT_RANGED)
            : bot && bot->IsNPCBot() ? bot->GetBotEquips(BOT_SLOT_RANGED) : nullptr;
        if (!item || item->IsBroken()
            || (item->GetEntry() != ITEM_HEARTHSPARK && item->GetEntry() != ITEM_INKBLOT_TWIG))
            return;

        ItemTemplate const* itemTemplate = item->GetTemplate();
        if (player)
        {
            player->CastItemCombatSpell(target, RANGED_ATTACK, PROC_FLAG_TAKEN_DAMAGE,
                PROC_HIT_NORMAL, item, itemTemplate);
            return;
        }

        _Spell const& proc = itemTemplate->Spells[0];
        SpellInfo const* spellInfo = sSpellMgr->GetSpellInfo(proc.SpellId);
        if (!spellInfo)
            return;

        float chance = caster->GetPPMProcChance(caster->GetAttackTime(RANGED_ATTACK), proc.SpellPPMRate,
            spellInfo);
        if (roll_chance_f(chance))
            caster->CastSpell(target, spellInfo->Id,
                TriggerCastFlags(TRIGGERED_FULL_MASK & ~TRIGGERED_IGNORE_SPELL_AND_CATEGORY_CD), item);
    }

    void Register() override
    {
        AfterHit += SpellHitFn(spell_world_discovery_wand_shot::HandleAfterHit);
    }
};

void AddSC_world_discoveries()
{
    new world_discoveries_world();
    new world_discoveries_objects();
    new world_discoveries_loot();
    new world_discoveries_player();
    new world_discoveries_money();
    RegisterSpellScript(spell_world_discovery_wand_shot);
}
