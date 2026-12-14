/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 * This program is free software; you can redistribute it and/or modify it under the terms of the
 * GNU General Public License as published by the Free Software Foundation; either version 2 of
 * the License, or (at your option) any later version.
 */

#ifndef AC_LEVELING_CHALLENGE_MGR_H
#define AC_LEVELING_CHALLENGE_MGR_H

#include "DatabaseEnvFwd.h"
#include "LevelingChallengeState.h"
#include "ObjectGuid.h"
#include <atomic>
#include <mutex>
#include <unordered_map>

class Player;
class Unit;
class Creature;
class Item;
class Quest;
class SpellInfo;
struct Loot;

class LevelingChallengeMgr
{
public:
    static LevelingChallengeMgr* Instance();
    void LoadConfig();
    void LoadAccountRewards();
    bool IsEnabled() const;
    bool AccountWideRewards() const { return _accountWideRewards; }
    LevelingChallenges::Rewards GetRewards(Player const* player) const;
    uint32 GetHunterMaxDefeats() const { return _hunterMaxDefeats; }
    bool IsActive(Player const* player, LevelingChallenges::Id id) const;
    bool IsActive(ObjectGuid::LowType guid, LevelingChallenges::Id id) const;
    bool HasAny(Player const* player) const;
    bool HasAny(ObjectGuid::LowType guid) const;
    bool CanRecruitNPCBots(Player const* player) const;
    bool CanRecruitNPCBots(ObjectGuid::LowType guid) const;
    void Load(Player* player, PreparedQueryResult result);
    void Save(Player const* player, CharacterDatabaseTransaction trans) const;
    std::string Serialize(LevelingChallenges::State const& state) const;
    bool Deserialize(std::string const& text, LevelingChallenges::State& state) const;
    bool Toggle(Player* player, uint8 id, bool enabled, uint32 revision, bool confirmed);
    bool StartCampaign(Player* player, uint32 revision);
    bool ClaimReserve(Player* player);
    void Forfeit(Player* player, uint32 mask, std::string const& reason);
    LevelingChallenges::Bonuses GetBonuses(Player const* player) const;
    LevelingChallenges::MoneyAward PrepareMoney(Player const* player, uint32 amount, bool earned) const;
    void CommitMoney(Player* player, LevelingChallenges::MoneyAward const& award);
    uint32 VendorGross(Player const* player, uint32 amount) const;
    void Reconcile(Player* player);
    void OnLogin(Player* player);
    void OnLogout(Player* player);
    void OnTeleport(Player* player);
    void OnDeath(Player* player);
    void HunterDefeat(Player* player);
    void Update(Player* player, uint32 diff);
    bool CanGainXP(Player* player, uint32 amount, Unit* victim, uint8 source = 255, uint32 questId = 0) const;
    void BeforeXP(Player* player);
    void ReduceXP(Player* player, uint32& xp, uint32& bonus);
    void BeginActivity(Player* player);
    void AfterXP(Player* player);
    bool CanGiveLevel(Player* player, uint8 level) const;
    void LevelChanged(Player* player, uint8 oldLevel);
    void QuestCompleted(Player* player, Quest const* quest);
    void RecordQuestItem(Player* player, uint32 itemEntry, uint32 count, Loot const* loot) const;
    void QuestXP(Player* player, Quest const* quest, uint32& xp) const;
    bool CanEquip(Player const* player, Item const* item, uint8 slot, bool explain = true) const;
    bool CanMount(Player* player, uint32 spellId, uint32 vehicleId = 0) const;
    bool CanCast(Player* player, SpellInfo const* spell) const;
    void RecordDamage(Unit* attacker, Unit* victim) const;
    void RecordSupport(Unit* source, Unit* target) const;
    void RecordQuestKill(Player* player, uint32 questId, Creature const* victim,
        uint8 objective, uint32 count = 1) const;
    bool SoloContext(Player const* player) const;
    bool SoloVictim(Player const* player, Creature const* victim) const;
    float OutgoingDamageFactor(Unit const* attacker, Unit const* victim) const;
    float IncomingDamageFactor(Unit const* attacker, Unit const* victim) const;
    float HealingReceivedFactor(Unit const* victim) const;
    void Notify(Player const* player, std::string const& text, bool throttle = false) const;

private:
    bool _enabled = true;
    std::atomic<bool> _accountWideRewards = false;
    mutable std::mutex _accountRewardsMutex;
    mutable std::unordered_map<uint32, LevelingChallenges::Rewards> _accountRewards;
    uint32 _hunterMinSeconds = 480;
    uint32 _hunterMaxSeconds = 900;
    uint32 _hunterMaxDefeats = 3;
    void CloseCampaign(Player* player, uint8 campaign);
    void RestoreReserve(Player* player);
    void EnforceNPCBotRestriction(Player* player);
};

#define sLevelingChallengeMgr LevelingChallengeMgr::Instance()

#endif
