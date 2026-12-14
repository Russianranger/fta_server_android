/*
 * MapCreatureRates "QuickBalance-style" apply layer
 * - Keeps MapCreatureRates config model (per-map, per-rank; HP/Damage/SpellDamage).
 * - Stops mutating base weapon ranges at spawn.
 * - Scales outgoing damage per-hit (melee, white damage, spells, DoTs) via UnitScript hooks,
 *   modeled after QuickBalance's UnitScript approach. SpellDamage also scales ordinary NPC
 *   direct healing and HoTs; percentage/max-health heals and leech healing are excluded.
 * - Preserves ratio on HP scaling at spawn/respawn (SetCreateHealth/SetMaxHealth).
 * - Always skips NPCBots, player-controlled units, and player/NPCBot-owned pets or totems.
 * - Skips activated Timewalking instances; Timewalking owns scaling there.
 * - Master toggle: Mcr.Enable (1=on [default], 0=off).
 *
 * Build: add this TU to your module. Requires MapCreatureRates.h/.cpp present.
 */

#include "ScriptMgr.h"
#include "Creature.h"
#include "Unit.h"
#include "Map.h"
#include "SpellInfo.h"
#include "Log.h"
#include "Config.h"
#include "DataMap.h"
#include "MapCreatureRates.h"
#include "../HolidayEncounterScaling.h"
#include "../DarkPortalSiege.h"
#include "../WellOfEternity/well_of_eternity_raid.h"
#include "Object.h"
#include "TemporarySummon.h"
#include "DatabaseEnv.h"          // WorldDatabase, QueryResult
#include <algorithm>
#include <cmath>
#include <limits>
#include <mutex>
#include <shared_mutex>
#include <unordered_map>

struct McrCreatureInfo : public DataMap::Base
{
    float HpMult = 1.0f;
    float DamageMult = 1.0f;
    float SpellMult = 1.0f;
    uint32 UnscaledBaseHP = 0;
    uint32 AppliedBaseHP = 0;
    uint32 ConfigSerial = 0;
    bool PendingDbHealthLoad = false;
    bool PendingInitialDamageRequirement = false;
    bool Active = false;
};

static constexpr char const* TIMEWALKING_MCR_EXCLUSION_KEY = "Timewalking.McrExcluded";
static constexpr char const* TIMEWALKING_MCR_CLAIMED_CREATURE_KEY = "Timewalking.McrClaimedCreature";
static constexpr uint32 DARK_PORTAL_NEUTRAL_FACTION = 35;
static constexpr uint32 DARK_PORTAL_COALITION_FACTION = 250;
static constexpr uint32 WELL_OF_ETERNITY_STORY_FACTION = 35;

static inline bool IsTimewalkingExclusiveMap(Creature* c)
{
    if (!c)
        return false;

    Map* map = c->GetMap();
    return map && map->CustomData.Get<DataMap::Base>(TIMEWALKING_MCR_EXCLUSION_KEY);
}

static inline bool IsNpcBotUnit(Unit* unit)
{
    if (!unit || unit->GetTypeId() != TYPEID_UNIT)
        return false;

    Creature* creature = unit->ToCreature();
    return creature && creature->IsNPCBot();
}

static inline bool ShouldSkipCreature(Creature* c)
{
    if (!c)
        return true;

    // Holiday bosses and their adds use one encounter-owned level/stat profile.
    if (HolidayEncounter::IsManagedEntry(c->GetEntry()))
        return true;

    if (c->IsNPCBotOrPet())
        return true;

    if (c->IsControlledByPlayer())
        return true;

    if (c->IsCreatedByPlayer())
        return true;

    // The siege's allied defenders are an encounter objective, not enemy tuning.
    // Raising Legion rates must not also buff the garrison or its healing. Check
    // template faction so temporary reaction changes cannot toggle their scaling.
    if (DarkPortalSiege::IsSiegeMap(c->GetMapId()))
        if (CreatureTemplate const* creatureTemplate = c->GetCreatureTemplate())
            if (creatureTemplate->faction == DARK_PORTAL_NEUTRAL_FACTION
                || creatureTemplate->faction == DARK_PORTAL_COALITION_FACTION)
                return true;

    // Story allies keep their authored support strength. Portal crystals remain
    // eligible even while neutral so entry overrides persist through exposure.
    if (c->GetMapId() == FTAWell::MAP_ID && c->GetEntry() != FTAWell::NPC_PORTAL_CORE)
        if (CreatureTemplate const* creatureTemplate = c->GetCreatureTemplate())
            if (creatureTemplate->faction == WELL_OF_ETERNITY_STORY_FACTION)
                return true;

    if (c->IsPet() || c->IsTotem())
    {
        Unit* owner = c->GetCharmerOrOwner();
        if (!owner)
            owner = c->GetCreator();

        if (owner && (owner->GetTypeId() == TYPEID_PLAYER || IsNpcBotUnit(owner)))
            return true;
    }

    // Generic temporary summons are not always Pets/Totems. Follow the ownership
    // chain so player and NPCBot-created combat helpers never inherit map rates.
    Unit* controller = c;
    for (uint8 depth = 0; controller && depth < 8; ++depth)
    {
        if (controller->GetTypeId() == TYPEID_PLAYER || IsNpcBotUnit(controller)
            || controller->IsControlledByPlayer() || controller->IsCreatedByPlayer())
            return true;

        Unit* next = controller->GetCharmerOrOwner();
        if (!next)
            next = controller->GetCreator();
        if (!next)
            if (TempSummon* summon = controller->ToTempSummon())
                next = summon->GetSummonerUnit();
        if (!next || next == controller)
            break;
        controller = next;
    }

    return false;
}

static char const* RankName(int32 r)
{
    switch (r)
    {
    case CREATURE_ELITE_NORMAL:    return "Normal";
    case CREATURE_ELITE_ELITE:     return "Elite";
    case CREATURE_ELITE_RAREELITE: return "RareElite";
    case CREATURE_ELITE_WORLDBOSS: return "WorldBoss";
    case CREATURE_ELITE_RARE:      return "Rare";
    default:                       return "Unknown";
    }
}

static float NormalizeMultiplier(float mult)
{
    return std::isfinite(mult) && mult > 0.0f ? mult : 1.0f;
}

static uint32 ScaleUInt32(uint32 value, float mult, uint32 minValue)
{
    if (!value)
        return minValue;

    double scaled = double(value) * double(NormalizeMultiplier(mult));
    if (!std::isfinite(scaled) || scaled >= double(std::numeric_limits<uint32>::max()))
        return std::numeric_limits<uint32>::max();

    return std::max(uint32(std::round(scaled)), minValue);
}

static uint32 ScaleHealthValue(uint32 value, float mult)
{
    return ScaleUInt32(value, mult, 1u);
}

static uint32 ScaleDamageValue(uint32 value, float mult)
{
    return ScaleUInt32(value, mult, 0u);
}

static bool IsScalableSpellHealing(SpellInfo const* spellInfo)
{
    if (!spellInfo)
        return false;

    // Leech healing is derived from damage that MCR already scales. Scaling the
    // returned healing again would apply SpellDamage twice to the same output.
    if (spellInfo->HasEffect(SPELL_EFFECT_HEALTH_LEECH)
        || spellInfo->HasAura(SPELL_AURA_PERIODIC_LEECH))
        return false;

    // These mechanics are already expressed relative to max health. SpellDamage
    // is an output multiplier, not a rewrite of percentage-based mechanics.
    if (spellInfo->HasEffect(SPELL_EFFECT_HEAL_PCT)
        || spellInfo->HasEffect(SPELL_EFFECT_HEAL_MAX_HEALTH)
        || spellInfo->HasAura(SPELL_AURA_OBS_MOD_HEALTH))
        return false;

    return spellInfo->HasEffect(SPELL_EFFECT_HEAL)
        || spellInfo->HasEffect(SPELL_EFFECT_HEAL_MECHANICAL)
        || spellInfo->HasAura(SPELL_AURA_PERIODIC_HEAL)
        || spellInfo->HasAura(SPELL_AURA_PERIODIC_HEALTH_FUNNEL);
}

static uint32 GetBaseHealthModifier(Creature const* c)
{
    if (!c)
        return 0;

    double value = double(c->GetFlatModifierValue(UNIT_MOD_HEALTH, BASE_VALUE));
    if (!std::isfinite(value) || value <= 0.0)
        return 0;
    if (value >= double(std::numeric_limits<uint32>::max()))
        return std::numeric_limits<uint32>::max();
    return std::max<uint32>(1u, uint32(std::round(value)));
}

static void RememberUnscaledHealth(Creature* c, McrCreatureInfo* info)
{
    if (!c || !info)
        return;

    uint32 currentBase = GetBaseHealthModifier(c);
    if (!currentBase)
        currentBase = std::max<uint32>(1u, c->GetMaxHealth());

    // SelectLevel/UpdateEntry can replace the base modifier. Detect that reset without
    // treating TOTAL_VALUE/TOTAL_PCT health auras as a new unscaled baseline.
    if (!info->UnscaledBaseHP || !info->AppliedBaseHP || currentBase != info->AppliedBaseHP)
        info->UnscaledBaseHP = currentBase;
}

static void ApplyHpScale(Creature* c, McrCreatureInfo* info)
{
    if (!c || !info || !info->UnscaledBaseHP)
        return;

    uint32 oldMax = c->GetMaxHealth();
    if (!oldMax)
        return;

    uint32 oldHealth = c->GetHealth();
    uint32 oldPlayerDamageReq = c->GetPlayerDamageReq();
    bool wasAlive = c->IsAlive() && oldHealth != 0;
    double ratio = double(oldHealth) / double(oldMax);
    uint32 newBase = ScaleHealthValue(info->UnscaledBaseHP, info->HpMult);

    // Creature::UpdateMaxHealth derives max HP from UNIT_MOD_HEALTH. Updating only
    // UNIT_FIELD_MAXHEALTH is temporary and is lost on an aura/stat refresh.
    c->SetCreateHealth(newBase);
    c->SetStatFlatModifier(UNIT_MOD_HEALTH, BASE_VALUE, float(newBase));
    if (c->IsTotem())
        c->SetMaxHealth(newBase); // Totem::UpdateMaxHealth is intentionally a no-op.
    else
        c->UpdateMaxHealth();
    if (!c->GetMaxHealth())
        c->SetMaxHealth(1);

    uint32 newMax = c->GetMaxHealth();
    if (newMax < oldMax && oldPlayerDamageReq)
    {
        uint32 adjustedRequirement = uint32((uint64(oldPlayerDamageReq) * uint64(newMax)) / uint64(oldMax));
        c->LowerPlayerDamageReq(oldPlayerDamageReq - adjustedRequirement, false);
    }

    if (!wasAlive)
        c->SetHealth(0);
    else
    {
        double newHealth = std::round(ratio * double(newMax));
        if (!std::isfinite(newHealth))
            newHealth = double(newMax);
        newHealth = std::clamp(newHealth, 1.0, double(newMax));
        c->SetHealth(uint32(newHealth));
    }

    info->AppliedBaseHP = newBase;
}

static void ResetPlayerDamageRequirementForMaxHealth(Creature* creature)
{
    if (!creature || !creature->IsAlive())
        return;

    // ResetPlayerDamageReq uses current health. Initial DB spawns can legitimately
    // load partially injured, but their loot threshold must still use max health.
    uint32 currentHealth = creature->GetHealth();
    creature->SetFullHealth();
    creature->ResetPlayerDamageReq();
    creature->SetHealth(std::min(currentHealth, creature->GetMaxHealth()));
}

/* ---------------------------
 *  Override table (optional)
 * ---------------------------
 * Table: world.mcr_creature_override
 * Columns: entry (PK), hp_mult (float), damage_mult (float), spell_mult (float)
 * Semantics: values > 0 replace the respective map/rank multipliers.
 *            values <= 0 or NULL mean "no override" for that attribute.
 *
 * The cache is refreshed at startup and on `.reload config` (same hook you use
 * already to reload MCR config). We honor the same master toggle (Mcr.Enable).  */
namespace
{
    struct McrOverrideRow
    {
        float hp = 0.0f;    // <= 0 means not set
        float dmg = 0.0f;   // <= 0 means not set
        float sp = 0.0f;    // <= 0 means not set
    };

    static std::unordered_map<uint32, McrOverrideRow> s_overrideByEntry;
    static std::shared_mutex s_overrideMutex;

    static bool IsValidOverride(float value)
    {
        return std::isfinite(value) && value > 0.0f;
    }

    static void McrReloadOverrides()
    {
        std::unordered_map<uint32, McrOverrideRow> reloaded;

        // COUNT(*) always returns a row for an existing table, including when it
        // is genuinely empty. This lets us distinguish an intentional empty
        // override set from a query/table failure without discarding a working
        // cache during a transient database problem.
        if (MapCreatureRates::IsEnabled())
        {
            QueryResult countResult = WorldDatabase.Query("SELECT COUNT(*) FROM mcr_creature_override");
            if (!countResult)
            {
                LOG_ERROR("server.loading", "MapCreatureRates: could not query the creature override table; preserving the previous override cache.");
                return;
            }

            uint64 expectedRows = countResult->Fetch()[0].Get<uint64>();
            if (!expectedRows)
            {
                LOG_INFO("server.loading", "MapCreatureRates: creature override table is empty; using map/rank config only.");
            }
            // Load all rows once. Nulls become 0.0f (interpreted as "no override").
            else
                if (QueryResult res = WorldDatabase.Query(
                    "SELECT entry, COALESCE(hp_mult,0), COALESCE(damage_mult,0), COALESCE(spell_mult,0) "
                    "FROM mcr_creature_override"))
                {
                    do
                    {
                        Field* f = res->Fetch();
                        uint32 entry = f[0].Get<uint32>();
                        McrOverrideRow row;
                        row.hp = f[1].Get<float>();
                        row.dmg = f[2].Get<float>();
                        row.sp = f[3].Get<float>();
                        reloaded.emplace(entry, row);
                    } while (res->NextRow());

                    LOG_INFO("server.loading", "MapCreatureRates: loaded {} creature override rows.", uint32(reloaded.size()));
                }
                else
                {
                    LOG_ERROR("server.loading", "MapCreatureRates: creature override rows could not be loaded; preserving the previous override cache.");
                    return;
                }
        }

        {
            std::unique_lock<std::shared_mutex> lock(s_overrideMutex);
            s_overrideByEntry.swap(reloaded);
        }

        // Map/rank settings reload before this cache. A second generation closes
        // the small interval in which a map thread could observe new rates with
        // the previous override cache.
        MapCreatureRates::Instance().NotifyOverrideReload();
    }

    static bool TryGetOverride(uint32 entry, McrOverrideRow& out)
    {
        std::shared_lock<std::shared_mutex> lock(s_overrideMutex);
        auto it = s_overrideByEntry.find(entry);
        if (it == s_overrideByEntry.end())
            return false;
        out = it->second;
        return true;
    }
}

// Refresh overrides at the same time as the map/rank configuration.
class Mcr_Override_WorldScript final : public WorldScript
{
public:
    Mcr_Override_WorldScript() : WorldScript("Mcr_Override_WorldScript", { WORLDHOOK_ON_AFTER_CONFIG_LOAD }) {}

    void OnAfterConfigLoad(bool /*reload*/) override
    {
        McrReloadOverrides();
    }
};

static void PrepareForCreature(Creature* c, bool nativeStatsReset = false, bool deferDbHealth = false)
{
    if (!MapCreatureRates::IsEnabled())
        return;

    if (!c)
        return;

    if (ShouldSkipCreature(c))
        return;

    if (IsTimewalkingExclusiveMap(c))
        return;

    int32 rank = c->IsPet() ? CREATURE_ELITE_NORMAL
        : (c->GetCreatureTemplate() ? int32(c->GetCreatureTemplate()->rank) : CREATURE_ELITE_NORMAL);
    uint32 mapId = c->GetMapId();

    // Capture map rates, overrides, and their generation consistently across a
    // possible `.reload config` running on another thread.
    float mHP;
    float mDMG;
    float mSD;
    McrOverrideRow ov{};
    bool hasOv;
    uint32 configSerial;
    uint32 serialAfter;
    do
    {
        configSerial = MapCreatureRates::Instance().GetConfigSerial();
        mHP = MapCreatureRates::Instance().Get(mapId, rank, McrKind::HP);
        mDMG = MapCreatureRates::Instance().Get(mapId, rank, McrKind::Damage);
        mSD = MapCreatureRates::Instance().Get(mapId, rank, McrKind::SpellDamage);
        ov = McrOverrideRow{};
        hasOv = TryGetOverride(c->GetEntry(), ov);
        serialAfter = MapCreatureRates::Instance().GetConfigSerial();
    } while (configSerial != serialAfter);

    auto* info = c->CustomData.GetDefault<McrCreatureInfo>("MCR.Info");
    if (nativeStatsReset)
    {
        // SelectLevel has just installed a fresh native health base. Recapture it
        // explicitly even if it happens to equal the previous scaled value.
        info->UnscaledBaseHP = GetBaseHealthModifier(c);
        info->AppliedBaseHP = 0;
        info->PendingDbHealthLoad = deferDbHealth;
        if (!c->IsInWorld())
            info->PendingInitialDamageRequirement = true;
    }
    RememberUnscaledHealth(c, info);

    bool usesOverride = hasOv && (IsValidOverride(ov.hp) || IsValidOverride(ov.dmg) || IsValidOverride(ov.sp));
    info->HpMult = NormalizeMultiplier((hasOv && IsValidOverride(ov.hp)) ? ov.hp : mHP);
    info->DamageMult = NormalizeMultiplier((hasOv && IsValidOverride(ov.dmg)) ? ov.dmg : mDMG);
    info->SpellMult = NormalizeMultiplier((hasOv && IsValidOverride(ov.sp)) ? ov.sp : mSD);

    if (!deferDbHealth)
    {
        ApplyHpScale(c, info);
        info->PendingDbHealthLoad = false;
    }
    info->ConfigSerial = configSerial;
    info->Active = true;

    if (info->HpMult != 1.0f || info->DamageMult != 1.0f || info->SpellMult != 1.0f)
    {
        if (usesOverride)
            LOG_DEBUG("server.scripts", "MCR[OVERRIDE]: entry={} map={} rank={}({}) HPx={} DMGx={} SPELLx={}",
                c->GetEntry(), mapId, rank, RankName(rank), info->HpMult, info->DamageMult, info->SpellMult);
        else
            LOG_DEBUG("server.scripts", "MCR: map={} rank={}({}) HPx={} DMGx={} SPELLx={}",
                mapId, rank, RankName(rank), info->HpMult, info->DamageMult, info->SpellMult);
    }
}

static void RestoreCreature(Creature* creature, McrCreatureInfo* info)
{
    if (!creature || !info || !info->Active)
        return;

    RememberUnscaledHealth(creature, info);
    info->HpMult = 1.0f;
    info->DamageMult = 1.0f;
    info->SpellMult = 1.0f;
    ApplyHpScale(creature, info);
    info->PendingDbHealthLoad = false;
    info->PendingInitialDamageRequirement = false;
    info->ConfigSerial = MapCreatureRates::Instance().GetConfigSerial();
    info->Active = false;
}

static void DetachCreaturePreservingCurrentStats(McrCreatureInfo* info)
{
    if (!info)
        return;

    info->HpMult = 1.0f;
    info->DamageMult = 1.0f;
    info->SpellMult = 1.0f;
    info->UnscaledBaseHP = 0;
    info->AppliedBaseHP = 0;
    info->PendingDbHealthLoad = false;
    info->PendingInitialDamageRequirement = false;
    info->ConfigSerial = MapCreatureRates::Instance().GetConfigSerial();
    info->Active = false;
}

static void FinalizePendingCreatureInitialization(Creature* creature)
{
    if (!creature)
        return;

    McrCreatureInfo* info = creature->CustomData.Get<McrCreatureInfo>("MCR.Info");
    if (!info)
        return;

    bool resetDamageRequirement = info->PendingInitialDamageRequirement;
    bool shouldOwnCreature = MapCreatureRates::IsEnabled()
        && !ShouldSkipCreature(creature) && !IsTimewalkingExclusiveMap(creature);
    if (info->Active && !shouldOwnCreature)
    {
        if (IsTimewalkingExclusiveMap(creature)
            && creature->CustomData.Get<DataMap::Base>(TIMEWALKING_MCR_CLAIMED_CREATURE_KEY))
            DetachCreaturePreservingCurrentStats(info);
        else
            RestoreCreature(creature, info);
    }
    else if (info->PendingDbHealthLoad)
    {
        if (shouldOwnCreature)
            PrepareForCreature(creature);
    }

    info = creature->CustomData.Get<McrCreatureInfo>("MCR.Info");
    if (!info)
        return;

    resetDamageRequirement = resetDamageRequirement || info->PendingInitialDamageRequirement;
    if (resetDamageRequirement)
    {
        // Creature addons and persisted DB health have both been installed by
        // the pre-AI lifecycle point. Build loot credit from the final max HP.
        ResetPlayerDamageRequirementForMaxHealth(creature);
        info->PendingInitialDamageRequirement = false;
    }
}

static McrCreatureInfo* GetPreparedInfo(Creature* creature)
{
    if (!creature || ShouldSkipCreature(creature) || IsTimewalkingExclusiveMap(creature))
        return nullptr;

    McrCreatureInfo* info = creature->CustomData.Get<McrCreatureInfo>("MCR.Info");
    uint32 serial = MapCreatureRates::Instance().GetConfigSerial();
    if (!info || !info->Active || info->ConfigSerial != serial)
    {
        PrepareForCreature(creature);
        info = creature->CustomData.Get<McrCreatureInfo>("MCR.Info");
    }

    return info && info->Active ? info : nullptr;
}

class Mcr_AllCreatureScript final : public AllCreatureScript
{
public:
    Mcr_AllCreatureScript() : AllCreatureScript("Mcr_AllCreatureScript") {}

    void OnCreatureAddWorld(Creature* creature) override
    {
        if (MapCreatureRates::IsEnabled())
            PrepareForCreature(creature);

        FinalizePendingCreatureInitialization(creature);
    }

    void OnBeforeCreatureAIInitialize(Creature* creature) override
    {
        FinalizePendingCreatureInitialization(creature);
    }

    void OnCreatureSelectLevel(CreatureTemplate const* /*cInfo*/, Creature* creature) override
    {
        if (!creature)
            return;

        // Core has just installed a fresh native stat block. Discard any prior
        // applied baseline even when MCR is now disabled, the unit is controlled,
        // or Timewalking owns the map; otherwise an equal numeric HP value can be
        // mistaken for the previous MCR-applied base during later restoration.
        if (McrCreatureInfo* oldInfo = creature->CustomData.Get<McrCreatureInfo>("MCR.Info"))
            DetachCreaturePreservingCurrentStats(oldInfo);

        if (MapCreatureRates::IsEnabled())
        {
            // LoadCreatureFromDB writes a non-regenerating spawn's persisted
            // current health after SelectLevel. Defer HP scaling until the
            // pre-AI add-world hook so that value is interpreted against the
            // native max-health baseline.
            bool deferDbHealth = creature->GetSpawnId()
                && !creature->isRegeneratingHealth() && !creature->IsInWorld();
            PrepareForCreature(creature, true, deferDbHealth);
        }
    }

    void OnAllCreatureUpdate(Creature* creature, uint32 /*diff*/) override
    {
        if (!creature)
            return;

        McrCreatureInfo* info = creature->CustomData.Get<McrCreatureInfo>("MCR.Info");
        if (IsTimewalkingExclusiveMap(creature))
        {
            // Timewalking owns this map. Clear MCR state left on creatures that
            // loaded before activation. Preserve an already-applied Timewalking
            // base; otherwise restore excluded/dead creatures to their native HP.
            if (info && info->Active)
            {
                if (creature->CustomData.Get<DataMap::Base>(TIMEWALKING_MCR_CLAIMED_CREATURE_KEY))
                    DetachCreaturePreservingCurrentStats(info);
                else
                    RestoreCreature(creature, info);
            }
            return;
        }

        bool shouldApply = MapCreatureRates::IsEnabled() && !ShouldSkipCreature(creature);
        uint32 serial = MapCreatureRates::Instance().GetConfigSerial();

        if (shouldApply)
        {
            if (!info || !info->Active || info->PendingDbHealthLoad || info->ConfigSerial != serial)
                PrepareForCreature(creature);
        }
        else if (info && info->Active)
            RestoreCreature(creature, info);
    }
};

class Mcr_UnitScript final : public UnitScript
{
public:
    Mcr_UnitScript() : UnitScript("Mcr_UnitScript", true, {
        UNITHOOK_MODIFY_PERIODIC_DAMAGE_AURAS_TICK,
        UNITHOOK_MODIFY_MELEE_DAMAGE,
        UNITHOOK_MODIFY_SPELL_DAMAGE_TAKEN,
        UNITHOOK_MODIFY_HEAL_RECEIVED
        }) {
    }

    // White main-hand/off-hand melee attacks
    void ModifyMeleeDamage(Unit* /*target*/, Unit* attacker, uint32& damage) override
    {
        if (!MapCreatureRates::IsEnabled() || damage == 0)
            return;

        if (!attacker || attacker->GetTypeId() != TYPEID_UNIT)
            return;

        Creature* c = attacker->ToCreature();
        if (!c || ShouldSkipCreature(c))
            return;

        if (IsTimewalkingExclusiveMap(c))
            return;

        McrCreatureInfo* info = GetPreparedInfo(c);
        float mult = NormalizeMultiplier(info ? info->DamageMult : 1.0f);
        if (mult != 1.0f)
            damage = ScaleDamageValue(damage, mult);
    }

    // Direct spell/ability damage (non-periodic)
    void ModifySpellDamageTaken(Unit* /*target*/, Unit* attacker, int32& damage, SpellInfo const* spellInfo) override
    {
        if (!MapCreatureRates::IsEnabled() || damage <= 0)
            return;

        if (!attacker || attacker->GetTypeId() != TYPEID_UNIT)
            return;

        Creature* c = attacker->ToCreature();
        if (!c || ShouldSkipCreature(c))
            return;

        if (IsTimewalkingExclusiveMap(c))
            return;

        McrCreatureInfo* info = GetPreparedInfo(c);
        bool physical = spellInfo && spellInfo->GetSchoolMask() == SPELL_SCHOOL_MASK_NORMAL;
        float mult = NormalizeMultiplier(info ? (physical ? info->DamageMult : info->SpellMult) : 1.0f);
        if (mult == 1.0f)
            return;

        double scaled = double(damage) * double(mult);
        if (scaled > double(std::numeric_limits<int32>::max())) scaled = double(std::numeric_limits<int32>::max());
        if (scaled < double(std::numeric_limits<int32>::min())) scaled = double(std::numeric_limits<int32>::min());
        damage = int32(std::round(scaled));
    }

    // Periodic DoT ticks
    void ModifyPeriodicDamageAurasTick(Unit* /*target*/, Unit* attacker, uint32& damage, SpellInfo const* spellInfo) override
    {
        if (!MapCreatureRates::IsEnabled() || damage == 0)
            return;

        // Stay defensive if another caller ever routes a non-damage periodic
        // spell through this legacy hook. Only damage and leech ticks are MCR output.
        if (!spellInfo || (!spellInfo->HasAura(SPELL_AURA_PERIODIC_DAMAGE)
            && !spellInfo->HasAura(SPELL_AURA_PERIODIC_DAMAGE_PERCENT)
            && !spellInfo->HasAura(SPELL_AURA_PERIODIC_LEECH)))
            return;

        if (!attacker || attacker->GetTypeId() != TYPEID_UNIT)
            return;

        Creature* c = attacker->ToCreature();
        if (!c || ShouldSkipCreature(c))
            return;

        if (IsTimewalkingExclusiveMap(c))
            return;

        McrCreatureInfo* info = GetPreparedInfo(c);
        bool physical = spellInfo->GetSchoolMask() == SPELL_SCHOOL_MASK_NORMAL;
        float mult = NormalizeMultiplier(info ? (physical ? info->DamageMult : info->SpellMult) : 1.0f);
        if (mult != 1.0f)
            damage = ScaleDamageValue(damage, mult);
    }

    // Ordinary creature spell healing and HoTs use the same SpellDamage multiplier
    // as magical damage. Percentage/max-health heals and leech healing are excluded.
    void ModifyHealReceived(Unit* /*target*/, Unit* healer, uint32& heal, SpellInfo const* spellInfo) override
    {
        if (!MapCreatureRates::IsEnabled() || heal == 0 || !IsScalableSpellHealing(spellInfo))
            return;

        if (!healer || healer->GetTypeId() != TYPEID_UNIT)
            return;

        Creature* c = healer->ToCreature();
        if (!c || ShouldSkipCreature(c))
            return;

        if (IsTimewalkingExclusiveMap(c))
            return;

        McrCreatureInfo* info = GetPreparedInfo(c);
        float mult = NormalizeMultiplier(info ? info->SpellMult : 1.0f);
        if (mult != 1.0f)
            heal = ScaleDamageValue(heal, mult);
    }

    // NOTE: Intentionally NOT overriding DealDamage(). Using both DealDamage and the
    // specific Modify* hooks will double-scale. See UnitScript docs for hook list.
};

void AddSC_MapCreatureRates_Apply()
{
    new Mcr_Override_WorldScript();
    new Mcr_AllCreatureScript();
    new Mcr_UnitScript();
}
