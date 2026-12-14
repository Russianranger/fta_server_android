/*
    Copyright (C) 2016+ AzerothCore <www.azerothcore.org>, released under GNU AGPL v3 license: https://github.com/azerothcore/azerothcore-wotlk/blob/master/LICENSE-AGPL3
*/

#include "IndividualProgression.h"
#include "AchievementMgr.h"
#include "GameTime.h"
#include "Item.h"
#include "Mail.h"
#include "naxxramas_40.h"
#include "ReputationMgr.h"
#include "StringConvert.h"
#include <algorithm>
#include <array>
#include <sstream>

namespace
{
constexpr char const* IPP_STATE_TABLE = "custom_ip_progression_state_zz_custom";
constexpr uint32 ProgressionScrollPostmaster = 34337;
constexpr char const* IPP_ACHIEVEMENT_BACKUP_TABLE = "custom_ip_progression_achievement_backup_zz_custom";

std::unordered_map<uint32, ProgressionState> const ProgressionBossMap =
{
    { RAGNAROS,     PROGRESSION_MOLTEN_CORE    },
    { ONYXIA_40,    PROGRESSION_ONYXIA         },
    { NEFARIAN,     PROGRESSION_BLACKWING_LAIR },
    { CTHUN,        PROGRESSION_AQ             },
    { KELTHUZAD_40, PROGRESSION_NAXX40         },
    { MALCHEZAAR,   PROGRESSION_TBC_TIER_1     },
    { KAELTHAS,     PROGRESSION_TBC_TIER_2     },
    { ILLIDAN,      PROGRESSION_TBC_TIER_4     },
    { KILJAEDEN,    PROGRESSION_TBC_TIER_5     },
    { KELTHUZAD,    PROGRESSION_WOTLK_TIER_1   },
    { YOGGSARON,    PROGRESSION_WOTLK_TIER_2   },
    { ANUBARAK,     PROGRESSION_WOTLK_TIER_3   },
    { LICH_KING,    PROGRESSION_WOTLK_TIER_4   },
    { HALION,       PROGRESSION_WOTLK_TIER_5   }
};

struct ProgressionBossAchievement
{
    uint32 CreatureEntry;
    uint16 AchievementId;
    ProgressionState State;
};

std::array<ProgressionBossAchievement, 25> const ProgressionBossAchievements =
{{
    { RAGNAROS,     RAGNAROS_KILL,            PROGRESSION_MOLTEN_CORE    },
    { ONYXIA_40,    ONYXIA_KILL,              PROGRESSION_ONYXIA         },
    { NEFARIAN,     NEFARIAN_KILL,            PROGRESSION_BLACKWING_LAIR },
    { CTHUN,        C_THUN_KILL,              PROGRESSION_AQ             },
    { KELTHUZAD_40, KEL_THUZAD_40_KILL,       PROGRESSION_NAXX40         },
    { MALCHEZAAR,   MALCHEZAAR_KILL,          PROGRESSION_TBC_TIER_1     },
    { KAELTHAS,     KAEL_THAS_KILL,           PROGRESSION_TBC_TIER_2     },
    { ILLIDAN,      ILLIDAN_KILL,             PROGRESSION_TBC_TIER_4     },
    { KILJAEDEN,    KIL_JAEDEN_KILL,          PROGRESSION_TBC_TIER_5     },
    { KELTHUZAD,    KEL_THUZAD_10_KILL,       PROGRESSION_WOTLK_TIER_1   },
    { KELTHUZAD,    KEL_THUZAD_KILL,          PROGRESSION_WOTLK_TIER_1   },
    { YOGGSARON,    YOGG_SARON_10_KILL,       PROGRESSION_WOTLK_TIER_2   },
    { YOGGSARON,    YOGG_SARON_25_KILL,       PROGRESSION_WOTLK_TIER_2   },
    { ANUBARAK,     ANUB_ARAK_KILL,           PROGRESSION_WOTLK_TIER_3   },
    { ANUBARAK,     ANUB_ARAK_10_KILL,        PROGRESSION_WOTLK_TIER_3   },
    { ANUBARAK,     ANUB_ARAK_HEROIC_10_KILL, PROGRESSION_WOTLK_TIER_3   },
    { ANUBARAK,     ANUB_ARAK_HEROIC_25_KILL, PROGRESSION_WOTLK_TIER_3   },
    { LICH_KING,    LICH_KING_10_KILL,        PROGRESSION_WOTLK_TIER_4   },
    { LICH_KING,    LICH_KING_KILL,           PROGRESSION_WOTLK_TIER_4   },
    { LICH_KING,    LICH_KING_HEROIC_10_KILL, PROGRESSION_WOTLK_TIER_4   },
    { LICH_KING,    LICH_KING_HEROIC_25_KILL, PROGRESSION_WOTLK_TIER_4   },
    { HALION,       HALION_KILL,             PROGRESSION_WOTLK_TIER_5   },
    { HALION,       HALION_10_KILL,          PROGRESSION_WOTLK_TIER_5   },
    { HALION,       HALION_HEROIC_10_KILL,    PROGRESSION_WOTLK_TIER_5   },
    { HALION,       HALION_HEROIC_25_KILL,    PROGRESSION_WOTLK_TIER_5   }
}};

bool RewardProgressionQuest(Player* player, uint32 questId)
{
    if (player->IsQuestRewarded(questId))
        return true;

    Quest const* quest = sObjectMgr->GetQuestTemplate(questId);
    if (!quest || player->IsBeingTeleportedFar())
        return false;

    player->AddQuest(quest, nullptr);
    player->CompleteQuest(questId);
    // Tracking quests reward themselves in CompleteQuest. Do not reward them twice.
    if (!player->IsQuestRewarded(questId) && player->GetQuestStatus(questId) == QUEST_STATUS_COMPLETE)
        player->RewardQuest(quest, 0, player, false, false);

    return player->IsQuestRewarded(questId);
}

bool HasSongOfVictoryQuestCredit(Player* player)
{
    return player &&
        player->IsQuestRewarded(QUEST_CRUSH_DAWNBLADE) &&
        player->IsQuestRewarded(QUEST_GREENGILL_COAST) &&
        player->IsQuestRewarded(QUEST_ENEMY_AT_BAY);
}

uint32 GetCompletedAchievementDate(Player* player, uint16 achievementId)
{
    if (!player || !achievementId)
        return 0;

    CompletedAchievementMap const& completed = player->GetAchievementMgr()->GetCompletedAchievements();
    CompletedAchievementMap::const_iterator iter = completed.find(achievementId);
    if (iter != completed.end())
        return uint32(iter->second.date);

    QueryResult result = CharacterDatabase.Query(
        "SELECT `date` FROM `character_achievement` WHERE `guid` = {} AND `achievement` = {}",
        player->GetGUID().GetCounter(), achievementId);

    return result ? (*result)[0].Get<uint32>() : 0;
}
}

IndividualProgression* IndividualProgression::instance()
{
    static IndividualProgression instance;
    return &instance;
}

bool IndividualProgression::IsValidProgressionState(uint8 progressionLevel)
{
    return progressionLevel <= PROGRESSION_WOTLK_TIER_5 && progressionLevel != 11;
}

uint8 IndividualProgression::GetPlayerProgressionFromQuests(Player* player) const
{
    if (!player || !player->IsInWorld())
        return 0;

    uint8 progressionLevel = 0;
    for (uint8 i = PROGRESSION_MOLTEN_CORE; i <= PROGRESSION_WOTLK_TIER_5; ++i)
    {
        uint32 const PROGRESSION_QUEST = ProgressionQuestBase + i;
        if (player->GetQuestStatus(PROGRESSION_QUEST) == QUEST_STATUS_REWARDED)
            progressionLevel = i == 11 ? PROGRESSION_TBC_TIER_2 : i;
    }
    return progressionLevel;
}

uint8 IndividualProgression::GetStoredMaxProgression(Player* player) const
{
    if (!player)
        return 0;

    QueryResult result = CharacterDatabase.Query(
        "SELECT `max_progression` FROM `{}` WHERE `guid` = {}",
        IPP_STATE_TABLE, player->GetGUID().GetCounter());

    if (!result)
        return 0;

    uint8 progressionLevel = (*result)[0].Get<uint8>();
    return IsValidProgressionState(progressionLevel) ? progressionLevel : 0;
}

void IndividualProgression::SaveMaxProgression(Player* player, uint8 progressionLevel) const
{
    if (!player || !IsValidProgressionState(progressionLevel))
        return;

    CharacterDatabase.DirectExecute(
        "INSERT INTO `{}` (`guid`, `max_progression`) VALUES ({}, {}) "
        "ON DUPLICATE KEY UPDATE `max_progression` = GREATEST(`max_progression`, VALUES(`max_progression`))",
        IPP_STATE_TABLE, player->GetGUID().GetCounter(), progressionLevel);
}

uint8 IndividualProgression::GetPendingProgression(Player* player) const
{
    if (!player)
        return 0;

    auto* statement = CharacterDatabase.GetPreparedStatement(CHAR_SEL_IPP_PENDING_PROGRESSION);
    statement->SetData(0, player->GetGUID().GetCounter());
    PreparedQueryResult result = CharacterDatabase.Query(statement);
    if (!result)
        return 0;

    uint8 const progressionLevel = (*result)[0].Get<uint8>();
    return IsValidProgressionState(progressionLevel) ? progressionLevel : 0;
}

void IndividualProgression::SavePendingProgression(Player* player, uint8 progressionLevel) const
{
    if (!player || !progressionLevel || !IsValidProgressionState(progressionLevel))
        return;

    auto* statement = CharacterDatabase.GetPreparedStatement(CHAR_INS_IPP_PENDING_PROGRESSION);
    statement->SetData(0, player->GetGUID().GetCounter());
    statement->SetData(1, progressionLevel);
    // Commit the credit before attempting the quest, so a failed reward cannot lose it.
    CharacterDatabase.DirectExecute(statement);
}

void IndividualProgression::ClearPendingProgression(Player* player, uint8 progressionLevel,
    CharacterDatabaseTransaction transaction) const
{
    if (!player)
        return;

    auto* statement = CharacterDatabase.GetPreparedStatement(CHAR_DEL_IPP_PENDING_PROGRESSION);
    statement->SetData(0, player->GetGUID().GetCounter());
    statement->SetData(1, progressionLevel);
    if (transaction)
        transaction->Append(statement);
    else
        CharacterDatabase.DirectExecute(statement);
}

void IndividualProgression::MailProgressionScrolls(Player* player, uint8 progressionLevel) const
{
    if (!enabled || !player || !player->IsInWorld() || !player->GetSession() || !progressionLevel
        || !IsValidProgressionState(progressionLevel) || !sIndividualProgression->isNormalAccount(player))
        return;

    uint32 const itemEntry = ProgressionScrollItemBase + progressionLevel;
    ItemTemplate const* itemTemplate = sObjectMgr->GetItemTemplate(itemEntry);
    if (!itemTemplate || itemTemplate->GetMaxStackSize() < ProgressionScrollCount
        || !itemTemplate->HasFlag(ITEM_FLAG_IS_BOUND_TO_ACCOUNT) || player->GetItemCount(itemEntry, true))
        return;

    // MailDraft adds online mail immediately, before its database transaction completes.
    for (Mail const* mail : player->GetMails())
        if (mail->state != MAIL_STATE_DELETED && mail->expire_time > GameTime::GetGameTime().count())
            for (MailItemInfo const& attachment : mail->items)
                if (attachment.item_template == itemEntry)
                    return;

    auto* statement = CharacterDatabase.GetPreparedStatement(CHAR_SEL_IPP_PROGRESSION_SCROLL_MAIL);
    statement->SetData(0, player->GetGUID().GetCounter());
    statement->SetData(1, itemEntry);
    PreparedQueryResult result = CharacterDatabase.Query(statement);
    // A query failure must not create replacements when the existing mail is unknown.
    if (!result || (*result)[0].Get<uint64>())
        return;

    Item* item = Item::CreateItem(itemEntry, ProgressionScrollCount, player);
    if (!item)
        return;
    item->SetBinding(true);

    CharacterDatabaseTransaction transaction = CharacterDatabase.BeginTransaction();
    item->SaveToDB(transaction);
    MailDraft draft(itemTemplate->Name1,
        "Enclosed are 100 scrolls to share with characters on your account. Send them by mail, "
        "then use a scroll to advance their progression. Your character level will not change.");
    draft.AddItem(item);
    draft.SendMailTo(transaction, MailReceiver(player), MailSender(MAIL_CREATURE, ProgressionScrollPostmaster));
    CharacterDatabase.CommitTransaction(transaction);
}

void IndividualProgression::ReplenishProgressionScrolls(Player* player) const
{
    if (!enabled || !player || !player->IsInWorld())
        return;
    uint8 progressionLevel = std::max(GetPlayerProgressionFromQuests(player), GetStoredMaxProgression(player));
    if (progressionLimit > 0 && progressionLevel > progressionLimit)
        progressionLevel = uint8(progressionLimit);
    if (progressionLevel == 11)
        progressionLevel = PROGRESSION_TBC_TIER_2;
    MailProgressionScrolls(player, progressionLevel);
}

void IndividualProgression::PreserveProgressionAchievements(Player* player, uint8 currentState, uint8 targetState) const
{
    if (!player || !player->IsInWorld() || targetState >= currentState)
        return;

    ObjectGuid::LowType playerGuid = player->GetGUID().GetCounter();

    for (auto const& milestone : ProgressionBossAchievements)
    {
        if (milestone.State <= targetState || milestone.State > currentState)
            continue;

        uint16 const achievementId = milestone.AchievementId;
        if (!player->HasAchieved(achievementId))
            continue;

        uint32 achievementDate = GetCompletedAchievementDate(player, achievementId);
        CharacterDatabase.DirectExecute(
            "INSERT INTO `{}` (`guid`, `achievement`, `date`) VALUES ({}, {}, {}) "
            "ON DUPLICATE KEY UPDATE `date` = IF(`date` = 0 OR (VALUES(`date`) <> 0 AND VALUES(`date`) < `date`), VALUES(`date`), `date`)",
            IPP_ACHIEVEMENT_BACKUP_TABLE, playerGuid, achievementId, achievementDate);

        player->GetAchievementMgr()->RemoveCompletedAchievement(achievementId);
    }
}

void IndividualProgression::RestoreProgressionAchievements(Player* player, uint8 targetState) const
{
    if (!player || !player->IsInWorld())
        return;

    ObjectGuid::LowType playerGuid = player->GetGUID().GetCounter();

    for (auto const& milestone : ProgressionBossAchievements)
    {
        uint16 const achievementId = milestone.AchievementId;
        if (milestone.State > targetState || player->HasAchieved(achievementId))
            continue;

        QueryResult result = CharacterDatabase.Query(
            "SELECT `date` FROM `{}` WHERE `guid` = {} AND `achievement` = {}",
            IPP_ACHIEVEMENT_BACKUP_TABLE, playerGuid, achievementId);

        if (!result)
            continue;

        uint32 achievementDate = (*result)[0].Get<uint32>();
        if (!achievementDate)
            achievementDate = uint32(GameTime::GetGameTime().count());

        AchievementEntry const* achievement = sAchievementStore.LookupEntry(achievementId);
        if (!achievement)
            continue;

        player->GetAchievementMgr()->RestoreCompletedAchievement(achievement, achievementDate);
        CharacterDatabase.DirectExecute(
            "REPLACE INTO `character_achievement` (`guid`, `achievement`, `date`) VALUES ({}, {}, {})",
            playerGuid, achievementId, achievementDate);
    }
}

bool IndividualProgression::SetProgressionState(Player* player, uint8 progressionLevel, bool preserveAchievements /*= true*/)
{
    if (!player || !player->IsInWorld() || player->IsBeingTeleportedFar()
        || !IsValidProgressionState(progressionLevel))
        return false;

    if (progressionLevel && !sObjectMgr->GetQuestTemplate(ProgressionQuestBase + progressionLevel))
        return false;

    uint8 const currentState = GetPlayerProgressionFromQuests(player);
    uint8 const pendingState = GetPendingProgression(player);

    ForceUpdateProgressionState(player, static_cast<ProgressionState>(progressionLevel));
    if (GetPlayerProgressionFromQuests(player) != progressionLevel)
        return false;

    SaveMaxProgression(player, std::max({ currentState, progressionLevel, pendingState }));
    // An explicit stage choice cancels unconsumed credit, including a deliberate rewind.
    ClearPendingProgression(player, PROGRESSION_WOTLK_TIER_5);

    if (preserveAchievements && progressionLevel < currentState)
        PreserveProgressionAchievements(player, currentState, progressionLevel);

    if (preserveAchievements && progressionLevel > currentState)
        RestoreProgressionAchievements(player, progressionLevel);

    CheckAdjustments(player);
    checkIPPhasing(player, player->GetAreaId());
    NotifyProgressionChanged(player);
    return true;
}

bool IndividualProgression::hasPassedProgression(Player* player, ProgressionState state) const
{
    if (!enabled || !state || !player || !player->IsInWorld())
        return false;

    if (progressionLimit && (state > progressionLimit))
        return false;

    return sIndividualProgression->GetPlayerProgressionFromQuests(player) >= state;
}

bool IndividualProgression::isBeforeProgression(Player* player, ProgressionState state)
{
    if (!state || !player || !player->IsInWorld())
        return false;

    return sIndividualProgression->GetPlayerProgressionFromQuests(player) < state;
}

void IndividualProgression::UpdateProgressionState(Player* player, ProgressionState newState) const
{
    if (!enabled || !newState || !IsValidProgressionState(newState) || !player || !player->IsInWorld())
        return;

    if (progressionLimit > 0 && newState > progressionLimit)
        return;

    uint8 const currentState = GetPlayerProgressionFromQuests(player);
    if (newState <= currentState)
        return;

    SavePendingProgression(player, newState);
    uint32 const targetQuest = ProgressionQuestBase + newState;
    if (!sObjectMgr->GetQuestTemplate(targetQuest))
    {
        LOG_ERROR("module", "IndividualProgression: missing hidden quest {}; retained credit for player {}.",
            targetQuest, player->GetGUID().ToString());
        return;
    }

    for (uint8 i = currentState + 1; i <= newState; ++i)
        if (IsValidProgressionState(i))
            RewardProgressionQuest(player, ProgressionQuestBase + i);

    uint8 const reachedState = GetPlayerProgressionFromQuests(player);
    if (reachedState <= currentState)
        return;

    SaveMaxProgression(player, reachedState);
    MailProgressionScrolls(player, reachedState);
    CheckAdjustments(player);
    sIndividualProgression->checkIPPhasing(player, player->GetAreaId());
    NotifyProgressionChanged(player);
}

void IndividualProgression::ForceUpdateProgressionState(Player* player, ProgressionState newState)
{
    if (!player || !player->IsInWorld() || player->IsBeingTeleportedFar() || !IsValidProgressionState(newState))
        return;

    // Establish the target before removing the old stage. A rejected reward must preserve it.
    if (newState && !RewardProgressionQuest(player, ProgressionQuestBase + newState))
        return;

    for (uint8 i = PROGRESSION_MOLTEN_CORE; i <= newState; ++i)
        if (IsValidProgressionState(i))
            RewardProgressionQuest(player, ProgressionQuestBase + i);

    bool removedQuest = false;
    for (uint8 i = PROGRESSION_MOLTEN_CORE; i <= PROGRESSION_WOTLK_TIER_5; ++i)
    {
        uint32 const questId = ProgressionQuestBase + i;
        if ((i > newState || !IsValidProgressionState(i)) && player->IsQuestRewarded(questId))
        {
            player->RemoveRewardedQuest(questId);
            removedQuest = true;
        }
    }
    if (removedQuest)
        player->SaveToDB(false, false);
}

void IndividualProgression::CheckAdjustments(Player* player) const
{
    if (!enabled || !player || !player->IsInWorld())
        return;

    player->RemoveAura(HP_AURA_SPELL);
    player->RemoveAura(ABSORB_SPELL);
}

float IndividualProgression::ComputeVanillaAdjustment(uint8 playerLevel, float configAdjustmentValue)
{
    float adjustmentApplyPercent = (float(playerLevel) - 10.0f) / 50.0f;
    return playerLevel > 10 ? 1.0f - ((1.0f - configAdjustmentValue) * adjustmentApplyPercent) : 1;
}

// Return the highest progression level achieved by an account
uint8 IndividualProgression::GetAccountProgression(uint32 accountId)
{
    uint8 progressionLevel = 0;

    uint32 minQuest = ProgressionQuestBase + PROGRESSION_MOLTEN_CORE;
    uint32 maxQuest = ProgressionQuestBase + PROGRESSION_WOTLK_TIER_5;

    // Query rewarded hidden progression quests for all characters on the account
    QueryResult result = CharacterDatabase.Query(
        "SELECT cc.quest FROM character_queststatus_rewarded cc JOIN characters c ON cc.guid = c.guid WHERE c.account = {} AND cc.quest BETWEEN {} AND {};",
        accountId, minQuest, maxQuest);

    if (result)
    {
        do
        {
            uint32 questId = (*result)[0].Get<uint32>();
            uint8 const savedLevel = static_cast<uint8>(questId - ProgressionQuestBase);
            uint8 const level = savedLevel == 11 ? PROGRESSION_TBC_TIER_2 : savedLevel;
            if (level > progressionLevel)
                progressionLevel = level;
        } while (result->NextRow());
    }
    return progressionLevel;
}

void IndividualProgression::UpdateRNDbotSpells(Player* player)
{
    if (!player || !player->IsInWorld())
        return;

    if (!sIndividualProgression->isBotAccount(player))
        return;

    switch (player->getClass())
    {
    case CLASS_WARLOCK:
        if (player->GetLevel() >= 40 && !player->HasSpell(7584)) // Summon Felsteed
            player->learnSpell(7584, false);
        break;
    case CLASS_PALADIN:
        if (player->GetLevel() >= 40 && !player->HasSpell(13819)) // Summon Warhorse
            player->learnSpell(13819, false);
        break;
    case CLASS_DRUID:
        if (player->GetLevel() >= 10 && !player->HasSpell(18960)) // Teleport: Moonglade
            player->learnSpell(18960, false);
        if (player->GetLevel() >= 16 && !player->HasSpell(1066)) // Aquatic Form
            player->learnSpell(1066, false);
        break;
    default:
        return;
    }
}

void IndividualProgression::UpdateAccountReputation(uint32 factionId, uint32 accountId, Player* player)
{
    if (!factionId || !accountId || !player || !player->IsInWorld())
        return;

    Group* group = player->GetGroup();
    uint32 account = player->GetSession()->GetAccountId();
    std::string factionName = sFactionStore.LookupEntry(factionId)->name[0];

    if (!group)
        return;

    if (player->GetReputationRank(factionId) < REP_NEUTRAL) // don't increase rep unless the player is at least neutral with the faction
        return;

    uint32 curRep = player->GetReputationMgr().GetReputation(factionId);
    uint32 newRep = 0;

    for (GroupReference* itr = group->GetFirstMember(); itr; itr = itr->next())
    {
        Player* member = itr->GetSource();
        if (!member || member->GetSession()->GetAccountId() != accountId)
            continue;

        if (member->GetReputationRank(factionId) < REP_NEUTRAL)
            continue;

        uint32 repAmount = member->GetReputationMgr().GetReputation(factionId);

        if (repAmount > newRep)
            newRep = repAmount;
    }

    ChatHandler(player->GetSession()).PSendSysMessage("Current {} Rep = {} ({})", factionId, curRep, factionName);
    ChatHandler(player->GetSession()).PSendSysMessage("Highest {} Rep = {} ({})", factionId, newRep, factionName);

    if (newRep > curRep)
    {
        uint32 addRep = newRep - curRep;

        player->GetReputationMgr().ModifyReputation(sFactionStore.LookupEntry(factionId), addRep);
        // ChatHandler(player->GetSession()).PSendSysMessage("Reputation with {} increased by {}.", factionName, addRep);
    }
}

void IndividualProgression::UpdateGroupAttunement(Player* player, std::string location)
{
    if (!player || !player->IsInWorld() )
        return;

    if (location.empty())
        return;

    Group* group = player->GetGroup();

    if (!group)
        return;

    if (location == "onyxia40" || location == "onyxia")
    {
        if (player->HasItemCount(ITEM_DRAKEFIRE_AMULET))
        {
            for (GroupReference* itr = group->GetFirstMember(); itr; itr = itr->next())
            {
                Player* member = itr->GetSource();
                if (!member || sIndividualProgression->isBotAccount(member))
                    continue;

                if (!member->HasItemCount(ITEM_DRAKEFIRE_AMULET))
                {
                    if (member->HasItemCount(ITEM_DRAKEFIRE_AMULET, 1, true))
                    {
                        ChatHandler(player->GetSession()).PSendSysMessage("|cff00ffff{}|r has the Drakefire Amulet in their bank.", member->GetName());
                        continue;
                    }

                    member->AddItem(ITEM_DRAKEFIRE_AMULET, 1);
                    ChatHandler(player->GetSession()).PSendSysMessage("|cff00ffff{}|r received the Drakefire Amulet.", member->GetName());
                }
            }
            return;
        }
        else
        {
            ChatHandler(player->GetSession()).PSendSysMessage("You must have the Drakefire Amulet in your inventory to use this command.");
            return;
        }
    }
    else if (location == "bt" || location == "blacktemple")
    {
        if (player->HasItemCount(ITEM_MEDALLION_OF_KARABOR) || player->HasItemCount(ITEM_BLESSED_MEDALLION_OF_KARABOR))
        {
            for (GroupReference* itr = group->GetFirstMember(); itr; itr = itr->next())
            {
                Player* member = itr->GetSource();
                if (!member || sIndividualProgression->isBotAccount(member))
                    continue;

                if (member->GetLevel() < 70)
                {
                    ChatHandler(player->GetSession()).PSendSysMessage("|cff00ffff{}|r needs to be at least level 70.", member->GetName());
                    continue;
                }

                if (isBeforeProgression(member, PROGRESSION_TBC_TIER_2))
                {
                    ChatHandler(player->GetSession()).PSendSysMessage(
                        "|cff00ffff{}|r needs to have progression level 10 (Hyjal / Black Temple).", member->GetName());
                    continue;
                }

                if (!member->HasItemCount(ITEM_MEDALLION_OF_KARABOR) && !member->HasItemCount(ITEM_BLESSED_MEDALLION_OF_KARABOR))
                {
                    if (member->HasItemCount(ITEM_MEDALLION_OF_KARABOR, 1, true) || member->HasItemCount(ITEM_BLESSED_MEDALLION_OF_KARABOR, 1, true))
                    {
                        ChatHandler(player->GetSession()).PSendSysMessage("|cff00ffff{}|r has the Medallion of Karabor in their bank.", member->GetName());
                        continue;
                    }

                    member->AddItem(ITEM_MEDALLION_OF_KARABOR, 1);
                    ChatHandler(player->GetSession()).PSendSysMessage("|cff00ffff{}|r received the Medallion of Karabor.", member->GetName());
                }
            }
            return;
        }
        else
        {
            ChatHandler(player->GetSession()).PSendSysMessage("You must have the Medallion of Karabor in your inventory to use this command.");
            return;
        }
    }
}

void IndividualProgression::LoadCustomProgressionEntries(std::string const& customProgressionString)
{
    std::string delimitedValue;
    std::stringstream customProgressionStream(customProgressionString);
    while (std::getline(customProgressionStream, delimitedValue, ','))
    {
        std::string pairOne, pairTwo, extra;
        std::stringstream progressionPairStream(delimitedValue);
        progressionPairStream >> pairOne >> pairTwo;
        auto creatureEntry = Acore::StringTo<uint32>(pairOne);
        auto progressionValue = Acore::StringTo<uint32>(pairTwo);
        if (!creatureEntry || !*creatureEntry || !progressionValue
            || *progressionValue > PROGRESSION_WOTLK_TIER_5
            || !IsValidProgressionState(static_cast<uint8>(*progressionValue)) || (progressionPairStream >> extra))
        {
            LOG_ERROR("module", "IndividualProgression: invalid CustomProgression pair '{}'; expected creature stage.",
                delimitedValue);
            continue;
        }
        sIndividualProgression->customProgressionMap[*creatureEntry] = static_cast<uint8>(*progressionValue);
    }
}

bool IndividualProgression::hasCustomProgressionValue(uint32 creatureEntry)
{
    if (!creatureEntry)
        return false;

    if (customProgressionMap.empty())
        return false;

    return (customProgressionMap.find(creatureEntry) != customProgressionMap.end());
}

bool IndividualProgression::isAttuned(Player* player)
{
    if (!player || !player->IsInWorld())
        return false;

    // Repeat access: once the player has entered or cleared Naxx40, do not make
    // later progression tiers shut the old 40-man door in their face.
    if (player->GetQuestStatus(NAXX40_ENTRANCE_FLAG) == QUEST_STATUS_REWARDED)
        return true;

    if (hasPassedProgression(player, PROGRESSION_NAXX40))
        return true;

    if ((player->GetQuestStatus(NAXX40_ATTUNEMENT_1) == QUEST_STATUS_REWARDED) ||
        (player->GetQuestStatus(NAXX40_ATTUNEMENT_2) == QUEST_STATUS_REWARDED) ||
        (player->GetQuestStatus(NAXX40_ATTUNEMENT_3) == QUEST_STATUS_REWARDED))
        return true;

    return false;
}

bool IndividualProgression::isExcludedAccount(Player* player)
{
    if (!player)
        return false;

    std::string accountName;
    bool accountNameFound = AccountMgr::GetName(player->GetSession()->GetAccountId(), accountName);
    std::regex excludedAccountsRegex(sIndividualProgression->excludedAccountsRegex);

    return (accountNameFound && std::regex_match(accountName, excludedAccountsRegex));
}

bool IndividualProgression::isBotAccount(Player* player)
{
    if (!player)
        return false;

    std::string accountName;
    bool accountNameFound = AccountMgr::GetName(player->GetSession()->GetAccountId(), accountName);
    std::regex botAccountsRegex(sIndividualProgression->botAccountsRegex);

    return (accountNameFound && std::regex_match(accountName, botAccountsRegex));
}

bool IndividualProgression::isNormalAccount(Player* player)
{
    if (!player)
        return false;

    if (sIndividualProgression->isExcludedAccount(player) || sIndividualProgression->isBotAccount(player))
        return false;

    return true;
}

bool IndividualProgression::isPlayerInDungeonOrRaid(Player* player)
{
    if (!player || !player->IsInWorld())
        return false;

    Map const* map = player->GetMap();
    return (map && (map->IsDungeon() || map->IsRaid()));
}

void IndividualProgression::SyncBotsProgressionToLeader(Group* group)
{
    if (!group)
        return;

    ObjectGuid leaderGuid = group->GetLeaderGUID();
    if (!leaderGuid)
        return;

    Player* leader = ObjectAccessor::FindPlayer(leaderGuid);
    if (!leader || !isNormalAccount(leader))
        return;

    uint8 refProgress = GetPlayerProgressionFromQuests(leader);

    if (!refProgress)
        return;

    for (GroupReference* itr = group->GetFirstMember(); itr; itr = itr->next())
    {
        Player* member = itr->GetSource();
        if (!member || isNormalAccount(member))
            continue;

        ForceUpdateProgressionState(member, static_cast<ProgressionState>(refProgress));
    }
}

void IndividualProgression::checkIPPhasing(Player* player, uint32 newArea)
{
    if (!player || !player->IsInWorld())
        return;

    player->RemoveAura(IPP_PHASE);
    player->RemoveAura(IPP_PHASE_II);
    player->RemoveAura(IPP_PHASE_III);
    player->RemoveAura(IPP_PHASE_IV);
    player->RemoveAura(IPP_PHASE_V);
    player->RemoveAura(IPP_PHASE_VI);

    switch (newArea)
    {
    case AREA_DARKSHORE:
    case AREA_GROVE_OF_THE_ANCIENTS:
    case AREA_WILDBEND_RIVER:
    case AREA_TWILIGHT_VALE:
    case AREA_SCARAB_WALL:
    case AREA_SCARAB_DAIS:
        if (hasPassedProgression(player, PROGRESSION_PRE_AQ) && isBeforeProgression(player, PROGRESSION_AQ_WAR))
        {
            player->CastSpell(player, IPP_PHASE, true);
        }
        break;
    case AREA_SILITHUS:
        if (hasPassedProgression(player, PROGRESSION_PRE_AQ) && isBeforeProgression(player, PROGRESSION_AQ_WAR))
        {
            player->CastSpell(player, IPP_PHASE, true);
        }
        else if (hasPassedProgression(player, PROGRESSION_AQ_WAR))
        {
            player->CastSpell(player, IPP_PHASE_II, true);
        }
        break;
    case AREA_HIVE_ASHI:
    case AREA_HIVE_ZORA:
    case AREA_HIVE_REGAL:
        if (hasPassedProgression(player, PROGRESSION_PRE_AQ) && isBeforeProgression(player, PROGRESSION_AQ_WAR))
        {
            player->CastSpell(player, IPP_PHASE, true);
        }
        else if (hasPassedProgression(player, PROGRESSION_AQ_WAR))
        {
            player->CastSpell(player, IPP_PHASE_II, true);
        }
        break;
    case AREA_BOUGH_SHADOW:
    case AREA_SERADANE:
    case AREA_DREAM_BOUGH:
    case AREA_JADEMIR_LAKE:
    case AREA_TWILIGHT_GROVE:
        if (hasPassedProgression(player, PROGRESSION_ONYXIA))
        {
            player->CastSpell(player, IPP_PHASE, true);
        }
        break;
    case AREA_DUROTAR:
    case AREA_ROCKTUSK_FARM:
    case AREA_TIRISFAL_GLADES:
    case AREA_RUINS_OF_LORDAERON_B:
    case AREA_MULGORE:
    case AREA_VALLEY_OF_HEROES:
    case AREA_ELWYNN_FOREST:
    case AREA_DUN_MOROGH:
    case AREA_TELDRASSIL:
    case AREA_EASTERN_PLAGUELANDS:
    case AREA_PESTILENT_SCAR:
    case AREA_THE_MARRIS_STEAD:
    case AREA_CORINS_CROSSING:
    case AREA_BLASTED_LANDS:
    case AREA_RISE_OF_THE_DEFILER:
    case AREA_DREADMAUL_HOLD:
    case AREA_DREADMAUL_POST:
    case AREA_SERPENTS_COIL:
    case AREA_TANARIS:
    case AREA_GADGETZAN:
    case AREA_ABYSSAL_SANDS:
    case AREA_BROKEN_PILLAR:
    case AREA_WINTERSPRING:
    case AREA_TIMBERMAW_POST:
    case AREA_FROSTSABER_ROCK:
    case AREA_ICE_THISTLE_HILLS:
    case AREA_MAZTHORIL:
    case AREA_AZSHARA:
    case AREA_HALDARR_ENCAMPMENT:
    case AREA_THE_SHATTERED_STRAND:
    case AREA_SOUTHRIDGE_BEACH:
    case AREA_BURNING_STEPPES:
    case AREA_DRACO_DAR:
    case AREA_BLACKROCK_MOUNTAIN:
    case AREA_DREADMAUL_ROCK:
    case AREA_RUINS_OF_THAURISSAN:
        if (hasPassedProgression(player, PROGRESSION_AQ) && isBeforeProgression(player, PROGRESSION_NAXX40))
        {
            player->CastSpell(player, IPP_PHASE, true);
        }
        break;
    case AREA_ARGENT_TOURNAMENT_GROUNDS:
    case AREA_ARGENT_SUNREAVER_PAVILION:
    case AREA_ARGENT_SILVER_COVENANT_PAVILION:
    case AREA_THE_RING_OF_CHAMPIONS:
    case AREA_THE_ASPIRANTS_RING:
    case AREA_THE_ARGENT_VALIANTS_RING:
    case AREA_THE_ALLIANCE_VALIANTS_RING:
    case AREA_THE_HORDE_VALIANTS_RING:
    case AREA_ARGENT_PAVILION:
        if (hasPassedProgression(player, PROGRESSION_WOTLK_TIER_2))
        {
            player->CastSpell(player, IPP_PHASE, true);
        }
        break;
    case AREA_SUNWELL_PLATEAU:
    case AREA_SUNWELL_PLATEAU_B:
    case AREA_ISLE_OF_QUEL_DANAS:
    case AREA_MAGISTERS_TERRACE:
    case AREA_SHATTERED_SUN_STAGING:
    case AREA_SILVERMOONS_PRIDE:
    case AREA_SUNS_REACH_SANCTUM:
    case AREA_SUNS_REACH_HARBOR:
    case AREA_SUNS_REACH_ARMORY:
    case AREA_DAWNSTAR_VILLAGE:
    case AREA_THE_DAWNING_SQUARE:
        player->RemoveAura(SONG_OF_VICTORY);

        if (isBotAccount(player) || player->GetReputationRank(FACTION_SHATTERED_SUN) >= REP_REVERED)
        {
            player->CastSpell(player, IPP_PHASE_II, true);
            player->CastSpell(player, IPP_PHASE_III, true);
            player->CastSpell(player, IPP_PHASE_IV, true);

            if (isBotAccount(player) || HasSongOfVictoryQuestCredit(player))
            {
                player->CastSpell(player, SONG_OF_VICTORY, true);
            }
        }
        else if (player->GetReputationRank(FACTION_SHATTERED_SUN) >= REP_HONORED)
        {
            player->CastSpell(player, IPP_PHASE_II, true);
            player->CastSpell(player, IPP_PHASE_III, true);
            player->CastSpell(player, IPP_PHASE_VI, true);
        }
        else if (player->GetReputationRank(FACTION_SHATTERED_SUN) >= REP_FRIENDLY)
        {
            player->CastSpell(player, IPP_PHASE_II, true);
            player->CastSpell(player, IPP_PHASE_V, true);
            player->CastSpell(player, IPP_PHASE_VI, true);
        }
        else // if (player->GetReputationRank(FACTION_SHATTERED_SUN) < REP_FRIENDLY)
        {
            player->CastSpell(player, IPP_PHASE, true);
            player->CastSpell(player, IPP_PHASE_V, true);
            player->CastSpell(player, IPP_PHASE_VI, true);
        }
        break;
    case AREA_THE_DARK_PORTAL:
        if (hasPassedProgression(player, PROGRESSION_AQ) && isBeforeProgression(player, PROGRESSION_NAXX40))
        {
            player->CastSpell(player, IPP_PHASE, true);
        }
        else if (hasPassedProgression(player, PROGRESSION_NAXX40) && isBeforeProgression(player, PROGRESSION_PRE_TBC))
        {
            player->CastSpell(player, IPP_PHASE_II, true);
        }
        break;
    case AREA_PURGATION_ISLE:
        if (isBeforeProgression(player, PROGRESSION_AQ))
        {
            player->CastSpell(player, IPP_PHASE, true);
        }
        else if (hasPassedProgression(player, PROGRESSION_AQ))
        {
            player->CastSpell(player, IPP_PHASE_II, true);
        }
        break;
    case AREA_IRONTREE_WOOD:
        if (player->getClass() == CLASS_HUNTER && ((player->GetQuestStatus(QUEST_THE_ANCIENT_LEAF) == QUEST_STATUS_INCOMPLETE) || (player->GetQuestStatus(QUEST_THE_ANCIENT_LEAF) == QUEST_STATUS_REWARDED)))
        {
            player->CastSpell(player, IPP_PHASE, true);
        }
        break;
    case AREA_SHATTRATH_CITY:
        if (hasPassedProgression(player, PROGRESSION_TBC_TIER_4))
        {
            player->CastSpell(player, IPP_PHASE, true);
        }
        if (player->GetQuestStatus(QUEST_MANA_CELLS) == QUEST_STATUS_REWARDED)
        {
            player->CastSpell(player, IPP_PHASE_III, true);
        }
        break;
    case AREA_SILVERMOON_CITY:
        if (isBeforeProgression(player, PROGRESSION_TBC_TIER_4))
        {
            player->CastSpell(player, IPP_PHASE_II, true);
        }
        break;
    case AREA_FOREST_SONG:
        if (hasPassedProgression(player, PROGRESSION_PRE_TBC))
        {
            player->CastSpell(player, IPP_PHASE, true);
        }
        break;
    case AREA_STORMWIND_CITY:
        if (!hasPassedProgression(player, PROGRESSION_PRE_TBC))
        {
            player->CastSpell(player, IPP_PHASE_II, true);
        }
        else if (hasPassedProgression(player, PROGRESSION_TBC_TIER_5))
        {
            player->CastSpell(player, IPP_PHASE_III, true);
        }
        break;
    case AREA_ORGRIMMAR:
        if (hasPassedProgression(player, PROGRESSION_TBC_TIER_5))
        {
            player->CastSpell(player, IPP_PHASE_III, true);
        }
        break;
    case AREA_UNDERCITY:
        if ((player->GetQuestStatus(BATTLE_UNDERCITY_HORDE) == QUEST_STATUS_REWARDED) || (player->GetQuestStatus(BATTLE_UNDERCITY_ALLIANCE) == QUEST_STATUS_REWARDED))
        {
            player->CastSpell(player, IPP_PHASE_III, true);
        }
        else
        {
            player->CastSpell(player, IPP_PHASE_II, true);
        }
        break;
    default:
    {
        uint32 mapid = player->GetMapId();

        if (mapid == MAP_VAULT_OF_ARCHAVON)
        {
            if (hasPassedProgression(player, PROGRESSION_WOTLK_TIER_1) && isBeforeProgression(player, PROGRESSION_WOTLK_TIER_2))
            {
                player->CastSpell(player, IPP_PHASE, true);
                break;
            }
            else if (hasPassedProgression(player, PROGRESSION_WOTLK_TIER_2) && isBeforeProgression(player, PROGRESSION_WOTLK_TIER_3))
            {
                player->CastSpell(player, IPP_PHASE, true);
                player->CastSpell(player, IPP_PHASE_II, true);
                break;
            }
            else if (hasPassedProgression(player, PROGRESSION_WOTLK_TIER_3))
            {
                player->CastSpell(player, IPP_PHASE, true);
                player->CastSpell(player, IPP_PHASE_II, true);
                player->CastSpell(player, IPP_PHASE_III, true);
                break;
            }
        }

        if (mapid == MAP_MAGISTERS_TERRACE || mapid == MAP_THE_SUNWELL)
        {
            player->RemoveAura(SONG_OF_VICTORY);

            if (isBotAccount(player) || HasSongOfVictoryQuestCredit(player))
            {
                player->CastSpell(player, SONG_OF_VICTORY, true);
            }
        }

        if ((mapid == MAP_SHADOWFANG_KEEP) ||
            (mapid == MAP_RAZORFEN_DOWNS) ||
            (mapid == MAP_SCARLET_MONASTERY) ||
            (mapid == MAP_SCHOLOMANCE) ||
            (mapid == MAP_STRATHOLME) ||
            (mapid == MAP_DIRE_MAUL))
        {
            if (earlyScourgeBosses || (hasPassedProgression(player, PROGRESSION_AQ) && isBeforeProgression(player, PROGRESSION_NAXX40)))
            {
                player->CastSpell(player, IPP_PHASE, true);
                player->CastSpell(player, IPP_PHASE_V, true);
                player->CastSpell(player, IPP_PHASE_VI, true);
            }
        }
        break;
    }
    }
}

void IndividualProgression::checkIPProgression(Player* player)
{
    if (!enabled || !player || !player->IsInWorld() || !isNormalAccount(player))
        return;

    uint8 const currentState = GetPlayerProgressionFromQuests(player);
    // Completed criteria survive achievement removal. Historical credit must not undo a chosen rewind.
    bool const selectedEarlierStage = GetStoredMaxProgression(player) > currentState;
    uint8 const pendingState = GetPendingProgression(player);
    if (pendingState > currentState)
        UpdateProgressionState(player, static_cast<ProgressionState>(pendingState));

    if (disableDefaultProgression || selectedEarlierStage)
        return;

    uint8 recoveredState = GetPlayerProgressionFromQuests(player);
    auto recoverBoss = [this, &recoveredState](uint32 creatureEntry, ProgressionState state)
    {
        if (!hasCustomProgressionValue(creatureEntry) && (progressionLimit <= 0 || state <= progressionLimit))
            recoveredState = std::max(recoveredState, static_cast<uint8>(state));
    };

    for (auto const& milestone : ProgressionBossAchievements)
        if (player->HasAchieved(milestone.AchievementId))
            recoverBoss(milestone.CreatureEntry, milestone.State);

    // Personal kill criteria prove the final boss was defeated even without the rest of a raid achievement.
    // Match creature entries so both raid sizes, heroic modes and Yogg-Saron statistics work.
    for (uint32 i = 0; i < sAchievementCriteriaStore.GetNumRows(); ++i)
    {
        AchievementCriteriaEntry const* criteria = sAchievementCriteriaStore.LookupEntry(i);
        if (!criteria || criteria->requiredType != ACHIEVEMENT_CRITERIA_TYPE_KILL_CREATURE)
            continue;
        auto boss = ProgressionBossMap.find(criteria->kill_creature.creatureID);
        if (boss == ProgressionBossMap.end())
            continue;
        CriteriaProgress const* progress = player->GetAchievementMgr()->GetCriteriaProgress(criteria);
        if (progress && progress->counter)
            recoverBoss(boss->first, boss->second);
    }

    std::array<std::pair<uint32, ProgressionState>, 4> const questMilestones =
    {{
        { BANG_A_GONG,           PROGRESSION_PRE_AQ  },
        { SIMPLY_BANG_A_GONG,    PROGRESSION_PRE_AQ  },
        { CHAOS_AND_DESTRUCTION, PROGRESSION_AQ_WAR  },
        { INTO_THE_BREACH,       PROGRESSION_PRE_TBC }
    }};
    for (auto const& [questId, state] : questMilestones)
        if (player->IsQuestRewarded(questId) && (progressionLimit <= 0 || state <= progressionLimit))
            recoveredState = std::max(recoveredState, static_cast<uint8>(state));

    UpdateProgressionState(player, static_cast<ProgressionState>(recoveredState));
}

bool IndividualProgression::checkCustomKillProgression(Player* killer, Creature* killed)
{
    if (!enabled)
        return false;

    if (!killed || !killer || !killer->IsInWorld())
        return false;

    if (hasCustomProgressionValue(killed->GetEntry()))
    {
        checkKillProgression(killer, killed);
        return true;
    }

    return false;
}

void IndividualProgression::checkKillProgression(Player* killer, Creature* killed)
{
    if (!enabled)
        return;

    if (!killed || !killer || !killer->IsInWorld())
        return;

    uint32 const entry = killed->GetEntry();
    auto custom = customProgressionMap.find(entry);
    auto boss = ProgressionBossMap.find(entry);
    if (custom == customProgressionMap.end() && (disableDefaultProgression || boss == ProgressionBossMap.end()))
        return;

    if (!killer->IsInMap(killed) || !killer->IsAtLootRewardDistance(killed)
        || killed->IsLootRewardDisabled() || !killed->IsDamageEnoughForLootingAndReward()
        || !isNormalAccount(killer))
        return;

    if (custom != customProgressionMap.end())
    {
        UpdateProgressionState(killer, static_cast<ProgressionState>(custom->second));
        return;
    }

    UpdateProgressionState(killer, boss->second);
    if (entry == KELTHUZAD_40)
        UpdateProgressionAchievements(killer, KEL_THUZAD_40_KILL);
}

void IndividualProgression::RewardKillProgression(Creature* killed)
{
    if (!enabled || !killed)
        return;

    uint32 const entry = killed->GetEntry();
    // Reject ordinary kills before inspecting group membership or querying account eligibility.
    if (!hasCustomProgressionValue(entry) && ProgressionBossMap.find(entry) == ProgressionBossMap.end())
        return;

    // The core has already resolved player/NPCBot/pet/totem/vehicle ownership and the creature's tap.
    if (Group* group = killed->GetLootRecipientGroup())
    {
        for (GroupReference* itr = group->GetFirstMember(); itr; itr = itr->next())
            if (Player* member = itr->GetSource())
                checkKillProgression(member, killed);
    }
    else
        checkKillProgression(killed->GetLootRecipient(), killed);
}

void IndividualProgression::UpdateProgressionAchievements(Player* player, uint16 achievementID)
{
    if (!achievementID || !player || !player->IsInWorld())
        return;

    AchievementEntry const* entry = sAchievementStore.LookupEntry(achievementID);
    if (!entry)
        return;

    player->CompletedAchievement(entry);
}

uint32 IndividualProgression::GetVanillaPvpKillRequirement(uint8 rank) const
{
    uint32 const killRequirements[IPP_PVP_RANK_COUNT] =
    {
        VanillaPvpKillRank1,  VanillaPvpKillRank2,  VanillaPvpKillRank3,  VanillaPvpKillRank4,
        VanillaPvpKillRank5,  VanillaPvpKillRank6,  VanillaPvpKillRank7,  VanillaPvpKillRank8,
        VanillaPvpKillRank9,  VanillaPvpKillRank10, VanillaPvpKillRank11, VanillaPvpKillRank12,
        VanillaPvpKillRank13, VanillaPvpKillRank14
    };

    return rank < IPP_PVP_RANK_COUNT ? killRequirements[rank] : 0;
}

int8 IndividualProgression::GetEarnedVanillaPvpRank(Player* player) const
{
    if (!player || !player->IsInWorld())
        return -1;

    uint32 kills = player->GetUInt32Value(PLAYER_FIELD_LIFETIME_HONORABLE_KILLS);
    for (int8 rank = int8(IPP_PVP_RANK_COUNT) - 1; rank >= 0; --rank)
        if (kills >= GetVanillaPvpKillRequirement(rank))
            return rank;

    return -1;
}

int8 IndividualProgression::GetRecordedVanillaPvpRank(Player* player) const
{
    if (!player || !player->IsInWorld())
        return -1;

    for (int8 rank = int8(IPP_PVP_RANK_COUNT) - 1; rank >= 0; --rank)
        if (player->IsQuestRewarded(IPP_PVP_QUEST_BASE + rank + 1))
            return rank;

    // Recover an already owned rank if the old cleanup left no hidden quest record.
    // Lifetime kills alone must not grant a new rank when post-Vanilla earning is disabled.
    TeamId teamId = player->GetTeamId(true);
    if (teamId != TEAM_ALLIANCE && teamId != TEAM_HORDE)
        return -1;

    for (int8 rank = int8(IPP_PVP_RANK_COUNT) - 1; rank >= 0; --rank)
        if (CharTitlesEntry const* title = sCharTitlesStore.LookupEntry(TitleData[rank].TitleId[teamId]))
            if (player->HasTitle(title))
                return rank;

    return -1;
}

void IndividualProgression::CleanUpVanillaPvpTitles(Player* player)
{
    if (!player || !player->IsInWorld())
        return;

    TeamId teamId = player->GetTeamId(true);
    if (teamId != TEAM_ALLIANCE && teamId != TEAM_HORDE)
        return;

    bool dropAllRanks = !VanillaPvpTitlesKeepPostVanilla && !isBeforeProgression(player, PROGRESSION_PRE_TBC);
    int8 heldRank = dropAllRanks ? -1
        : std::min(GetRecordedVanillaPvpRank(player), GetEarnedVanillaPvpRank(player));

    // Award runs first so missing achievements can be repaired while the titles are known.
    // Completed achievements remain earned even when a title or its gear eligibility is removed.
    for (int8 rank = 0; rank < int8(IPP_PVP_RANK_COUNT); ++rank)
    {
        if (rank == heldRank || (VanillaPvpKeepAllEarnedTitles && rank < heldRank))
            continue;

        CharTitlesEntry const* title = sCharTitlesStore.LookupEntry(TitleData[rank].TitleId[teamId]);
        if (title && player->HasTitle(title))
            player->SetTitle(title, true);
    }

    // Keep eligible rank records stable. Raised kill thresholds revoke only the excess ranks.
    for (int8 rank = int8(IPP_PVP_RANK_COUNT) - 1; rank > heldRank; --rank)
    {
        uint32 questId = IPP_PVP_QUEST_BASE + rank + 1;
        if (player->IsQuestRewarded(questId))
            player->RemoveRewardedQuest(questId);
    }
}

void IndividualProgression::AwardEarnedVanillaPvpTitles(Player* player)
{
    if (!player || !player->IsInWorld())
        return;

    TeamId teamId = player->GetTeamId(true);
    if (teamId != TEAM_ALLIANCE && teamId != TEAM_HORDE)
        return;

    bool beforeTbc = isBeforeProgression(player, PROGRESSION_PRE_TBC);
    bool keepRanks = beforeTbc || VanillaPvpTitlesKeepPostVanilla;

    int8 heldRank = GetEarnedVanillaPvpRank(player);
    if (!beforeTbc && !VanillaPvpTitlesEarnPostVanilla)
        heldRank = std::min(heldRank, GetRecordedVanillaPvpRank(player));

    if (heldRank < 0)
        return;

    CharTitlesEntry const* highestTitle = sCharTitlesStore.LookupEntry(TitleData[heldRank].TitleId[teamId]);
    if (!highestTitle)
        return;

    for (int8 rank = 0; rank <= heldRank; ++rank)
    {
        // Grant a missing lower achievement once, then let cleanup restore highest-title-only mode.
        bool grantTitle = (keepRanks && (VanillaPvpKeepAllEarnedTitles || rank == heldRank))
            || !player->HasAchieved(AchievementData[rank].AchievementId[teamId]);
        if (grantTitle)
            if (CharTitlesEntry const* title = sCharTitlesStore.LookupEntry(TitleData[rank].TitleId[teamId]))
                player->SetTitle(title);

        if (keepRanks)
            RewardProgressionQuest(player, IPP_PVP_QUEST_BASE + rank + 1);
    }

    // SetTitle is a no-op for a known title; still repair an achievement removed by the old cleanup.
    player->UpdateAchievementCriteria(ACHIEVEMENT_CRITERIA_TYPE_OWN_RANK);
    player->SetByteValue(PLAYER_FIELD_BYTES, PLAYER_FIELD_BYTES_OFFSET_LIFETIME_MAX_PVP_RANK, uint8(heldRank + 5));

    // Earning achievements can continue even when the configuration retires the rank titles.
    if (!keepRanks)
        return;

    uint32 chosenTitle = player->GetUInt32Value(PLAYER_CHOSEN_TITLE);
    bool chosenIsPvpRank = false;
    for (IppPvPTitleData const& rank : TitleData)
        if (CharTitlesEntry const* title = sCharTitlesStore.LookupEntry(rank.TitleId[teamId]))
            if (chosenTitle == title->bit_index)
                chosenIsPvpRank = true;

    if (isBotAccount(player) || (chosenIsPvpRank && (!VanillaPvpKeepAllEarnedTitles || !player->HasTitle(chosenTitle))))
        player->SetCurrentTitle(highestTitle);
}

class IndividualPlayerProgression_WorldScript : public WorldScript
{
private:
    static void LoadConfig()
    {
        sIndividualProgression->customProgressionMap.clear();
        sIndividualProgression->enabled = sConfigMgr->GetOption<bool>("IndividualProgression.Enable", true);
        sIndividualProgression->vanillaPowerAdjustment = sConfigMgr->GetOption<float>("IndividualProgression.VanillaPowerAdjustment", 1);
        sIndividualProgression->vanillaHealingAdjustment = sConfigMgr->GetOption<float>("IndividualProgression.VanillaHealingAdjustment", 1);
        sIndividualProgression->tbcPowerAdjustment = sConfigMgr->GetOption<float>("IndividualProgression.TBCPowerAdjustment", 1);
        sIndividualProgression->tbcHealingAdjustment = sConfigMgr->GetOption<float>("IndividualProgression.TBCHealingAdjustment", 1);
        sIndividualProgression->questXpFix = sConfigMgr->GetOption<bool>("IndividualProgression.QuestXPFix", true);
        sIndividualProgression->requireNaxxStrath = sConfigMgr->GetOption<bool>("IndividualProgression.RequireNaxxStrathEntrance", false);
        sIndividualProgression->enforceGroupRules = sConfigMgr->GetOption<bool>("IndividualProgression.EnforceGroupRules", false);
        sIndividualProgression->fishingFix = sConfigMgr->GetOption<bool>("IndividualProgression.FishingFix", true);
        sIndividualProgression->simpleConfigOverride = sConfigMgr->GetOption<bool>("IndividualProgression.SimpleConfigOverride", true);
        sIndividualProgression->progressionLimit = sConfigMgr->GetOption<uint8>("IndividualProgression.ProgressionLimit", 0);
        sIndividualProgression->startingProgression = sConfigMgr->GetOption<uint8>("IndividualProgression.StartingProgression", 0);
        sIndividualProgression->questMoneyAtLevelCap = sConfigMgr->GetOption<bool>("IndividualProgression.QuestMoneyAtLevelCap", true);
        sIndividualProgression->repeatableVanillaQuestsXp = sConfigMgr->GetOption<bool>("IndividualProgression.RepeatableVanillaQuestsXP", true);
        sIndividualProgression->disableDefaultProgression = sConfigMgr->GetOption<bool>("IndividualProgression.DisableDefaultProgression", false);
        sIndividualProgression->tbcRacesProgressionLevel = sConfigMgr->GetOption<uint8>("IndividualProgression.TbcRacesUnlockProgression", 0);
        sIndividualProgression->tbcRacesStartingProgression = sConfigMgr->GetOption<uint8>("IndividualProgression.tbcRacesStartingProgression", 0);
        sIndividualProgression->deathKnightProgressionLevel = sConfigMgr->GetOption<uint8>("IndividualProgression.DeathKnightUnlockProgression", 13);
        sIndividualProgression->deathKnightStartingProgression = sConfigMgr->GetOption<uint8>("IndividualProgression.DeathKnightStartingProgression", 13);
        sIndividualProgression->RequiredZulGurubProgression = sConfigMgr->GetOption<uint8>("IndividualProgression.RequiredZulGurubProgression", 3);
        sIndividualProgression->RequiredZulAmanProgression = sConfigMgr->GetOption<uint8>("IndividualProgression.RequiredZulAmanProgression", 12);
        sIndividualProgression->LoadCustomProgressionEntries(sConfigMgr->GetOption<std::string>("IndividualProgression.CustomProgression", ""));
        sIndividualProgression->earlyDungeonSet2 = sConfigMgr->GetOption<bool>("IndividualProgression.AllowEarlyDungeonSet2", false);
        sIndividualProgression->earlyScourgeBosses = sConfigMgr->GetOption<bool>("IndividualProgression.AllowEarlyScourgeBosses", false);
        sIndividualProgression->tbcArenaSeason = sConfigMgr->GetOption<uint8>("IndividualProgression.TBC.ArenaSeason", 1);
        sIndividualProgression->wotlkArenaSeason = sConfigMgr->GetOption<uint8>("IndividualProgression.WotLK.ArenaSeason", 5);
        sIndividualProgression->VanillaPvpKillRank1 = sConfigMgr->GetOption<uint32>("IndividualProgression.VanillaPvpKillRequirement.Rank1", 100);
        sIndividualProgression->VanillaPvpKillRank2 = sConfigMgr->GetOption<uint32>("IndividualProgression.VanillaPvpKillRequirement.Rank2", 200);
        sIndividualProgression->VanillaPvpKillRank3 = sConfigMgr->GetOption<uint32>("IndividualProgression.VanillaPvpKillRequirement.Rank3", 400);
        sIndividualProgression->VanillaPvpKillRank4 = sConfigMgr->GetOption<uint32>("IndividualProgression.VanillaPvpKillRequirement.Rank4", 800);
        sIndividualProgression->VanillaPvpKillRank5 = sConfigMgr->GetOption<uint32>("IndividualProgression.VanillaPvpKillRequirement.Rank5", 1400);
        sIndividualProgression->VanillaPvpKillRank6 = sConfigMgr->GetOption<uint32>("IndividualProgression.VanillaPvpKillRequirement.Rank6", 2000);
        sIndividualProgression->VanillaPvpKillRank7 = sConfigMgr->GetOption<uint32>("IndividualProgression.VanillaPvpKillRequirement.Rank7", 3000);
        sIndividualProgression->VanillaPvpKillRank8 = sConfigMgr->GetOption<uint32>("IndividualProgression.VanillaPvpKillRequirement.Rank8", 4500);
        sIndividualProgression->VanillaPvpKillRank9 = sConfigMgr->GetOption<uint32>("IndividualProgression.VanillaPvpKillRequirement.Rank9", 6000);
        sIndividualProgression->VanillaPvpKillRank10 = sConfigMgr->GetOption<uint32>("IndividualProgression.VanillaPvpKillRequirement.Rank10", 8000);
        sIndividualProgression->VanillaPvpKillRank11 = sConfigMgr->GetOption<uint32>("IndividualProgression.VanillaPvpKillRequirement.Rank11", 10000);
        sIndividualProgression->VanillaPvpKillRank12 = sConfigMgr->GetOption<uint32>("IndividualProgression.VanillaPvpKillRequirement.Rank12", 13000);
        sIndividualProgression->VanillaPvpKillRank13 = sConfigMgr->GetOption<uint32>("IndividualProgression.VanillaPvpKillRequirement.Rank13", 18000);
        sIndividualProgression->VanillaPvpKillRank14 = sConfigMgr->GetOption<uint32>("IndividualProgression.VanillaPvpKillRequirement.Rank14", 24000);
        sIndividualProgression->VanillaPvpTitlesKeepPostVanilla = sConfigMgr->GetOption<bool>("IndividualProgression.VanillaPvpTitlesPersistAfterVanilla", true);
        sIndividualProgression->VanillaPvpTitlesEarnPostVanilla = sConfigMgr->GetOption<bool>("IndividualProgression.VanillaPvpEarnTitlesAfterVanilla", false);
        sIndividualProgression->VanillaPvpKeepAllEarnedTitles =
            sConfigMgr->GetOption<bool>("IndividualProgression.VanillaPvpKeepAllEarnedTitles", false);
        sIndividualProgression->BotAccountsEarnPvPTitles = sConfigMgr->GetOption<bool>("IndividualProgression.BotAccountsEarnPvPTitles", false);
        sIndividualProgression->DisableRDF = sConfigMgr->GetOption<bool>("IndividualProgression.DisableRDF", false);
        sIndividualProgression->DisableQuestMarkers = sConfigMgr->GetOption<bool>("IndividualProgression.DisableQuestMarkers", true);
        sIndividualProgression->MaxMonsterSight = sConfigMgr->GetOption<bool>("IndividualProgression.MaxMonsterSight", true);
        sIndividualProgression->BotOnlyAdjustments = sConfigMgr->GetOption<bool>("IndividualProgression.BotOnlyAdjustments", false);
        sIndividualProgression->excludedAccountsRegex = sConfigMgr->GetOption<std::string>("IndividualProgression.ExcludedAccountsRegex", "");
        sIndividualProgression->botAccountsRegex = sConfigMgr->GetOption<std::string>("IndividualProgression.BotAccountsRegex", "^RNDBOT.*");
        sIndividualProgression->EnableSetRepCommand = sConfigMgr->GetOption<bool>("IndividualProgression.EnableSetRepCommand", false);
        sIndividualProgression->EnableAllSpellRanks = sConfigMgr->GetOption<bool>("IndividualProgression.EnableAllSpellRanks", false);
        sIndividualProgression->LimitedSetRepCommand = sConfigMgr->GetOption<bool>("IndividualProgression.LimitedSetRepCommand", true);
        sIndividualProgression->sharedFactionIdsRegex = sConfigMgr->GetOption<std::string>("IndividualProgression.sharedFactionIdsRegex", "59|270|349|509|510|529|576|589|609|729|730|749|889|890|909");
        sIndividualProgression->BotAccountsMaxLevel = sConfigMgr->GetOption<uint8>("IndividualProgression.BotAccountsMaxLevel", 80);
        sIndividualProgression->EnablePlayerProgressionChanges = sConfigMgr->GetOption<bool>("IndividualProgression.PlayerChange.Enable", false);
        sIndividualProgression->PlayerProgressionRequireCurrency = sConfigMgr->GetOption<bool>("IndividualProgression.PlayerChange.RequireCurrency", false);
        sIndividualProgression->PlayerProgressionCurrencyItem = sConfigMgr->GetOption<uint32>("IndividualProgression.PlayerChange.CurrencyItem", 0);
        sIndividualProgression->PlayerProgressionCurrencyCount = sConfigMgr->GetOption<uint32>("IndividualProgression.PlayerChange.CurrencyCount", 1);
        sIndividualProgression->PlayerProgressionAllowUnearned = sConfigMgr->GetOption<bool>("IndividualProgression.PlayerChange.AllowUnearnedProgression", false);
    }

    static void LoadXpValues()
    {
        if (sIndividualProgression->enabled && sIndividualProgression->questXpFix)
        {
            LOG_INFO("module", "Loading Quest XP cache....");
            uint32 questXpAmount = 0;
            QueryResult result = WorldDatabase.Query("SELECT entry, xpValue FROM custom_quest_xp");
            if (result)
            {
                do
                {
                    uint32 questId = (*result)[0].Get<uint32>();
                    uint32 xpValue = (*result)[1].Get<uint32>();
                    sIndividualProgression->questXpMap.insert({ questId, xpValue });
                    questXpAmount++;
                } while (result->NextRow());
            }
            LOG_INFO("module", "Loaded {} quest XP values into cache", questXpAmount);
        }
    }

public:
    IndividualPlayerProgression_WorldScript() : WorldScript("IndividualProgression_WorldScript") {}

    void OnBeforeConfigLoad(bool /*reload*/) override
    {
        LoadConfig();
        LoadXpValues();
    }

    void OnAfterConfigLoad(bool /*reload*/) override
    {
        if (sIndividualProgression->simpleConfigOverride)
        {
            sWorld->setIntConfig(CONFIG_WATER_BREATH_TIMER, 60000);
            sWorld->setBoolConfig(CONFIG_PLAYER_SETTINGS_ENABLED, true);
            sWorld->setBoolConfig(CONFIG_LOW_LEVEL_REGEN_BOOST, false);
            sWorld->setBoolConfig(CONFIG_DBC_ENFORCE_ITEM_ATTRIBUTES, false);
        }

        if (sIndividualProgression->MaxMonsterSight)
            sWorld->setFloatConfig(CONFIG_SIGHT_MONSTER, 80.0f);
        
        if (sIndividualProgression->DisableRDF)
            sWorld->setIntConfig(CONFIG_LFG_OPTIONSMASK, 4);

        if (sIndividualProgression->DisableQuestMarkers)
        {
            sWorld->setBoolConfig(CONFIG_OBJECT_QUEST_MARKERS, false);
            sWorld->setBoolConfig(CONFIG_OBJECT_SPARKLES, false);
        }
    }
};

// Add all scripts in one
void AddSC_mod_individual_progression()
{
    new IndividualPlayerProgression_WorldScript();
}
