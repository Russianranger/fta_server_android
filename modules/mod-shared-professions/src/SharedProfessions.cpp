#include "Config.h"
#include "DatabaseEnv.h"
#include "DBCStores.h"
#include "Log.h"
#include "ObjectAccessor.h"
#include "Player.h"
#include "ScriptMgr.h"
#include "SpellMgr.h"

#include <algorithm>
#include <mutex>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>

namespace
{
    bool enabled = true;
    bool syncSecondary = true;

    // Anti-recursion guard: tracks player GUIDs currently being synced
    std::mutex syncMutex;
    std::unordered_set<ObjectGuid> syncingPlayers;
    std::unordered_set<ObjectGuid> pendingSyncPlayers;

    std::once_flag recipeCacheOnce;
    std::unordered_map<uint32, std::vector<uint32>> recipeSpellsBySkill;

    struct SyncGuard
    {
        ObjectGuid guid;
        bool active;

        SyncGuard(ObjectGuid g) : guid(g), active(false)
        {
            std::lock_guard<std::mutex> lock(syncMutex);
            if (syncingPlayers.find(guid) == syncingPlayers.end())
            {
                syncingPlayers.insert(guid);
                active = true;
            }
        }

        ~SyncGuard()
        {
            if (active)
            {
                std::lock_guard<std::mutex> lock(syncMutex);
                syncingPlayers.erase(guid);
            }
        }

        explicit operator bool() const { return active; }
    };

    bool IsSyncing(ObjectGuid guid)
    {
        std::lock_guard<std::mutex> lock(syncMutex);
        return syncingPlayers.find(guid) != syncingPlayers.end();
    }

    bool IsSyncedProfessionSkill(uint32 skillId)
    {
        if (IsPrimaryProfessionSkill(skillId))
            return true;

        if (syncSecondary)
            return skillId == SKILL_FISHING || skillId == SKILL_COOKING || skillId == SKILL_FIRST_AID;

        return false;
    }

    uint32 GetProfessionSkillForSpell(uint32 spellId)
    {
        auto bounds = sSpellMgr->GetSkillLineAbilityMapBounds(spellId);
        for (auto itr = bounds.first; itr != bounds.second; ++itr)
        {
            uint32 skillId = itr->second->SkillLine;
            if (IsSyncedProfessionSkill(skillId))
                return skillId;
        }
        return 0;
    }

    void BuildRecipeSpellCache()
    {
        for (uint32 i = 0; i < sSkillLineAbilityStore.GetNumRows(); ++i)
        {
            SkillLineAbilityEntry const* ability = sSkillLineAbilityStore.LookupEntry(i);
            if (!ability)
                continue;

            recipeSpellsBySkill[ability->SkillLine].push_back(ability->Spell);
        }

        for (auto& recipeEntry : recipeSpellsBySkill)
        {
            std::vector<uint32>& spells = recipeEntry.second;
            std::sort(spells.begin(), spells.end());
            spells.erase(std::unique(spells.begin(), spells.end()), spells.end());
        }
    }

    std::vector<uint32> const* GetRecipeSpellsForSkill(uint32 skillId)
    {
        std::call_once(recipeCacheOnce, BuildRecipeSpellCache);

        auto const itr = recipeSpellsBySkill.find(skillId);
        return itr != recipeSpellsBySkill.end() ? &itr->second : nullptr;
    }

    uint32 GetProfessionRankSpell(Player* player, uint32 skillId, uint16 step, uint16 maxValue)
    {
        std::vector<uint32> const* spells = GetRecipeSpellsForSkill(skillId);
        if (!spells)
            return 0;

        uint32 rankSpell = 0;
        uint16 rankStep = 0;
        for (uint32 spellId : *spells)
        {
            SpellLearnSkillNode const* skill = sSpellMgr->GetSpellLearnSkill(spellId);
            if (!skill || skill->skill != skillId || !skill->maxvalue)
                continue;

            if (skill->step > step && skill->maxvalue > maxValue && !player->HasSpell(spellId))
                continue;

            if (skill->step > rankStep)
            {
                rankSpell = spellId;
                rankStep = skill->step;
            }
        }

        return rankSpell;
    }
}

class SharedProfessionsWorldScript : public WorldScript
{
public:
    SharedProfessionsWorldScript() : WorldScript("SharedProfessionsWorldScript", {
        WORLDHOOK_ON_AFTER_CONFIG_LOAD
    }) { }

    void OnAfterConfigLoad(bool /*reload*/) override
    {
        enabled = sConfigMgr->GetOption<bool>("SharedProfessions.Enable", true);
        syncSecondary = sConfigMgr->GetOption<bool>("SharedProfessions.SyncSecondary", true);
        LOG_INFO("module", "mod-shared-professions: {} (secondary professions {}); "
            "deferred rank synchronization active.",
            enabled ? "enabled" : "disabled", syncSecondary ? "enabled" : "disabled");
    }
};

class SharedProfessionsPlayerScript : public PlayerScript
{
public:
    SharedProfessionsPlayerScript() : PlayerScript("SharedProfessionsPlayerScript", {
        PLAYERHOOK_ON_LOGIN,
        PLAYERHOOK_ON_LOGOUT,
        PLAYERHOOK_ON_LEARN_SPELL,
        PLAYERHOOK_ON_SET_SKILL,
        PLAYERHOOK_ON_UPDATE_SKILL
    }) { }

    void OnPlayerLogin(Player* player) override
    {
        if (!enabled)
            return;

        uint32 accountId = player->GetSession()->GetAccountId();
        ObjectGuid guid = player->GetGUID();

        SyncGuard guard(guid);
        if (!guard)
            return;

        // Phase 1: Save this character's current profession data to account store
        SaveCharacterProfessions(player, accountId);

        // Phase 2: Apply account-wide best data to this character
        ApplyAccountProfessions(player, accountId);
    }

    void OnPlayerLearnSpell(Player* player, uint32 spellId) override
    {
        if (!enabled)
            return;

        if (IsSyncing(player->GetGUID()))
            return;

        uint32 skillId = GetProfessionSkillForSpell(spellId);
        if (!skillId)
            return;

        uint32 accountId = player->GetSession()->GetAccountId();
        CharacterDatabase.Execute(
            "INSERT IGNORE INTO shared_professions_account_spells (account_id, spell_id) VALUES ({}, {})",
            accountId, spellId);

        // Trainer spells can still reset the skill tier after this learning hook returns.
        SpellLearnSkillNode const* learnSkill = sSpellMgr->GetSpellLearnSkill(spellId);
        if (learnSkill && IsSyncedProfessionSkill(learnSkill->skill))
            QueueAccountSync(player);
    }

    void OnPlayerSetSkill(Player* player, uint32 skillId, uint32 /*value*/, uint32 /*max*/, uint32 /*step*/,
        uint32 newValue) override
    {
        if (enabled && newValue && IsSyncedProfessionSkill(skillId))
            QueueAccountSync(player);
    }

    void OnPlayerLogout(Player* player) override
    {
        std::lock_guard<std::mutex> lock(syncMutex);
        pendingSyncPlayers.erase(player->GetGUID());
    }

    void OnPlayerUpdateSkill(Player* player, uint32 skillId, uint32 /*value*/, uint32 /*max*/, uint32 /*step*/,
        uint32 newValue) override
    {
        if (!enabled)
            return;

        if (IsSyncing(player->GetGUID()))
            return;

        if (!IsSyncedProfessionSkill(skillId))
            return;

        uint32 accountId = player->GetSession()->GetAccountId();
        uint16 maxVal = player->GetPureMaxSkillValue(skillId);
        uint16 stepVal = player->GetSkillStep(skillId);

        CharacterDatabase.Execute(
            "INSERT INTO shared_professions_account_skills (account_id, skill_id, value, max_value, step) "
            "VALUES ({}, {}, {}, {}, {}) "
            "ON DUPLICATE KEY UPDATE "
            "value = GREATEST(value, VALUES(value)), "
            "max_value = GREATEST(max_value, VALUES(max_value)), "
            "step = GREATEST(step, VALUES(step))",
            accountId, skillId, newValue, maxVal, stepVal);
    }

private:
    void QueueAccountSync(Player* player)
    {
        if (!player->IsInWorld())
            return;

        ObjectGuid guid = player->GetGUID();
        {
            std::lock_guard<std::mutex> lock(syncMutex);
            if (syncingPlayers.find(guid) != syncingPlayers.end() || !pendingSyncPlayers.insert(guid).second)
                return;
        }

        // Run on the owning player's event queue after every effect of the trainer spell has completed.
        player->m_Events.AddEventAtOffset([this, guid]()
        {
            {
                std::lock_guard<std::mutex> lock(syncMutex);
                pendingSyncPlayers.erase(guid);
            }

            Player* syncedPlayer = ObjectAccessor::FindPlayer(guid);
            if (!enabled || !syncedPlayer)
                return;

            SyncGuard guard(guid);
            if (!guard)
                return;

            uint32 accountId = syncedPlayer->GetSession()->GetAccountId();
            SaveCharacterProfessions(syncedPlayer, accountId);
            ApplyAccountProfessions(syncedPlayer, accountId);
        }, Milliseconds(1));
    }

    void SaveCharacterProfessions(Player* player, uint32 accountId)
    {
        CharacterDatabaseTransaction transaction = CharacterDatabase.BeginTransaction();
        std::vector<uint32> knownRecipeSpells;
        std::unordered_set<uint32> seenRecipeSpells;

        for (uint32 i = 0; i < sSkillLineStore.GetNumRows(); ++i)
        {
            SkillLineEntry const* skill = sSkillLineStore.LookupEntry(i);
            if (!skill)
                continue;

            if (!IsSyncedProfessionSkill(skill->id))
                continue;

            if (!player->HasSkill(skill->id))
                continue;

            uint16 value = player->GetPureSkillValue(skill->id);
            uint16 maxVal = player->GetPureMaxSkillValue(skill->id);
            uint16 step = player->GetSkillStep(skill->id);

            // UPSERT skill with GREATEST to keep the best values
            transaction->Append(
                "INSERT INTO shared_professions_account_skills (account_id, skill_id, value, max_value, step) "
                "VALUES ({}, {}, {}, {}, {}) "
                "ON DUPLICATE KEY UPDATE "
                "value = GREATEST(value, VALUES(value)), "
                "max_value = GREATEST(max_value, VALUES(max_value)), "
                "step = GREATEST(step, VALUES(step))",
                accountId, skill->id, value, maxVal, step);

            // Save all known recipe spells for this profession
            CollectCharacterRecipes(player, skill->id, knownRecipeSpells, seenRecipeSpells);
        }

        if (!knownRecipeSpells.empty())
        {
            std::string recipeInsert =
                "INSERT IGNORE INTO shared_professions_account_spells (account_id, spell_id) VALUES ";

            bool first = true;
            for (uint32 spellId : knownRecipeSpells)
            {
                if (!first)
                    recipeInsert += ',';

                first = false;
                recipeInsert += '(';
                recipeInsert += std::to_string(accountId);
                recipeInsert += ',';
                recipeInsert += std::to_string(spellId);
                recipeInsert += ')';
            }

            transaction->Append(recipeInsert);
        }

        if (transaction->GetSize() != 0)
            CharacterDatabase.DirectCommitTransaction(transaction);
    }

    void CollectCharacterRecipes(Player* player, uint32 skillId, std::vector<uint32>& knownRecipeSpells,
        std::unordered_set<uint32>& seenRecipeSpells)
    {
        std::vector<uint32> const* recipeSpells = GetRecipeSpellsForSkill(skillId);
        if (!recipeSpells)
            return;

        for (uint32 spellId : *recipeSpells)
        {
            if (player->HasSpell(spellId) && seenRecipeSpells.insert(spellId).second)
                knownRecipeSpells.push_back(spellId);
        }
    }

    void ApplyAccountProfessions(Player* player, uint32 accountId)
    {
        // Read account skill progress before restoring spells.
        QueryResult skillResult = CharacterDatabase.Query(
            "SELECT skill_id, value, max_value, step FROM shared_professions_account_skills WHERE account_id = {}",
            accountId);

        // Restore recipes and recorded ranks before normalizing the final skill tier/cap.
        QueryResult spellResult = CharacterDatabase.Query(
            "SELECT spell_id FROM shared_professions_account_spells WHERE account_id = {}",
            accountId);

        if (spellResult)
        {
            do
            {
                Field* fields = spellResult->Fetch();
                uint32 spellId = fields[0].Get<uint32>();

                if (player->HasSpell(spellId))
                    continue;

                // Only teach if player has the associated profession
                uint32 skillId = GetProfessionSkillForSpell(spellId);
                if (skillId && player->HasSkill(skillId))
                    player->learnSpell(spellId);
            } while (spellResult->NextRow());
        }

        // Spell learning can change the skill step; write the consistent values last.
        if (skillResult)
        {
            do
            {
                Field* fields = skillResult->Fetch();
                uint16 skillId = fields[0].Get<uint16>();
                uint16 acctValue = fields[1].Get<uint16>();
                uint16 acctMax = fields[2].Get<uint16>();
                uint16 acctStep = fields[3].Get<uint16>();

                if (!IsSyncedProfessionSkill(skillId) || !player->HasSkill(skillId))
                    continue;

                uint16 playerStep = player->GetSkillStep(skillId);
                uint16 playerValue = player->GetPureSkillValue(skillId);
                uint16 playerMax = player->GetPureMaxSkillValue(skillId);
                uint16 newStep = std::max(acctStep, playerStep);
                uint16 newMax = std::max(acctMax, playerMax);
                uint16 newValue = std::max(acctValue, playerValue);

                // Restore the usable profession rank even if its spell is missing from the account recipe store.
                if (uint32 rankSpell = GetProfessionRankSpell(player, skillId, newStep, newMax))
                {
                    SpellLearnSkillNode const* rank = sSpellMgr->GetSpellLearnSkill(rankSpell);
                    newStep = rank->step;
                    newMax = rank->maxvalue;
                    if (!player->HasActiveSpell(rankSpell))
                        player->learnSpell(rankSpell);
                }

                newValue = std::min(newValue, newMax);
                if (newValue && (newStep != player->GetSkillStep(skillId) ||
                    newValue != player->GetPureSkillValue(skillId) || newMax != player->GetPureMaxSkillValue(skillId)))
                    player->SetSkill(skillId, newStep, newValue, newMax);
            } while (skillResult->NextRow());
        }
    }
};

void AddSC_SharedProfessions()
{
    new SharedProfessionsWorldScript();
    new SharedProfessionsPlayerScript();
}
