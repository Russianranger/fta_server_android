// Adapted from manatactical/wxl-loot-beam (fd75b76), GPL-3.0-or-later.
// Creature-only hint: 0 none, 1..8 item quality+1, 9 money. Never write player padding.
#include "Config.h"
#include "Creature.h"
#include "GameTime.h"
#include "Group.h"
#include "ItemTemplate.h"
#include "Log.h"
#include "LootMgr.h"
#include "ObjectMgr.h"
#include "Player.h"
#include "ScriptMgr.h"
#include "UpdateFieldFlags.h"

#include <algorithm>
#include <atomic>

namespace
{
    std::atomic<bool> Enabled{true};

    bool EligibleCreature(Creature const* creature)
    {
        return creature && !creature->IsAlive() && !creature->IsNPCBotOrPet() && !creature->IsPet();
    }

    uint32 ViewerHint(Creature const* creature, Player* viewer)
    {
        if (!Enabled.load(std::memory_order_relaxed) || !EligibleCreature(creature) || !viewer ||
            !viewer->isAllowedToLoot(creature))
            return 0;

        Loot const& loot = creature->loot;
        int best = -1;
        auto consider = [&](LootItem const& item)
        {
            if (item.is_looted || !item.count || !item.itemid ||
                (item.rollWinnerGUID && item.rollWinnerGUID != viewer->GetGUID()) ||
                !item.AllowedForPlayer(viewer, loot.sourceWorldObjectGUID))
                return;
            if (ItemTemplate const* itemTemplate = sObjectMgr->GetItemTemplate(item.itemid))
                best = std::max(best, static_cast<int>(std::min<uint32>(itemTemplate->Quality, ITEM_QUALITY_HEIRLOOM)));
        };

        Group const* group = viewer->GetGroup();
        bool const master = group && group->GetLootMethod() == MASTER_LOOT &&
            group->GetMasterLooterGuid() == viewer->GetGUID();
        for (LootItem const& item : loot.items)
        {
            if (item.freeforall || (!item.conditions.empty() && !master))
                continue;
            if (group && group->GetLootMethod() != FREE_FOR_ALL && !item.is_blocked &&
                !item.rollWinnerGUID && loot.roundRobinPlayer &&
                loot.roundRobinPlayer != viewer->GetGUID() &&
                (group->GetLootMethod() == ROUND_ROBIN || item.is_underthreshold))
                continue;
            consider(item);
        }

        auto considerPersonal = [&](QuestItemMap const& map, LootItemList const& items)
        {
            auto const found = map.find(viewer->GetGUID());
            if (found == map.end() || !found->second)
                return;
            for (QuestItem const& personal : *found->second)
                if (!personal.is_looted && personal.index < items.size())
                    consider(items[personal.index]);
        };
        considerPersonal(loot.GetPlayerQuestItems(), loot.quest_items);
        considerPersonal(loot.GetPlayerFFAItems(), loot.items);
        considerPersonal(loot.GetPlayerNonQuestNonFFAConditionalItems(), loot.items);
        return best >= 0 ? static_cast<uint32>(best + 1) : (loot.gold ? 9u : 0u);
    }

    void Refresh(Unit* unit)
    {
        Creature* creature = unit ? unit->ToCreature() : nullptr;
        if (!creature)
            return;
        uint32 revision = 0;
        if (Enabled.load(std::memory_order_relaxed) && EligibleCreature(creature) && !creature->loot.isLooted())
        {
            // A one-second revision also refreshes eligibility after quest/group/inventory changes.
            // The actual wire value is replaced per viewer in OnPatchValuesUpdate, including cached packets.
            revision = static_cast<uint32>(GameTime::GetGameTime().count()) | 0x80000000u;
        }
        if (creature->GetUInt32Value(UNIT_FIELD_PADDING) == revision)
            return;

        creature->SetUInt32Value(UNIT_FIELD_PADDING, revision);
        // The client gates beams on this per-viewer flag, not on the colour hint alone.
        // Refresh it together with the hint after personal quest loot, group changes or roll awards.
        creature->ForceValuesUpdateAtIndex(UNIT_DYNAMIC_FLAGS);
    }
}

class LootBeamUnitScript : public UnitScript
{
public:
    LootBeamUnitScript() : UnitScript("LootBeamUnitScript", true,
        {UNITHOOK_ON_UNIT_DEATH, UNITHOOK_ON_UNIT_UPDATE, UNITHOOK_SHOULD_TRACK_VALUES_UPDATE_POS_BY_INDEX,
        UNITHOOK_ON_PATCH_VALUES_UPDATE}) { }

    void OnUnitDeath(Unit* unit, Unit* /*killer*/) override
    {
        Refresh(unit);
    }

    void OnUnitUpdate(Unit* unit, uint32 /*diff*/) override
    {
        Refresh(unit);
    }

    bool ShouldTrackValuesUpdatePosByIndex(Unit const* unit, uint8 /*updateType*/, uint16 index) override
    {
        return index == UNIT_FIELD_PADDING && unit && unit->IsCreature();
    }

    void OnPatchValuesUpdate(Unit const* unit, ByteBuffer& buffer, BuildValuesCachePosPointers& positions,
        Player* target) override
    {
        auto const position = positions.other.find(UNIT_FIELD_PADDING);
        if (position == positions.other.end() || !unit || !unit->IsCreature())
            return;
        buffer.put<uint32>(position->second, ViewerHint(unit->ToCreature(), target));
    }
};

class LootBeamWorldScript : public WorldScript
{
public:
    LootBeamWorldScript() : WorldScript("LootBeamWorldScript", {WORLDHOOK_ON_AFTER_CONFIG_LOAD}) { }

    void OnAfterConfigLoad(bool reload) override
    {
        Enabled.store(sConfigMgr->GetOption<bool>("LootBeam.Enable", true), std::memory_order_relaxed);
        // Only mutate the visibility table during startup, before map workers exist.
        if (!reload)
            UnitUpdateFieldFlags[UNIT_FIELD_PADDING] = UF_FLAG_PUBLIC;
        LOG_INFO("module", "mod-loot-beam: per-viewer remaining-loot colours {} (creatures only)",
            Enabled.load(std::memory_order_relaxed) ? "enabled" : "disabled");
    }
};

void AddSC_mod_loot_beam()
{
    new LootBeamUnitScript();
    new LootBeamWorldScript();
}
