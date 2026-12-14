#ifndef CUSTOM_BOUND_IN_A_FLASH_H
#define CUSTOM_BOUND_IN_A_FLASH_H

#include "Creature.h"
#include "DBCStores.h"
#include "Group.h"
#include "InstanceScript.h"
#include "LootMgr.h"
#include "Map.h"
#include "Player.h"
#include "Timer.h"

namespace BoundInAFlash
{
    constexpr uint32 AchievementId = 60000;
    constexpr uint32 MapId = 409;
    constexpr uint32 LootData = 90000;
    constexpr uint32 GarrEntry = 12057;
    constexpr uint32 GeddonEntry = 12056;
    constexpr uint32 GarrBinding = 18564;
    constexpr uint32 GeddonBinding = 18563;
    constexpr uint32 WindowMilliseconds = 12000;

    // Owned by the instance: never shared between raids or restored from an old lockout.
    class Challenge
    {
    public:
        void ProcessLoot(Creature* boss, bool otherBossDone)
        {
            if (_finished || boss->GetEntry() == _firstEntry)
                return;

            Loot& loot = boss->loot;
            uint32 const now = getMSTime();
            if (!_firstEntry)
            {
                // A saved kill must never start a new twelve-second window after loading.
                if (otherBossDone)
                    return;

                _firstEntry = boss->GetEntry();
                _firstKillTime = now;
                _garrBindingDropped = HasBinding(loot, GarrBinding);
                _geddonBindingDropped = HasBinding(loot, GeddonBinding);
                CaptureParticipants(boss);
                return;
            }

            _finished = true;
            if (!otherBossDone || uint32(now - _firstKillTime) > WindowMilliseconds)
                return;

            // Top up the second corpse before FillLoot assigns group rights and starts rolls.
            // Remember the first corpse's original drops even if they were already looted.
            if (!_garrBindingDropped && !HasBinding(loot, GarrBinding))
                loot.AddItem(LootStoreItem(GarrBinding, 0, 100.0f, false, LOOT_MODE_DEFAULT, 0, 1, 1));
            if (!_geddonBindingDropped && !HasBinding(loot, GeddonBinding))
                loot.AddItem(LootStoreItem(GeddonBinding, 0, 100.0f, false, LOOT_MODE_DEFAULT, 0, 1, 1));

            _qualified = true;
            _secondEntry = boss->GetEntry();
        }

        void Complete(Creature* boss)
        {
            if (!_qualified || boss->GetEntry() != _secondEntry)
                return;

            _qualified = false;
            AchievementEntry const* achievement = sAchievementStore.LookupEntry(AchievementId);
            if (!achievement)
                return;

            boss->GetMap()->DoForAllPlayers([&](Player* player)
            {
                if (_participants.count(player->GetGUID()) && player->IsAtLootRewardDistance(boss))
                    player->CompletedAchievement(achievement);
            });
        }

    private:
        static bool HasBinding(Loot const& loot, uint32 itemId)
        {
            for (LootItem const& item : loot.items)
                if (item.itemid == itemId)
                    return true;

            return false;
        }

        void CaptureParticipants(Creature* boss)
        {
            Player* owner = boss->GetLootRecipient();
            if (!owner)
                return;

            if (Group* group = owner->GetGroup())
            {
                for (GroupReference* member = group->GetFirstMember(); member; member = member->next())
                    if (Player* player = member->GetSource())
                        if (player->IsAtLootRewardDistance(boss))
                            _participants.insert(player->GetGUID());
            }
            else if (owner->IsAtLootRewardDistance(boss))
                _participants.insert(owner->GetGUID());
        }

        uint32 _firstEntry = 0;
        uint32 _secondEntry = 0;
        uint32 _firstKillTime = 0;
        bool _garrBindingDropped = false;
        bool _geddonBindingDropped = false;
        bool _finished = false;
        bool _qualified = false;
        GuidSet _participants;
    };
}

#endif
