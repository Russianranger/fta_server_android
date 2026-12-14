/*
 * custom_zone_aura_controller.cpp
 *
 * Cached zone-aura controller.
 *
 * Design:
 *   - You apply the hidden controller aura to players / owned bots elsewhere.
 *   - This script runs from that controller aura's periodic dummy effect.
 *   - Every periodic tick:
 *       1. Check target zoneId.
 *       2. Look up desired aura from custom_zone_auras cache.
 *       3. Remove managed zone auras that no longer apply.
 *       4. Add desired aura to self if missing.
 *
 * Important:
 *   - The DB is queried once on startup/reload.
 *   - Periodic ticks use the in-memory cache only.
 *   - Custom spell IDs are NOT rejected during cache load if SpellMgr cannot see them yet.
 *
 * Required controller spell setup:
 *   - The controller spell must have one effect as SPELL_AURA_PERIODIC_DUMMY.
 *   - Set its periodic tick to whatever you want, e.g. 15000 ms.
 *
 * DB:
 *   - custom_zone_auras
 *
 * spell_script_names:
 *   - Your hidden controller aura spell:
 *       spell_custom_zone_aura_controller
 */

#include "DatabaseEnv.h"
#include "GameTime.h"
#include "Log.h"
#include "ScriptMgr.h"
#include "SpellAuraEffects.h"
#include "SpellMgr.h"
#include "Unit.h"
#include "Player.h"
#include "botmgr.h"
#include <mutex>
#include <unordered_map>
#include <unordered_set>
#include <vector>

namespace CustomZoneAuraController
{
    /*
     * Turn this on briefly if you need to prove the periodic tick is firing.
     * Do NOT leave it on with lots of bots.
     */
    constexpr bool CZA_TRACE_TICKS = false;

    /*
     * Logs only actual aura add/remove actions.
     * Usually safe.
     */
    constexpr bool CZA_LOG_CHANGES = false;
    constexpr uint32 CZA_WAKE_WANDERERS_COOLDOWN_MS = 10 * 1000;

    static std::unordered_map<uint32, uint32> s_zoneToAura;
    static std::unordered_set<uint32> s_managedAuraSet;
    static std::vector<uint32> s_managedAuraSpellIds;

    /*
     * Used only to avoid spam when a custom spell is still unknown at runtime.
     */
    static std::unordered_set<uint32> s_runtimeUnknownSpellWarnings;

    static std::mutex s_cacheMutex;
    static std::mutex s_wandererWakeMutex;
    static std::unordered_map<uint64, uint32> s_nextWandererWakeByZone;
    static bool s_loaded = false;

    static uint64 MakeZoneWakeKey(uint32 mapId, uint32 zoneId)
    {
        return (uint64(mapId) << 32) | uint64(zoneId);
    }

    static bool ShouldWakeInactiveWanderers(Player const* player)
    {
        if (!player)
            return false;

        if (!player->IsInWorld())
            return false;

        if (player->IsBeingTeleported())
            return false;

        uint32 const zoneId = player->GetZoneId();
        if (!zoneId)
            return false;

        uint32 const nowMs = uint32(GameTime::GetGameTimeMS().count());
        uint64 const zoneKey = MakeZoneWakeKey(player->GetMapId(), zoneId);

        std::lock_guard<std::mutex> lock(s_wandererWakeMutex);

        uint32& nextWakeMs = s_nextWandererWakeByZone[zoneKey];
        if (nextWakeMs && int32(nowMs - nextWakeMs) < 0)
            return false;

        nextWakeMs = nowMs + CZA_WAKE_WANDERERS_COOLDOWN_MS;
        return true;
    }

    static uint32 GetAuraForZone(uint32 zoneId)
    {
        auto itr = s_zoneToAura.find(zoneId);
        if (itr == s_zoneToAura.end())
            return 0;

        return itr->second;
    }

    static bool IsManagedAura(uint32 spellId)
    {
        return s_managedAuraSet.find(spellId) != s_managedAuraSet.end();
    }

    static void LogRuntimeUnknownSpellOnce(uint32 spellId, uint32 zoneId)
    {
        std::lock_guard<std::mutex> lock(s_cacheMutex);

        if (!s_runtimeUnknownSpellWarnings.insert(spellId).second)
            return;

        LOG_WARN("module",
            "CustomZoneAuraController: Runtime cannot add zone aura spell {} for zone {} because SpellMgr still does not know this spell. "
            "If this is a custom spell, verify it is loaded into the SERVER spell store, not only the client DBC.",
            spellId, zoneId);
    }

    static void RemoveManagedZoneAurasExcept(Unit* target, uint32 keepSpellId)
    {
        if (!target)
            return;

        for (uint32 spellId : s_managedAuraSpellIds)
        {
            if (!spellId)
                continue;

            if (spellId == keepSpellId)
                continue;

            if (!target->HasAura(spellId))
                continue;

            target->RemoveAurasDueToSpell(spellId);

            if constexpr (CZA_LOG_CHANGES)
            {
                LOG_INFO("module", "CustomZoneAuraController: Removed managed aura {} from {}.",
                    spellId, target->GetGUID().ToString());
            }
        }
    }

    static void LoadFromDBLocked()
    {
        s_zoneToAura.clear();
        s_managedAuraSet.clear();
        s_managedAuraSpellIds.clear();
        s_runtimeUnknownSpellWarnings.clear();

        QueryResult result = WorldDatabase.Query(
            "SELECT `zoneId`, `spellId` "
            "FROM `custom_zone_auras` "
            "WHERE `enabled` = 1 "
            "ORDER BY `zoneId` ASC"
        );

        if (!result)
        {
            s_loaded = true;
            LOG_INFO("module", "CustomZoneAuraController: No enabled rows found in `custom_zone_auras`.");
            return;
        }

        uint32 loaded = 0;
        uint32 skipped = 0;
        uint32 duplicates = 0;
        uint32 unresolvedAtLoad = 0;

        do
        {
            Field* fields = result->Fetch();

            uint32 zoneId = fields[0].Get<uint32>();
            uint32 spellId = fields[1].Get<uint32>();

            if (!zoneId || !spellId)
            {
                ++skipped;
                continue;
            }

            /*
             * Do NOT skip custom spells just because SpellMgr does not see them here.
             *
             * Some custom spell data may not be visible at this exact load point.
             * Even if it is never visible, runtime AddAura is guarded later.
             *
             * The important thing is that the mapping remains cached.
             */
            if (!sSpellMgr->GetSpellInfo(spellId))
            {
                LOG_WARN("module",
                    "CustomZoneAuraController: Zone {} maps to spell {}, but SpellMgr does not see it during cache load. Keeping mapping anyway.",
                    zoneId, spellId);

                ++unresolvedAtLoad;
            }

            auto insertResult = s_zoneToAura.emplace(zoneId, spellId);
            if (!insertResult.second)
            {
                LOG_WARN("module", "CustomZoneAuraController: Duplicate enabled zoneId {} found. Keeping spell {}, ignoring spell {}.",
                    zoneId, insertResult.first->second, spellId);

                ++duplicates;
                continue;
            }

            if (s_managedAuraSet.insert(spellId).second)
                s_managedAuraSpellIds.push_back(spellId);

            ++loaded;

        } while (result->NextRow());

        s_loaded = true;

        LOG_INFO("module",
            "CustomZoneAuraController: Loaded {} zone aura mapping(s), {} managed aura spell(s), skipped {} invalid row(s), ignored {} duplicate row(s), {} unresolved at load.",
            loaded,
            static_cast<uint32>(s_managedAuraSpellIds.size()),
            skipped,
            duplicates,
            unresolvedAtLoad);
    }

    static void LoadFromDB()
    {
        std::lock_guard<std::mutex> lock(s_cacheMutex);
        LoadFromDBLocked();
    }

    static void EnsureLoaded()
    {
        if (s_loaded)
            return;

        std::lock_guard<std::mutex> lock(s_cacheMutex);

        if (s_loaded)
            return;

        LOG_WARN("module", "CustomZoneAuraController: Cache was not loaded before first periodic tick. Loading lazily now.");
        LoadFromDBLocked();
    }

    static bool HasPeriodicDummyEffect(SpellInfo const* spellInfo)
    {
        if (!spellInfo)
            return false;

        return spellInfo->Effects[EFFECT_0].ApplyAuraName == SPELL_AURA_PERIODIC_DUMMY ||
            spellInfo->Effects[EFFECT_1].ApplyAuraName == SPELL_AURA_PERIODIC_DUMMY ||
            spellInfo->Effects[EFFECT_2].ApplyAuraName == SPELL_AURA_PERIODIC_DUMMY;
    }

    static void Evaluate(Unit* target)
    {
        EnsureLoaded();

        if (!target)
            return;

        if (!target->IsInWorld())
            return;

        if (target->IsDuringRemoveFromWorld())
            return;

        if (Player const* player = target->ToPlayer(); ShouldWakeInactiveWanderers(player))
            BotMgr::WakeInactiveWanderersInZone(player);

        uint32 zoneId = target->GetZoneId();
        uint32 desiredAura = GetAuraForZone(zoneId);

        if constexpr (CZA_TRACE_TICKS)
        {
            LOG_INFO("module", "CustomZoneAuraController: Tick target={} map={} zone={} area={} desiredAura={}.",
                target->GetGUID().ToString(),
                target->GetMapId(),
                zoneId,
                target->GetAreaId(),
                desiredAura);
        }

        if (desiredAura)
        {
            bool hadDesiredAura = target->HasAura(desiredAura);

            /*
             * Remove any other aura managed by this system.
             * Keep the desired aura if already present.
             */
            RemoveManagedZoneAurasExcept(target, desiredAura);

            /*
             * Only add if missing.
             */
            if (!hadDesiredAura && !target->HasAura(desiredAura))
            {
                /*
                 * Runtime guard:
                 * If SpellMgr still cannot see this spell, AddAura will not work reliably.
                 * Log once instead of spamming every periodic tick.
                 */
                if (!sSpellMgr->GetSpellInfo(desiredAura))
                {
                    LogRuntimeUnknownSpellOnce(desiredAura, zoneId);
                    return;
                }

                target->AddAura(desiredAura, target);

                if constexpr (CZA_LOG_CHANGES)
                {
                    LOG_INFO("module", "CustomZoneAuraController: Added zone aura {} to {} in zone {}.",
                        desiredAura, target->GetGUID().ToString(), zoneId);
                }
            }

            return;
        }

        /*
         * No configured aura for this zone.
         * Remove any aura managed by this system.
         */
        RemoveManagedZoneAurasExcept(target, 0);
    }
}

class custom_zone_aura_controller_worldscript : public WorldScript
{
public:
    custom_zone_aura_controller_worldscript() : WorldScript("custom_zone_aura_controller_worldscript") {}

    void OnLoadCustomDatabaseTable() override
    {
        CustomZoneAuraController::LoadFromDB();
    }
};

class spell_custom_zone_aura_controller : public AuraScript
{
    PrepareAuraScript(spell_custom_zone_aura_controller);

    bool Validate(SpellInfo const* spellInfo) override
    {
        if (!spellInfo)
            return false;

        if (spellInfo->Effects[EFFECT_0].Effect != SPELL_EFFECT_APPLY_AURA ||
            spellInfo->Effects[EFFECT_0].ApplyAuraName != SPELL_AURA_PERIODIC_DUMMY)
        {
            LOG_ERROR("module",
                "spell_custom_zone_aura_controller: Controller spell {} must have EFFECT_0 as SPELL_EFFECT_APPLY_AURA / SPELL_AURA_PERIODIC_DUMMY.",
                spellInfo->Id);

            return false;
        }

        return true;
    }

    void HandlePeriodic(AuraEffect const* /*aurEff*/)
    {
        CustomZoneAuraController::Evaluate(GetTarget());
    }

    void Register() override
    {
        OnEffectPeriodic += AuraEffectPeriodicFn(
            spell_custom_zone_aura_controller::HandlePeriodic,
            EFFECT_0,
            SPELL_AURA_PERIODIC_DUMMY
        );
    }
};

enum PhaseDriftSpells
{
    SPELL_PHASE_DRIFT_PROC_1 = 502626,
    SPELL_PHASE_DRIFT_PROC_2 = 502639,
    SPELL_PHASE_DRIFT_PROC_3 = 502644,
    SPELL_PHASE_DRIFT_PROC_4 = 502641,
    SPELL_PHASE_DRIFT_PROC_5 = 502642,
    SPELL_PHASE_DRIFT_PROC_6 = 502643,
    SPELL_PHASE_DRIFT_PROC_7 = 61585,
    SPELL_PHASE_DRIFT_PROC_8 = 72149,
    SPELL_PHASE_DRIFT_PROC_9 = 62522
};

class spell_custom_phase_drift : public SpellScript
{
    PrepareSpellScript(spell_custom_phase_drift);

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo(
            {
                SPELL_PHASE_DRIFT_PROC_1,
                SPELL_PHASE_DRIFT_PROC_2,
                SPELL_PHASE_DRIFT_PROC_3,
                SPELL_PHASE_DRIFT_PROC_4,
                SPELL_PHASE_DRIFT_PROC_5,
                SPELL_PHASE_DRIFT_PROC_6,
                SPELL_PHASE_DRIFT_PROC_7,
                SPELL_PHASE_DRIFT_PROC_8,
                SPELL_PHASE_DRIFT_PROC_9
            });
    }

    void HandleDummy(SpellEffIndex /*effIndex*/)
    {
        Unit* target = GetHitUnit();

        if (!target)
            target = GetCaster();

        if (!target)
            return;

        if (!target->IsInWorld())
            return;

        if (target->IsDuringRemoveFromWorld())
            return;

        if (target->IsMounted())
            return;

        uint32 roll = urand(1, 100);
        uint32 spellId = 0;

        if (roll <= 10)
            spellId = SPELL_PHASE_DRIFT_PROC_1;
        else if (roll <= 25)
            spellId = SPELL_PHASE_DRIFT_PROC_2;
        else if (roll <= 30)
            spellId = SPELL_PHASE_DRIFT_PROC_3;
        else if (roll <= 40)
            spellId = SPELL_PHASE_DRIFT_PROC_4;
        else if (roll <= 48)
            spellId = SPELL_PHASE_DRIFT_PROC_5;
        else if (roll <= 58)
            spellId = SPELL_PHASE_DRIFT_PROC_6;
        else if (roll <= 78)
            spellId = SPELL_PHASE_DRIFT_PROC_7;
        else if (roll <= 88)
            spellId = SPELL_PHASE_DRIFT_PROC_8;
        else if (roll <= 90)
            spellId = SPELL_PHASE_DRIFT_PROC_9;
        else
            return;

        SpellInfo const* spellInfo = sSpellMgr->GetSpellInfo(spellId);
        if (spellInfo && spellInfo->HasAnyAura())
            target->AddAura(spellId, target);
        else
            target->CastSpell(target, spellId, true);
    }

    void Register() override
    {
        OnEffectHitTarget += SpellEffectFn(
            spell_custom_phase_drift::HandleDummy,
            EFFECT_0,
            SPELL_EFFECT_DUMMY
        );
    }
};

class custom_blades_edge_zone_aura : public SpellScriptLoader
{
public:
    custom_blades_edge_zone_aura() : SpellScriptLoader("custom_blades_edge_zone_aura") {}

    class custom_blades_edge_zone_aura_AuraScript : public AuraScript
    {
        PrepareAuraScript(custom_blades_edge_zone_aura_AuraScript);

        void HandlePeriodic(AuraEffect const* aurEff)
        {
            if (!aurEff)
                return;

            SpellInfo const* spellInfo = aurEff->GetSpellInfo();
            if (!spellInfo)
                return;

            uint8 effIndex = aurEff->GetEffIndex();

            if (spellInfo->Effects[effIndex].TriggerSpell != 502636)
                return;

            // 30% chance to stop the periodic trigger before 502636 is cast.
            if (roll_chance_i(30))
                PreventDefaultAction();
        }

        void Register() override
        {
            // Change EFFECT_0 to EFFECT_1 or EFFECT_2 if the aura's periodic trigger effect
            // is not in slot 0.
            OnEffectPeriodic += AuraEffectPeriodicFn(
                custom_blades_edge_zone_aura_AuraScript::HandlePeriodic,
                EFFECT_0,
                SPELL_AURA_PERIODIC_TRIGGER_SPELL
            );
        }
    };

    AuraScript* GetAuraScript() const override
    {
        return new custom_blades_edge_zone_aura_AuraScript();
    }
};

void AddSC_CustomAreaAuras()
{
    new custom_zone_aura_controller_worldscript();

    RegisterSpellScript(spell_custom_zone_aura_controller);
    RegisterSpellScript(spell_custom_phase_drift);
    new custom_blades_edge_zone_aura();
}
