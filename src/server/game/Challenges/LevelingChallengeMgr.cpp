/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 * This program is free software; you can redistribute it and/or modify it under the terms of the
 * GNU General Public License as published by the Free Software Foundation; either version 2 of
 * the License, or (at your option) any later version.
 */

#include "LevelingChallengeMgr.h"
#include "LevelingChallengeRules.h"
#include "botdatamgr.h"
#include "botmgr.h"
#include "CharacterCache.h"
#include "Chat.h"
#include "CinematicMgr.h"
#include "Config.h"
#include "Creature.h"
#include "CreatureAI.h"
#include "DatabaseEnv.h"
#include "DBCStores.h"
#include "GameTime.h"
#include "Item.h"
#include "Log.h"
#include "LootMgr.h"
#include "Map.h"
#include "ObjectAccessor.h"
#include "ObjectMgr.h"
#include "PathGenerator.h"
#include "Player.h"
#include "QuestDef.h"
#include "Random.h"
#include "RBAC.h"
#include "SpellAuraEffects.h"
#include "SpellAuras.h"
#include "SpellInfo.h"
#include "StringFormat.h"
#include "TemporarySummon.h"
#include "World.h"
#include <algorithm>
#include <cmath>
#include <limits>

using namespace LevelingChallenges;

namespace
{
    constexpr std::array<uint8, 3> CampaignEnds = {60, 70, 80};
    constexpr std::array<char const*, uint8(Id::Count)> Names = {"Oath of the Unfallen", "Oath of the Self-Made",
        "Oath of Adversity", "Oath of the Wanderer", "Oath of the Underdog", "Oath of the Dungeoneer",
        "Oath of Privation", "The Hunted", "Oath of Slow and Steady"};
    constexpr uint32 AggregateBase = 943050;
    constexpr uint32 ChallengeActivationVisual = 47292; // Cosmetic Level Up; no stat effects.
    constexpr uint32 HunterBase = 748000;
    constexpr uint32 DivineSteed = 940304;
    constexpr uint32 GoblinGlider = 126389;

    void SaveAccountRewards(uint32 account, Rewards const& rewards, CharacterDatabaseTransaction trans)
    {
        auto* statement = CharacterDatabase.GetPreparedStatement(CHAR_UPSERT_ACCOUNT_CHALLENGE_REWARDS);
        statement->SetData(0, account);
        for (uint8 index = 0; index < CampaignCount; ++index)
        {
            statement->SetData(1 + index * 2, rewards.completed[index]);
            statement->SetData(2 + index * 2, rewards.stackTiers[index]);
        }
        statement->SetData(7, rewards.mastery);
        statement->SetData(8, rewards.fullStackTier);
        trans->Append(statement);
    }

    bool CanChange(Player const* player, State const& state, uint32 revision)
    {
        return state.loaded && !state.corrupt && revision == state.revision && player->IsAlive()
            && !player->IsInCombat() && !player->IsBeingTeleported() && !player->IsInFlight()
            && !player->GetVehicle() && !player->GetTradeData() && !SerializeState(state).empty();
    }

    void Unlock(Player* player, uint32 achievement, uint32 title)
    {
        if (!player->IsGameMaster() && !player->GetSession()->HasPermission(rbac::RBAC_PERM_CANNOT_EARN_ACHIEVEMENTS)
            && !player->HasAchieved(achievement))
            if (AchievementEntry const* entry = sAchievementStore.LookupEntry(achievement))
                player->CompletedAchievement(entry);
        if (CharTitlesEntry const* entry = sCharTitlesStore.LookupEntry(title))
            if (!player->HasTitle(entry))
                player->SetTitle(entry);
    }

    void RemoveHunter(Player* player)
    {
        State& state = player->GetLevelingChallengeState();
        if (state.hunterGuid && player->FindMap())
            if (Creature* hunter = player->GetMap()->GetCreature(ObjectGuid(state.hunterGuid)))
                hunter->DespawnOrUnsummon();
        state.hunterGuid = 0;
        state.activeHunterEntry = 0;
        state.progress.erase("hunterEncounter");
    }

    bool HunterLocation(Player* player)
    {
        return player->IsAlive() && player->IsInWorld() && !player->IsBeingTeleported()
            && !player->GetMap()->IsDungeon() && !player->GetMap()->IsBattlegroundOrArena()
            && !player->IsInWater() && !player->IsInFlight() && !player->GetVehicle()
            && !player->GetTransport() && !player->IsInFlight() && !player->IsFlying()
            && !player->GetCinematicMgr().IsOnCinematic() && !player->HasPlayerFlag(PLAYER_FLAGS_RESTING)
            && !player->HasUnitState(UNIT_STATE_ROOT | UNIT_STATE_STUNNED | UNIT_STATE_CONFUSED);
    }
}

LevelingChallengeMgr* LevelingChallengeMgr::Instance()
{
    static LevelingChallengeMgr instance;
    return &instance;
}

void LevelingChallengeMgr::LoadConfig()
{
    _enabled = sConfigMgr->GetOption<bool>("LevelingChallenges.Enable", true);
    _accountWideRewards = sConfigMgr->GetOption<bool>("LevelingChallenges.AccountWideRewards", false);
    _hunterMinSeconds = std::clamp(sConfigMgr->GetOption<uint32>("LevelingChallenges.HunterMinSeconds", 480u),
        60u, 86400u);
    _hunterMaxSeconds = std::clamp(sConfigMgr->GetOption<uint32>("LevelingChallenges.HunterMaxSeconds", 900u),
        _hunterMinSeconds, 86400u);
    _hunterMaxDefeats = std::clamp(sConfigMgr->GetOption<uint32>("LevelingChallenges.HunterMaxDefeats", 3u),
        1u, 100u);
    LOG_INFO("server.loading", "Leveling Challenges: new activation {}; hunter interval {}-{} seconds, {} defeats",
        _enabled ? "enabled" : "disabled", _hunterMinSeconds, _hunterMaxSeconds, _hunterMaxDefeats);
    LOG_INFO("server.loading", "Leveling Challenges: account-wide rewards {}",
        _accountWideRewards ? "enabled" : "disabled");
}

void LevelingChallengeMgr::LoadAccountRewards()
{
    // Startup only: hydrate the shared ledger and import pre-existing personal completions.
    std::lock_guard<std::mutex> guard(_accountRewardsMutex);
    if (PreparedQueryResult result = CharacterDatabase.Query(
        CharacterDatabase.GetPreparedStatement(CHAR_SEL_ACCOUNT_CHALLENGE_REWARDS)))
    {
        do
        {
            Field* fields = result->Fetch();
            Rewards rewards;
            for (uint8 index = 0; index < CampaignCount; ++index)
            {
                rewards.completed[index] = fields[1 + index * 2].Get<uint32>();
                rewards.stackTiers[index] = fields[2 + index * 2].Get<uint8>();
            }
            rewards.mastery = fields[7].Get<uint32>();
            rewards.fullStackTier = fields[8].Get<uint8>();
            if (ValidRewards(rewards))
                MergeRewards(_accountRewards[fields[0].Get<uint32>()], rewards);
            else
                LOG_ERROR("entities.player", "Invalid account challenge rewards for account {}; row preserved",
                    fields[0].Get<uint32>());
        } while (result->NextRow());
    }
    auto trans = CharacterDatabase.BeginTransaction();
    if (PreparedQueryResult result = CharacterDatabase.Query(
        CharacterDatabase.GetPreparedStatement(CHAR_SEL_ALL_LEVELING_CHALLENGES)))
    {
        do
        {
            Field* fields = result->Fetch();
            State state;
            if (!DeserializeState(fields[1].Get<std::string>(), state))
            {
                LOG_ERROR("entities.player", "Skipped invalid personal challenge rewards for character {}",
                    fields[2].Get<uint32>());
                continue;
            }
            uint32 const account = fields[0].Get<uint32>();
            Rewards const earned = EarnedRewards(state);
            if (earned != Rewards{} && MergeRewards(_accountRewards[account], earned))
                SaveAccountRewards(account, earned, trans);
        } while (result->NextRow());
    }
    CharacterDatabase.DirectCommitTransaction(trans);
    LOG_INFO("server.loading", "Leveling Challenges: loaded reward history for {} accounts", _accountRewards.size());
}

Rewards LevelingChallengeMgr::GetRewards(Player const* player) const
{
    if (!player || player->GetLevelingChallengeState().corrupt)
        return {};
    Rewards rewards = EarnedRewards(player->GetLevelingChallengeState());
    if (_accountWideRewards)
    {
        std::lock_guard<std::mutex> guard(_accountRewardsMutex);
        auto const found = _accountRewards.find(player->GetSession()->GetAccountId());
        if (found != _accountRewards.end())
            MergeRewards(rewards, found->second);
    }
    return rewards;
}

bool LevelingChallengeMgr::IsEnabled() const { return _enabled; }

bool LevelingChallengeMgr::IsActive(Player const* player, Id id) const
{
    return player && (player->GetLevelingChallengeState().active & Bit(id));
}

bool LevelingChallengeMgr::HasAny(Player const* player) const
{
    return player && (player->GetLevelingChallengeState().active || player->GetLevelingChallengeState().corrupt);
}

bool LevelingChallengeMgr::IsActive(ObjectGuid::LowType guid, Id id) const
{
    if (Player* player = ObjectAccessor::FindPlayer(ObjectGuid::Create<HighGuid::Player>(guid)))
        return IsActive(player, id);
    auto* statement = CharacterDatabase.GetPreparedStatement(CHAR_SEL_LEVELING_CHALLENGES);
    statement->SetData(0, guid);
    if (PreparedQueryResult result = CharacterDatabase.Query(statement))
    {
        State state;
        return !Deserialize(result->Fetch()[0].Get<std::string>(), state) || (state.active & Bit(id));
    }
    return false;
}

bool LevelingChallengeMgr::HasAny(ObjectGuid::LowType guid) const
{
    if (Player* player = ObjectAccessor::FindPlayer(ObjectGuid::Create<HighGuid::Player>(guid)))
        return HasAny(player);
    auto* statement = CharacterDatabase.GetPreparedStatement(CHAR_SEL_LEVELING_CHALLENGES);
    statement->SetData(0, guid);
    if (PreparedQueryResult result = CharacterDatabase.Query(statement))
    {
        State state;
        return !Deserialize(result->Fetch()[0].Get<std::string>(), state) || state.active;
    }
    return false;
}

bool LevelingChallengeMgr::CanRecruitNPCBots(Player const* player) const
{
    if (!player)
        return false;
    State const& state = player->GetLevelingChallengeState();
    return state.loaded && !state.corrupt && !BlocksNPCBots(state.active, player->GetLevel());
}

bool LevelingChallengeMgr::CanRecruitNPCBots(ObjectGuid::LowType guid) const
{
    ObjectGuid const playerGuid = ObjectGuid::Create<HighGuid::Player>(guid);
    if (Player* player = ObjectAccessor::FindConnectedPlayer(playerGuid))
        return CanRecruitNPCBots(player);
    auto* statement = CharacterDatabase.GetPreparedStatement(CHAR_SEL_LEVELING_CHALLENGES);
    statement->SetData(0, guid);
    if (PreparedQueryResult result = CharacterDatabase.Query(statement))
    {
        State state;
        return Deserialize(result->Fetch()[0].Get<std::string>(), state)
            && !BlocksNPCBots(state.active, sCharacterCache->GetCharacterLevelByGuid(playerGuid));
    }
    return true;
}

void LevelingChallengeMgr::EnforceNPCBotRestriction(Player* player)
{
    State const& state = player->GetLevelingChallengeState();
    if (!state.loaded || state.corrupt || !BlocksNPCBots(state.active, player->GetLevel()))
        return;

    // Shared bots may be controlled on another map. This queue runs after all map workers finish.
    ObjectGuid const guid = player->GetGUID();
    BotMgr::AddDelayedTeleportCallback([guid]()
    {
        Player* owner = ObjectAccessor::FindConnectedPlayer(guid);
        if (!owner || !owner->IsInWorld())
            return;
        State const& current = owner->GetLevelingChallengeState();
        if (!current.loaded || current.corrupt || !BlocksNPCBots(current.active, owner->GetLevel()))
            return;
        if (!owner->GetBotMgr()->DismissBotsForChallenge())
            sLevelingChallengeMgr->Notify(owner, "Your challenge requires full NPCBot dismissal. A bot's "
                "equipment could not be returned safely; contact a GM. Recruitment and XP remain blocked.", true);
    });
}

void LevelingChallengeMgr::Load(Player* player, PreparedQueryResult result)
{
    State& state = player->GetLevelingChallengeState();
    if (result)
    {
        if (!Deserialize(result->Fetch()[0].Get<std::string>(), state))
        {
            state.loaded = true;
            state.corrupt = true;
            state.active = AllMask;
            LOG_ERROR("entities.player", "Invalid leveling challenge state for {}; preserving its database row",
                player->GetGUID().ToString());
        }
        if (!state.corrupt && state.campaign < CampaignCount
            && player->GetLevel() == CampaignStarts[state.campaign])
        {
            // Existing late-enrollment selections at a starting level now qualify under the revised rule.
            Campaign& campaign = state.campaigns[state.campaign];
            uint32 const eligible = state.active & campaign.selected & ~(campaign.failed | campaign.forfeited);
            if ((campaign.eligible | eligible) != campaign.eligible)
            {
                campaign.eligible |= eligible;
                ++state.revision;
                state.dirty = true;
            }
        }
        return;
    }
    state.loaded = true;
    state.campaign = CampaignForLevel(player->GetLevel());
    for (uint8 i = 0; i < std::min<uint8>(state.campaign, CampaignCount); ++i)
        state.campaigns[i].closed = true;
    if (state.campaign < CampaignCount)
        state.campaigns[state.campaign].started = player->GetLevel() != CampaignStarts[state.campaign]
            || player->GetUInt32Value(PLAYER_XP) != 0 || (state.campaign == 0 && player->GetTotalPlayedTime() != 0);
}

void LevelingChallengeMgr::Save(Player const* player, CharacterDatabaseTransaction trans) const
{
    State const& state = player->GetLevelingChallengeState();
    if (!state.loaded || state.corrupt)
        return;
    std::string const data = Serialize(state);
    if (data.empty())
    {
        LOG_ERROR("entities.player", "Challenge state exceeded safe persistence bounds for {}; preserving old row",
            player->GetGUID().ToString());
        return;
    }
    auto* statement = CharacterDatabase.GetPreparedStatement(CHAR_REP_LEVELING_CHALLENGES);
    statement->SetData(0, player->GetGUID().GetCounter());
    statement->SetData(1, data);
    trans->Append(statement);
    Rewards const earned = EarnedRewards(state);
    if (earned != Rewards{})
    {
        uint32 const account = player->GetSession()->GetAccountId();
        SaveAccountRewards(account, earned, trans);
        std::lock_guard<std::mutex> guard(_accountRewardsMutex);
        MergeRewards(_accountRewards[account], earned);
    }
}

std::string LevelingChallengeMgr::Serialize(State const& state) const { return SerializeState(state); }
bool LevelingChallengeMgr::Deserialize(std::string const& text, State& state) const
{
    return DeserializeState(text, state);
}

void LevelingChallengeMgr::Notify(Player const* player, std::string const& text, bool throttle) const
{
    if (!player || !player->GetSession())
        return;
    State& state = const_cast<Player*>(player)->GetLevelingChallengeState();
    uint32 const now = uint32(GameTime::GetGameTimeMS().count());
    if (throttle && state.lastNoticeMs && uint32(now - state.lastNoticeMs) < 4000)
        return;
    state.lastNoticeMs = now;
    ChatHandler(player->GetSession()).SendSysMessage(text);
}

bool LevelingChallengeMgr::Toggle(Player* player, uint8 id, bool enabled, uint32 revision, bool confirmed)
{
    State& state = player->GetLevelingChallengeState();
    if (id >= uint8(Id::Count) || !CanChange(player, state, revision) || state.campaign >= CampaignCount)
    {
        Notify(player, "The challenge selection changed or you are busy. Refresh the Challenges page.");
        return false;
    }
    uint32 const bit = uint32(1) << id;
    Campaign& campaign = state.campaigns[state.campaign];
    if (bool(state.active & bit) == enabled)
        return true;
    if (enabled && player->GetLevel() != CampaignStarts[state.campaign])
    {
        Notify(player, "Enroll in challenges only at level 1, 60 or 70. Disable remains available at any level.");
        return false;
    }
    if (enabled && (campaign.failed & bit))
    {
        Notify(player, "This challenge was failed for this bracket. Try again in the next bracket.");
        return false;
    }
    if (enabled && !_enabled)
    {
        Notify(player, "New challenges are currently disabled.");
        return false;
    }
    if (!enabled && (campaign.eligible & bit) && !confirmed)
    {
        Notify(player, "Disabling this challenge forfeits its current campaign. Confirm in the Challenges page.");
        return false;
    }
    Id const challenge = Id(id);
    if (enabled && challenge == Id::SlowSteady && player->HasPlayerFlag(PLAYER_FLAGS_NO_XP_GAIN))
    {
        Notify(player, "Enable experience gain before activating Oath of Slow and Steady.");
        return false;
    }
    if (enabled && challenge == Id::Underdog)
        for (uint8 slot = EQUIPMENT_SLOT_START; slot < EQUIPMENT_SLOT_END; ++slot)
            if (Item const* item = player->GetItemByPos(INVENTORY_SLOT_BAG_0, slot))
                if (item->GetTemplate()->Quality > ITEM_QUALITY_NORMAL)
                {
                    Notify(player, "Oath of the Underdog requires you to unequip every green or better "
                        "equipment item.");
                    return false;
                }
    if (enabled && BlocksNPCBots(bit, player->GetLevel())
        && (player->HaveBot() || !BotDataMgr::GetOwnedBotEntries(player->GetGUID(), true).empty()))
    {
        Notify(player, "Fully dismiss your NPCBots and alt bots before activating this Oath. "
            "Unbinding or hiding them does not release ownership; shared bot access must also be removed.");
        return false;
    }
    if (enabled && challenge == Id::Privation
        && state.reserve > std::numeric_limits<uint64>::max() - player->GetMoney())
    {
        Notify(player, "Your stored gold cannot accept another deposit. Contact a GM.");
        return false;
    }
    if (enabled && challenge == Id::Privation)
    {
        State deposit = state;
        deposit.reserve += player->GetMoney();
        if (!EnrollChallenge(deposit, player->GetLevel(), challenge) || SerializeState(deposit).empty())
        {
            Notify(player, "Your gold deposit could not be saved safely. Contact a GM.");
            return false;
        }
    }
    if (enabled)
    {
        if (!EnrollChallenge(state, player->GetLevel(), challenge))
            return false;
        Notify(player, Acore::StringFormat("{} activated{}.", Names[id], campaign.eligible & bit
            ? ": eligible for this campaign" : ": voluntary only; not eligible for this campaign"));
        if (challenge == Id::Privation)
        {
            // Publish the complete ledger before native money callbacks can save the character.
            // Toggle's no-op guard prevents repeated activation from depositing twice.
            state.reserve += player->GetMoney();
            state.dirty = true;
            player->SetMoney(0);
            Notify(player, "Your existing gold is stored safely and will be returned when you disable Privation.");
        }
        if (challenge == Id::Wanderer && player->IsMounted() && !player->GetVehicle())
            player->Dismount();
        if (challenge == Id::Wanderer)
        {
            player->RemoveAurasDueToSpell(DivineSteed);
            player->RemoveAurasDueToSpell(GoblinGlider);
        }
        if (challenge == Id::Hunted)
            state.progress["hunterDue"] = uint64(GameTime::GetGameTime().count())
                + urand(_hunterMinSeconds, _hunterMaxSeconds);
    }
    else
    {
        state.active &= ~bit;
        campaign.eligible &= ~bit;
        campaign.forfeited |= bit;
        Notify(player, Acore::StringFormat("{} disabled; current campaign eligibility forfeited.", Names[id]));
        if (challenge == Id::Privation)
            RestoreReserve(player);
        if (challenge == Id::Hunted)
            RemoveHunter(player);
    }
    ++state.revision;
    Reconcile(player);
    player->SaveToDB(false, false);
    state.dirty = false;
    if (enabled)
        player->CastSpell(player, ChallengeActivationVisual, true);
    if (!enabled && challenge == Id::Dungeoneer && !state.transitionPending && state.progress["pendingXp"])
        StartCampaign(player, state.revision);
    return true;
}

bool LevelingChallengeMgr::StartCampaign(Player* player, uint32 revision)
{
    State& state = player->GetLevelingChallengeState();
    if (!CanChange(player, state, revision) || state.campaign >= CampaignCount)
        return false;
    state.campaigns[state.campaign].started = true;
    state.transitionPending = false;
    ++state.revision;
    auto const pending = state.progress.find("pendingXp");
    if (pending != state.progress.end() && pending->second)
    {
        bool const solo = state.progress["pendingSoloXP"] != 0;
        if (!IsActive(player, Id::Dungeoneer) || player->GetLevel() < 17 || solo)
        {
            uint32 const xp = uint32(std::min<uint64>(pending->second, std::numeric_limits<uint32>::max()));
            // Consume only when native GiveXP passes all admission checks and reaches BeforeXP.
            state.progress["pendingReplayAmount"] = xp;
            state.progress["pendingReplaySolo"] = solo;
            state.replayingPending = true;
            player->GiveXP(xp, nullptr, 1.0f, false);
            state.replayingPending = false;
            state.progress.erase("pendingReplaySolo");
            if (state.progress.erase("pendingReplayAmount"))
                Notify(player, "Saved XP remains available; your current XP settings or level cap prevent replay.");
        }
        else
            Notify(player, "Saved XP was not earned solo in a dungeon and remains unavailable during Dungeoneer.");
    }
    Notify(player, "Campaign started. Enroll or retry a forfeited challenge at level 1, 60 or 70. "
        "Failed challenges cannot be retried in this bracket.");
    player->SaveToDB(false, false);
    state.dirty = false;
    return true;
}

void LevelingChallengeMgr::RestoreReserve(Player* player)
{
    State& state = player->GetLevelingChallengeState();
    if (!state.reserve || IsActive(player, Id::Privation) || state.corrupt)
        return;
    if (Serialize(state).empty())
    {
        Notify(player, "Your challenge record cannot safely be saved; reserve payouts are locked. Contact an "
            "administrator.", true);
        return;
    }
    uint32 walletLimit = MAX_MONEY_AMOUNT - 1;
    if (uint32 const trialCap = sWorld->getIntConfig(CONFIG_TRIAL_MONEY_CAP))
        if (player->GetSession()->IsTrialAccount())
            walletLimit = std::min(walletLimit, trialCap);
    uint32 const room = walletLimit - std::min(player->GetMoney(), walletLimit);
    uint32 const amount = uint32(std::min<uint64>(state.reserve, room));
    MoneyAward award;
    award.liquid = amount;
    award.gross = amount;
    award.remainder = state.moneyRemainder;
    if (amount && player->CanApplyMoneyAward(award, true))
    {
        // Exact internal transfer: debit before wallet callbacks can save or re-enter quest rewards.
        // Earnings hooks must not multiply a payout or turn it into a second taxed income.
        state.reserve -= amount;
        state.dirty = true;
        if (player->ApplyMoneyAward(award, true))
            Notify(player, Acore::StringFormat("Privation returned {} copper. Deferred reserve remaining: {} copper.",
                amount, state.reserve));
        else
            state.reserve += amount;
    }
    if (state.reserve)
        Notify(player, "Your wallet cannot hold the remaining reserve. Spend gold, then use Claim Reserve "
            "in Challenges.");
}

bool LevelingChallengeMgr::ClaimReserve(Player* player)
{
    State& state = player->GetLevelingChallengeState();
    if (!CanChange(player, state, state.revision) || IsActive(player, Id::Privation))
        return false;
    RestoreReserve(player);
    player->SaveToDB(false, false);
    state.dirty = false;
    return true;
}

void LevelingChallengeMgr::Forfeit(Player* player, uint32 mask, std::string const& reason)
{
    State& state = player->GetLevelingChallengeState();
    if (state.corrupt || state.campaign >= CampaignCount)
        return;
    Campaign& campaign = state.campaigns[state.campaign];
    uint32 const affected = mask & campaign.eligible;
    if (!affected)
        return;
    campaign.eligible &= ~affected;
    campaign.forfeited |= affected;
    ++state.revision;
    state.dirty = true;
    Notify(player, reason);
}

Bonuses LevelingChallengeMgr::GetBonuses(Player const* player) const
{
    return CalculateBonuses(GetRewards(player));
}

MoneyAward LevelingChallengeMgr::PrepareMoney(Player const* player, uint32 amount, bool earned) const
{
    State const& state = player->GetLevelingChallengeState();
    MoneyAward award = PlanMoney(state, amount, earned, GetBonuses(player).gold);
    if (state.loaded && Serialize(state).empty())
        award.valid = false;
    return award;
}

void LevelingChallengeMgr::CommitMoney(Player* player, MoneyAward const& award)
{
    BeginActivity(player);
    State& state = player->GetLevelingChallengeState();
    state.reserve += award.withheld;
    state.moneyRemainder = award.remainder;
    if (award.withheld || state.reserve || GetBonuses(player).gold)
        state.dirty = true;
    if (award.withheld)
        Notify(player, "Oath of Privation: 75% of this income was placed in your deferred gold reserve.", true);
}

uint32 LevelingChallengeMgr::VendorGross(Player const* player, uint32 amount) const
{
    MoneyAward const award = PrepareMoney(player, amount, true);
    return award.valid ? award.gross : 0;
}

void LevelingChallengeMgr::CloseCampaign(Player* player, uint8 index)
{
    State& state = player->GetLevelingChallengeState();
    Reconcile(player); // Validate forced equipment before making completion permanent.
    Campaign& campaign = state.campaigns[index];
    if (campaign.closed)
        return;
    campaign.completed = campaign.eligible & state.active & campaign.selected & ~(campaign.failed | campaign.forfeited);
    campaign.eligible = 0;
    campaign.closed = true;
    campaign.stackTier = uint8(Count(campaign.completed) / 2);
    state.mastery = state.campaigns[0].completed & state.campaigns[1].completed & state.campaigns[2].completed;
    state.fullStackTier = uint8(Count(state.mastery) / 2);
    if (campaign.selected)
        Notify(player, Acore::StringFormat("Campaign complete: {} challenges completed; stack tier {}.",
            Count(campaign.completed), uint32(campaign.stackTier)));
    RemoveHunter(player);
    std::string const questPrefix = Acore::StringFormat("quest.{}.", uint32(index));
    for (auto it = state.progress.begin(); it != state.progress.end();)
        if (it->first.starts_with(questPrefix))
            it = state.progress.erase(it);
        else
            ++it;
    state.campaign = index + 1;
    if (state.campaign < CampaignCount)
    {
        Campaign& next = state.campaigns[state.campaign];
        next.selected = state.active;
        next.eligible = state.active;
        state.transitionPending = campaign.selected != 0;
        if (state.transitionPending)
            Notify(player, "Open /oaths to choose challenges for your next campaign, then press Begin Campaign.");
    }
    else
    {
        state.active = 0;
        state.transitionPending = false;
        RestoreReserve(player);
        Notify(player, "Your leveling campaigns are complete. Earned rewards are permanent.");
    }
    ++state.revision;
    state.dirty = true;
    Reconcile(player);
}

bool LevelingChallengeMgr::CanGainXP(Player* player, uint32 amount, Unit* victim, uint8 source, uint32 questId) const
{
    State& state = player->GetLevelingChallengeState();
    if (!amount)
        return true;
    if (BlocksNPCBots(state.active, player->GetLevel())
        && (player->HaveBot() || !BotDataMgr::GetOwnedBotEntries(player->GetGUID(), true).empty()))
    {
        Notify(player, "Fully dismiss your NPCBots and alt bots before gaining XP with this challenge.", true);
        return false;
    }
    bool const soloKill = victim && victim->ToCreature() && SoloVictim(player, victim->ToCreature());
    auto const quest = state.soloQuests.find(questId);
    bool const soloQuest = source == XPSOURCE_QUEST && quest != state.soloQuests.end()
        && quest->second >= 1 && quest->second <= uint32(state.campaign) + 1;
    bool const solo = soloKill || soloQuest;
    state.progress["lastSoloXP"] = solo || (state.replayingPending && state.progress["pendingReplaySolo"]);
    if (state.corrupt || (state.transitionPending && !state.replayingPending))
    {
        Notify(player, "Choose your next campaign on the Challenges page before gaining more XP.", true);
        return false;
    }
    if (IsActive(player, Id::Dungeoneer) && player->GetLevel() >= 17)
    {
        bool const pendingSolo = state.replayingPending && state.progress["pendingReplaySolo"];
        if ((!soloKill || !SoloContext(player)) && !soloQuest && !pendingSolo)
        {
            Notify(player, "Oath of the Dungeoneer allows only proven solo dungeon XP from level 17 onward.", true);
            return false;
        }
    }
    return true;
}

void LevelingChallengeMgr::ReduceXP(Player* player, uint32& xp, uint32& bonus)
{
    State& state = player->GetLevelingChallengeState();
    // Pending XP was already reduced before it was stored at a bracket boundary.
    if (!IsActive(player, Id::SlowSteady) || state.replayingPending)
        return;
    ExperienceAward const award = PlanExperience(xp, bonus, uint8(state.progress["slowXpRemainder"] % 100));
    xp = award.base;
    bonus = award.bonus;
    state.progress["slowXpRemainder"] = award.remainder;
    state.dirty = true;
}

void LevelingChallengeMgr::BeforeXP(Player* player)
{
    State& state = player->GetLevelingChallengeState();
    if (state.replayingPending)
    {
        auto const amount = state.progress.find("pendingReplayAmount");
        auto const pending = state.progress.find("pendingXp");
        if (amount != state.progress.end() && pending != state.progress.end())
        {
            pending->second -= std::min(pending->second, amount->second);
            if (!pending->second)
                state.progress.erase(pending);
            state.progress.erase(amount);
        }
    }
    state.naturalLevel = true;
    if (state.campaign < CampaignCount)
        state.campaigns[state.campaign].started = true;
    if (HasAny(player))
        state.dirty = true;
}

void LevelingChallengeMgr::BeginActivity(Player* player)
{
    State& state = player->GetLevelingChallengeState();
    if (state.loaded && !state.corrupt && state.campaign < CampaignCount && !state.transitionPending
        && !state.campaigns[state.campaign].started)
    {
        state.campaigns[state.campaign].started = true;
        ++state.revision;
        state.dirty = true;
    }
}

void LevelingChallengeMgr::AfterXP(Player* player)
{
    State& state = player->GetLevelingChallengeState();
    state.naturalLevel = false;
    // RewardQuest may still be committing items, gold and quest history. The native transaction
    // or the following player update persists this complete operation, never a partially granted quest.
}

bool LevelingChallengeMgr::CanGiveLevel(Player* player, uint8 level) const
{
    State const& state = player->GetLevelingChallengeState();
    if (level != player->GetLevel() && HasAny(player) && !state.naturalLevel)
    {
        Notify(player, "Active leveling challenges prevent boosts and administrative level changes.");
        return false;
    }
    return true;
}

void LevelingChallengeMgr::LevelChanged(Player* player, uint8 oldLevel)
{
    State& state = player->GetLevelingChallengeState();
    if (!state.loaded || state.corrupt)
        return;
    if (state.campaign < CampaignCount && oldLevel < CampaignEnds[state.campaign]
        && player->GetLevel() >= CampaignEnds[state.campaign])
        CloseCampaign(player, state.campaign);
    EnforceNPCBotRestriction(player);
}

void LevelingChallengeMgr::QuestCompleted(Player* player, Quest const* quest)
{
    BeginActivity(player);
    State& state = player->GetLevelingChallengeState();
    if (!IsActive(player, Id::Dungeoneer) || player->GetLevel() < 17)
        return;
    std::string const prefix = Acore::StringFormat("quest.{}.{}.", uint32(state.campaign), quest->GetQuestId());
    if (state.progress[prefix + "invalid"] || quest->GetPlayersSlain()
        || quest->HasSpecialFlag(QUEST_SPECIAL_FLAGS_SPEAKTO | QUEST_SPECIAL_FLAGS_CAST
            | QUEST_SPECIAL_FLAGS_EXPLORATION_OR_EVENT))
        return;
    bool hasKills = false;
    for (uint8 i = 0; i < QUEST_ITEM_OBJECTIVES_COUNT; ++i)
        if (quest->RequiredItemCount[i])
        {
            std::string const key = prefix + "item." + std::to_string(i);
            auto const count = state.progress.find(key);
            if (count == state.progress.end() || count->second < quest->RequiredItemCount[i])
                return;
            hasKills = true;
        }
    for (uint8 i = 0; i < QUEST_OBJECTIVES_COUNT; ++i)
    {
        if (!quest->RequiredNpcOrGoCount[i])
            continue;
        if (quest->RequiredNpcOrGo[i] <= 0)
            return;
        hasKills = true;
        std::string const key = prefix + std::to_string(i);
        auto const count = state.progress.find(key);
        if (count == state.progress.end() || count->second < quest->RequiredNpcOrGoCount[i])
            return;
    }
    if (hasKills)
    {
        state.soloQuests[quest->GetQuestId()] = uint32(state.campaign) + 1;
        state.dirty = true;
    }
}

void LevelingChallengeMgr::RecordQuestItem(Player* player, uint32 itemEntry, uint32 count, Loot const* loot) const
{
    State& state = player->GetLevelingChallengeState();
    if (!count || !state.loaded || state.corrupt || !IsActive(player, Id::Dungeoneer) || player->GetLevel() < 17)
        return;
    Creature const* corpse = loot && player->FindMap()
        ? player->GetMap()->GetCreature(loot->sourceWorldObjectGUID) : nullptr;
    bool const proven = corpse && !corpse->IsAlive() && &corpse->loot == loot && loot->loot_type == LOOT_CORPSE
        && SoloVictim(player, corpse);
    for (auto const& [questId, status] : player->getQuestStatusMap())
    {
        if (status.Status != QUEST_STATUS_INCOMPLETE)
            continue;
        Quest const* quest = sObjectMgr->GetQuestTemplate(questId);
        if (!quest)
            continue;
        std::string const prefix = Acore::StringFormat("quest.{}.{}.", uint32(state.campaign), questId);
        for (uint8 i = 0; i < QUEST_ITEM_OBJECTIVES_COUNT; ++i)
            if (quest->RequiredItemId[i] == itemEntry && quest->RequiredItemCount[i])
            {
                if (!proven)
                {
                    state.progress[prefix + "invalid"] = 1;
                    state.soloQuests.erase(questId);
                }
                else if (!state.progress[prefix + "invalid"])
                {
                    uint64& saved = state.progress[prefix + "item." + std::to_string(i)];
                    saved = std::min<uint64>(quest->RequiredItemCount[i], saved + count);
                }
                state.dirty = true;
            }
    }
}

void LevelingChallengeMgr::QuestXP(Player* player, Quest const* quest, uint32& xp) const
{
    if (!IsActive(player, Id::Dungeoneer) || player->GetLevel() < 17)
        return;
    auto const& proofs = player->GetLevelingChallengeState().soloQuests;
    auto const found = proofs.find(quest->GetQuestId());
    if (found == proofs.end() || !found->second
        || found->second > uint32(player->GetLevelingChallengeState().campaign) + 1)
        xp = 0;
}

bool LevelingChallengeMgr::CanEquip(Player const* player, Item const* item, uint8 slot, bool explain) const
{
    if (slot < EQUIPMENT_SLOT_END && item && IsActive(player, Id::Underdog)
        && item->GetTemplate()->Quality > ITEM_QUALITY_NORMAL)
    {
        if (explain)
            Notify(player, "Oath of the Underdog permits only white and grey equipment.", true);
        return false;
    }
    return true;
}

bool LevelingChallengeMgr::CanMount(Player* player, uint32 spellId, uint32 vehicleId) const
{
    if (!IsActive(player, Id::Wanderer) || vehicleId || player->IsInFlight())
        return true;
    Notify(player, "Oath of the Wanderer prevents ordinary mount travel.", true);
    return false;
}

bool LevelingChallengeMgr::CanCast(Player* player, SpellInfo const* spell) const
{
    if (!IsActive(player, Id::Wanderer))
        return true;
    if (spell->Id == DivineSteed || spell->Id == GoblinGlider)
    {
        Notify(player, "Oath of the Wanderer prevents temporary mounts and gliders.", true);
        return false;
    }
    for (SpellEffectInfo const& effect : spell->Effects)
    {
        if (effect.ApplyAuraName == SPELL_AURA_MOUNTED && !CanMount(player, spell->Id, effect.MiscValueB))
            return false;
        if (effect.ApplyAuraName == SPELL_AURA_MOD_SHAPESHIFT)
            if (effect.MiscValue == FORM_TRAVEL || effect.MiscValue == FORM_AQUA
                || effect.MiscValue == FORM_FLIGHT || effect.MiscValue == FORM_FLIGHT_EPIC
                || effect.MiscValue == FORM_GHOSTWOLF)
            {
                Notify(player, "Oath of the Wanderer prevents travel, aquatic, flight and Ghost Wolf forms.", true);
                return false;
            }
    }
    return true;
}

void LevelingChallengeMgr::Reconcile(Player* player)
{
    State& state = player->GetLevelingChallengeState();
    if (!state.loaded || state.corrupt || state.reconciling)
        return;
    state.reconciling = true;
    EnforceNPCBotRestriction(player);
    if (IsActive(player, Id::Underdog))
        for (uint8 slot = EQUIPMENT_SLOT_START; slot < EQUIPMENT_SLOT_END; ++slot)
            if (!CanEquip(player, player->GetItemByPos(INVENTORY_SLOT_BAG_0, slot), slot, false))
                Forfeit(player, Bit(Id::Underdog), "Prohibited scripted equipment forfeited Underdog eligibility.");
    if (IsActive(player, Id::Wanderer) && !player->GetVehicle() && !player->IsInFlight())
    {
        std::vector<uint32> forbidden;
        for (auto const& [spell, application] : player->GetAppliedAuras())
            if (!CanCast(player, application->GetBase()->GetSpellInfo()))
                forbidden.push_back(spell);
        for (uint32 spell : forbidden)
            player->RemoveAurasDueToSpell(spell);
    }
    Rewards const rewards = GetRewards(player);
    for (uint8 id = 0; id < uint8(Id::Count); ++id)
    {
        uint32 const bit = uint32(1) << id;
        for (uint8 campaign = 0; campaign < CampaignCount; ++campaign)
            if (rewards.completed[campaign] & bit)
                Unlock(player, (id == uint8(Id::SlowSteady) ? SlowAchievementBase : AchievementBase + id * 4)
                    + campaign, (id == uint8(Id::SlowSteady) ? SlowTitleBase : TitleBase + id * 4) + campaign);
        if (rewards.mastery & bit)
            Unlock(player, (id == uint8(Id::SlowSteady) ? SlowAchievementBase : AchievementBase + id * 4) + 3,
                (id == uint8(Id::SlowSteady) ? SlowTitleBase : TitleBase + id * 4) + 3);
    }
    for (uint8 campaign = 0; campaign < CampaignCount; ++campaign)
        for (uint8 tier = 0; tier < rewards.stackTiers[campaign]; ++tier)
            Unlock(player, AchievementBase + 32 + campaign * 4 + tier, TitleBase + 32 + tier);
    for (uint8 tier = 0; tier < rewards.fullStackTier; ++tier)
        Unlock(player, AchievementBase + 44 + tier, TitleBase + 36 + tier);
    Bonuses const bonuses = GetBonuses(player);
    std::array<std::array<uint32, 3>, 4> const amounts = {{{bonuses.health, bonuses.attributes, bonuses.speed},
        {bonuses.damageHealing, bonuses.damageHealing, bonuses.critical}, {bonuses.critical, bonuses.reputation, 0},
        {bonuses.eliteDamage, bonuses.gold, bonuses.npcReduction}}};
    for (uint8 i = 0; i < amounts.size(); ++i)
    {
        uint32 const spell = AggregateBase + i;
        if (amounts[i][0] || amounts[i][1] || amounts[i][2])
        {
            Aura* aura = player->GetAura(spell);
            if (!aura)
            {
                int32 const a = int32(amounts[i][0]), b = int32(amounts[i][1]), c = int32(amounts[i][2]);
                player->CastCustomSpell(player, spell, &a, &b, &c, true);
                aura = player->GetAura(spell);
            }
            if (aura)
                for (uint8 effect = 0; effect < MAX_SPELL_EFFECTS; ++effect)
                    if (AuraEffect* value = aura->GetEffect(effect))
                        if (value->GetAmount() != int32(amounts[i][effect]))
                            value->ChangeAmount(int32(amounts[i][effect]));
        }
        else
            player->RemoveAurasDueToSpell(spell);
    }
    if (bonuses.armorResistance)
    {
        if (Aura* aura = player->GetAura(EnduranceSpell))
            aura->GetEffect(EFFECT_0)->ChangeAmount(int32(bonuses.armorResistance));
        else
        {
            int32 const amount = int32(bonuses.armorResistance);
            player->CastCustomSpell(player, EnduranceSpell, &amount, nullptr, nullptr, true);
        }
    }
    else
        player->RemoveAurasDueToSpell(EnduranceSpell);
    for (uint32 spell : {ResolveSpell, ResolveSnareSpell})
        if (bonuses.controlDuration)
        {
            if (!player->HasAura(spell))
                player->AddAura(spell, player);
        }
        else
            player->RemoveAurasDueToSpell(spell);
    player->RemoveAurasDueToSpell(AdversitySpell);
    for (uint8 id = 0; id < uint8(Id::Count); ++id)
    {
        uint32 const spell = ActiveSpellBase + id;
        if (state.active & (uint32(1) << id))
        {
            if (!player->HasAura(spell))
                player->AddAura(spell, player);
        }
        else
            player->RemoveAurasDueToSpell(spell);
    }
    state.reconciling = false;
}

void LevelingChallengeMgr::OnLogin(Player* player)
{
    State& state = player->GetLevelingChallengeState();
    if (state.corrupt)
    {
        Notify(player, "Your challenge record could not be read. Restrictions are locked; contact an administrator.");
        return;
    }
    if (state.progress.count("hunterEncounter"))
    {
        Forfeit(player, Bit(Id::Hunted), "Leaving an active hunter encounter forfeited The Hunted for this campaign.");
        state.progress.erase("hunterEncounter");
    }
    Reconcile(player);
    if (state.transitionPending)
        Notify(player, "Choose and begin your next campaign in /oaths before gaining more XP.");
}

void LevelingChallengeMgr::OnLogout(Player* player)
{
    if (player->GetLevelingChallengeState().hunterGuid)
        Forfeit(player, Bit(Id::Hunted), "Leaving an active hunter encounter forfeits The Hunted for this campaign.");
    RemoveHunter(player);
    // OnPlayerBeforeLogout runs before the native atomic character/inventory save.
}

void LevelingChallengeMgr::OnTeleport(Player* player)
{
    State& state = player->GetLevelingChallengeState();
    if (state.hunterGuid || state.progress.count("hunterEncounter"))
        Forfeit(player, Bit(Id::Hunted), "Leaving an active hunter encounter forfeited The Hunted for this campaign.");
    RemoveHunter(player);
}

void LevelingChallengeMgr::OnDeath(Player* player)
{
    BeginActivity(player);
    State& state = player->GetLevelingChallengeState();
    if (state.deathHandled || state.corrupt || state.campaign >= CampaignCount)
        return;
    state.deathHandled = true;
    if (IsActive(player, Id::Unfallen))
    {
        Campaign& campaign = state.campaigns[state.campaign];
        campaign.failed |= Bit(Id::Unfallen);
        campaign.eligible &= ~Bit(Id::Unfallen);
        state.active &= ~Bit(Id::Unfallen);
        ++state.revision;
        state.dirty = true;
        Notify(player, "Death failed Oath of the Unfallen for this campaign. Your other challenges continue.");
    }
}

void LevelingChallengeMgr::HunterDefeat(Player* player)
{
    State& state = player->GetLevelingChallengeState();
    if (!IsActive(player, Id::Hunted) || state.corrupt || state.campaign >= CampaignCount)
        return;
    Campaign& campaign = state.campaigns[state.campaign];
    ++campaign.hunterDefeats;
    if (campaign.hunterDefeats >= _hunterMaxDefeats)
    {
        campaign.failed |= Bit(Id::Hunted);
        campaign.eligible &= ~Bit(Id::Hunted);
        state.active &= ~Bit(Id::Hunted);
        Notify(player, "The hunters defeated you too often: The Hunted failed for this campaign.");
    }
    else
        Notify(player, Acore::StringFormat("Hunter defeat {}/{}. Your other challenges continue.",
            campaign.hunterDefeats, _hunterMaxDefeats));
    ++state.revision;
    state.dirty = true;
}

void LevelingChallengeMgr::Update(Player* player, uint32 diff)
{
    State& state = player->GetLevelingChallengeState();
    if (!state.loaded || state.corrupt || !player->IsInWorld())
        return;
    if (player->IsAlive() && !player->HasAura(27827))
        state.deathHandled = false;
    state.auditTimer += diff;
    if (state.auditTimer >= 1000)
    {
        state.auditTimer = 0;
        Reconcile(player);
        if (IsActive(player, Id::Underdog))
            for (uint8 slot = EQUIPMENT_SLOT_START; slot < EQUIPMENT_SLOT_END; ++slot)
                if (!CanEquip(player, player->GetItemByPos(INVENTORY_SLOT_BAG_0, slot), slot, false))
                    Forfeit(player, Bit(Id::Underdog), "Prohibited scripted equipment forfeited Underdog eligibility.");
    }
    if (IsActive(player, Id::Hunted) && !state.transitionPending)
    {
        uint64 const now = uint64(GameTime::GetGameTime().count());
        if (!state.progress.count("hunterDue"))
        {
            state.progress["hunterDue"] = now + urand(_hunterMinSeconds, _hunterMaxSeconds);
            state.dirty = true;
        }
        if (!state.hunterGuid && state.progress["hunterDue"] <= now && HunterLocation(player))
        {
            if (!state.progress.count("hunterWarning"))
            {
                Notify(player, "You feel that you are being watched.");
                state.progress["hunterWarning"] = now + 10;
                state.dirty = true;
            }
            else if (state.progress["hunterWarning"] <= now)
            {
                for (uint8 attempt = 0; attempt < 6; ++attempt)
                {
                    Position pos = player->GetRandomNearPosition(frand(18.0f, 25.0f));
                    float const height = player->GetMap()->GetHeight(pos);
                    if (!std::isfinite(height) || height <= INVALID_HEIGHT || std::abs(height - pos.GetPositionZ()) > 5)
                        continue;
                    pos.m_positionZ = height;
                    PathGenerator path(player);
                    path.SetPathLengthLimit(60.0f);
                    if (!path.CalculatePath(pos.GetPositionX(), pos.GetPositionY(), height)
                        || !(path.GetPathType() & PATHFIND_NORMAL)
                        || (path.GetPathType() & (PATHFIND_NOPATH | PATHFIND_INCOMPLETE | PATHFIND_SHORTCUT)))
                        continue;
                    uint32 const entry = HunterBase + urand(0, 2);
                    if (TempSummon* hunter = player->SummonCreature(entry, pos, TEMPSUMMON_TIMED_DESPAWN,
                        120000, 0, nullptr, true))
                    {
                        state.hunterGuid = hunter->GetGUID().GetRawValue();
                        state.activeHunterEntry = entry;
                        state.progress["hunterEncounter"] = 1;
                        hunter->AI()->SetGUID(player->GetGUID());
                        hunter->AI()->AttackStart(player);
                        break;
                    }
                }
                state.progress["hunterDue"] = now + urand(_hunterMinSeconds, _hunterMaxSeconds);
                state.progress.erase("hunterWarning");
                state.dirty = true;
            }
        }
        if (state.hunterGuid && !player->GetMap()->GetCreature(ObjectGuid(state.hunterGuid)))
        {
            state.hunterGuid = 0;
            state.progress.erase("hunterEncounter");
            state.dirty = true;
        }
    }
    else if (state.hunterGuid)
        RemoveHunter(player);
    // End-of-update saves run after complete inventory, loot and trade operations, never mid-transaction.
    if (state.dirty && !state.naturalLevel)
    {
        player->SaveToDB(false, false);
        state.dirty = false;
    }
}
