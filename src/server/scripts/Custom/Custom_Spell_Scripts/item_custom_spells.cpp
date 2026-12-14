#include "ScriptMgr.h"
#include "Creature.h"
#include "CreatureAI.h"
#include "MotionMaster.h"
#include "StringFormat.h"
#include "SpellScript.h"
#include "Chat.h" 
#include "Player.h"
#include "SpellInfo.h"
#include "SharedDefines.h"
#include <cmath>                      // std::round, std::ceil

class spell_custom_xp_15 : public SpellScriptLoader
{
public:
    spell_custom_xp_15() : SpellScriptLoader("spell_custom_xp_15") { }
    class spell_custom_xp_15_SpellScript : public SpellScript
    {
        PrepareSpellScript(spell_custom_xp_15_SpellScript);

        void HandleOnHit()
        {
            Unit* caster = GetCaster();
            if (!caster || caster->GetTypeId() != TYPEID_PLAYER)
                return;
            Player* player = caster->ToPlayer();
            uint8 maxLevel = sWorld->getIntConfig(CONFIG_MAX_PLAYER_LEVEL);
            if (player->GetLevel() >= maxLevel)
                return;
            uint8 currentLevel = player->GetLevel();
            uint32 xpForLevel = sObjectMgr->GetXPForLevel(currentLevel);
            float xpPercent = (currentLevel >= 60) ? 0.02f : 0.15f;
            uint32 xpToGive = uint32(float(xpForLevel) * xpPercent);
            player->GiveXP(xpToGive, nullptr);
        }

        void Register() override
        {
            OnHit += SpellHitFn(spell_custom_xp_15_SpellScript::HandleOnHit);
        }
    };

    SpellScript* GetSpellScript() const override
    {
        return new spell_custom_xp_15_SpellScript();
    }
};

class spell_gel_dispenser : public SpellScriptLoader
{
public:
    spell_gel_dispenser() : SpellScriptLoader("spell_gel_dispenser") { }

    class spell_gel_dispenser_SpellScript : public SpellScript
    {
        PrepareSpellScript(spell_gel_dispenser_SpellScript);

        void HandleAfterCast()
        {
            Unit* caster = GetCaster();
            if (!caster)
                return;

            float currentHealthPct = (float)caster->GetHealth() / (float)caster->GetMaxHealth();
            if (currentHealthPct < 0.30f)
            {
                caster->CastSpell(caster, 300155, true); // emergency mitigation or bonus effect
            }
        }

        void Register() override
        {
            AfterCast += SpellCastFn(spell_gel_dispenser_SpellScript::HandleAfterCast);
        }
    };

    SpellScript* GetSpellScript() const override
    {
        return new spell_gel_dispenser_SpellScript();
    }
};

/*
 *  spell_custom_sub_health_proc.cpp
 *
 *  Generic “sub-X % health” proc-on-hit aura
 *  ──────────────────────────────────────────────────────────────
 *   • Effect 0 BasePoints  → HP-threshold percent   (e.g. 25 → 25 %)
 *   • Effect 1 TriggerSpell→ spell ID to cast once threshold is met
 *
 *  Database setup:
 *     +--------------+-------------------------------------------+
 *     | spell_template|                                          |
 *     |-------------- |------------------------------------------|
 *     | Effect 0      | BasePoints = threshold %                 |
 *     | ScriptName    | spell_custom_sub_health_proc             |
 *     +--------------+-------------------------------------------+
 *     spell_proc_event → decide WHEN it can proc (ProcFlags, etc.)
 */

class spell_custom_sub_health_proc : public AuraScript
{
    PrepareAuraScript(spell_custom_sub_health_proc);

    /* Gate the proc by current HP % ----------------------------------------*/
    bool CheckProc(ProcEventInfo& /*eventInfo*/)
    {
        Unit* owner = GetTarget();
        if (!owner || !owner->IsAlive())
            return false;

        SpellInfo const* info = GetSpellInfo();
        if (!info)
            return false;

        float thresholdPct = float(info->Effects[EFFECT_0].BasePoints) / 100.0f;
        if (thresholdPct <= 0.0f)
            return false;

        float hpPct = float(owner->GetHealth()) / float(owner->GetMaxHealth());
        return hpPct <= thresholdPct;           // TRUE → core will trigger spell
    }

    void Register() override
    {
        DoCheckProc += AuraCheckProcFn(
            spell_custom_sub_health_proc::CheckProc);
    }
};

/*
 *  Dynamically scales another aura’s stack count based on missing HP.
 *  ──────────────────────────────────────────────────────────────────
 *  • 0 stacks at 100 % HP
 *  • (MaxStacks) stacks at 0 % HP
 *    – MaxStacks is read from Effect 0.MiscValueB (default 100)
 *  • ≤ 30 % HP → apply Burning Intensity aura (Diesides)
 *    – AP-stack aura ID  = Effect 0.MiscValue
 *    – Intensity aura ID = Effect 0.BasePoints
 */

class spell_custom_health_stack_scale : public AuraScript
{
    PrepareAuraScript(spell_custom_health_stack_scale);

    void HandleProc(AuraEffect const*, ProcEventInfo&)
    {
        Unit* owner = GetTarget();
        if (!owner || !owner->IsAlive())
            return;

        /* ---------- 1.  Pull parameters from Effect 0 ---------- */
        SpellInfo const* info = GetSpellInfo();
        if (!info)
            return;

        const SpellEffectInfo& eff0 = info->Effects[EFFECT_0];

        uint32 apAuraId = eff0.MiscValue;           // AP-stack aura
        uint32 intensityAuraId = uint32(eff0.BasePoints);  // Burning Intensity aura
        uint8  maxStacks = uint8(eff0.MiscValueB ? eff0.MiscValueB : 100);
        uint8  thresholdPct = uint8(eff0.DieSides ? eff0.DieSides : 30); // default 30%

        if (!apAuraId || !intensityAuraId)
            return;

        /* ---------- 2.  Compute desired stack count ------------ */
        float hpFrac = float(owner->GetHealth()) / owner->GetMaxHealth(); // 1.0 → 0.0
        uint8 desiredStacks = uint8(maxStacks - std::floor(hpFrac * maxStacks));
        desiredStacks = std::clamp<uint8>(desiredStacks, 0, maxStacks);

        /* ---------- 3.  Maintain AP-stack aura ----------------- */
        Aura* apAura = owner->GetAura(apAuraId);
        if (!apAura)
        {
            owner->CastSpell(owner, apAuraId, true);
            apAura = owner->GetAura(apAuraId);
            if (!apAura)
                return;
        }

        if (desiredStacks == 0)
            apAura->Remove();
        else if (apAura->GetStackAmount() != desiredStacks)
            apAura->SetStackAmount(desiredStacks);

        /* ---------- 4.  Burning Intensity gate ---------------- */
        bool belowThreshold = hpFrac <= (thresholdPct / 100.0f);

        if (belowThreshold)
        {
            if (!owner->HasAura(intensityAuraId))          // already active? skip
                owner->CastSpell(owner, intensityAuraId, true);
        }
       // else if (owner->HasAura(intensityAuraId))          // above threshold → remove
       // {
      //      owner->RemoveAurasDueToSpell(intensityAuraId);
      //  }
    }

    void Register() override
    {
        OnEffectProc += AuraEffectProcFn(
            spell_custom_health_stack_scale::HandleProc,
            EFFECT_0, SPELL_AURA_DUMMY);
    }
};

class spell_warr_ubreakable_will_trigger : public SpellScriptLoader
{
public:
    spell_warr_ubreakable_will_trigger() : SpellScriptLoader("spell_warr_ubreakable_will_trigger") {}

    class spell_warr_ubreakable_will_trigger_AuraScript : public AuraScript
    {
        PrepareAuraScript(spell_warr_ubreakable_will_trigger_AuraScript);

        bool CheckProc(ProcEventInfo& eventInfo)
        {
            Unit* caster = GetCaster();
            if (!caster)
                return false;

            DamageInfo* damageInfo = eventInfo.GetDamageInfo();
            if (!damageInfo)
                return false;

            int32 damage = damageInfo->GetDamage();
            if (damage <= 0)
                return false;

            int32 remainingHealth = caster->GetHealth() - damage;

            // Check if the incoming damage would kill the caster
            if (remainingHealth <= 0)
            {
                // Set the caster's health to 10% of their maximum health to prevent death
                int32 newHealth = caster->CountPctFromMaxHealth(10);
                caster->SetHealth(newHealth);
                return true;
            }

            return false;
        }

        void Register() override
        {
            DoCheckProc += AuraCheckProcFn(spell_warr_ubreakable_will_trigger_AuraScript::CheckProc);
        }
    };

    AuraScript* GetAuraScript() const override
    {
        return new spell_warr_ubreakable_will_trigger_AuraScript();
    }
};

class spell_war_unbreakable_absorb : public SpellScriptLoader
{
public:
    spell_war_unbreakable_absorb() : SpellScriptLoader("spell_war_unbreakable_absorb") { }

    class spell_war_unbreakable_absorb_SpellScript : public SpellScript
    {
        PrepareSpellScript(spell_war_unbreakable_absorb_SpellScript);

        void HandleAfterCast()
        {
            Player* player = GetCaster()->ToPlayer();
            if (!player)
                return;
            
            int32 absorbAmount = static_cast<int32>(round(player->GetMaxHealth() * 0.35));

            Aura* shieldAura = player->GetAura(GetSpellInfo()->Id);
            if (shieldAura)
            {
                AuraEffect* absorbEffect = shieldAura->GetEffect(EFFECT_0);
                if (absorbEffect)
                {
                    absorbEffect->SetAmount(absorbAmount);
                }
            }
        }

        void Register() override
        {
            AfterCast += SpellCastFn(spell_war_unbreakable_absorb_SpellScript::HandleAfterCast);
        }
    };

    class spell_war_unbreakable_absorb_AuraScript : public AuraScript
    {
        PrepareAuraScript(spell_war_unbreakable_absorb_AuraScript);

        void OnRemove(AuraEffect const* aurEff, AuraEffectHandleModes /*mode*/)
        {
            Unit* caster = GetCaster();
            if (!caster)
                return;

            caster->CastSpell(caster, 300228, true);
        }

        void Register() override
        {
            AfterEffectRemove += AuraEffectRemoveFn(spell_war_unbreakable_absorb_AuraScript::OnRemove, EFFECT_0, SPELL_AURA_SCHOOL_ABSORB, AURA_EFFECT_HANDLE_REAL);
        }
    };

    SpellScript* GetSpellScript() const override
    {
        return new spell_war_unbreakable_absorb_SpellScript();
    }

    AuraScript* GetAuraScript() const override
    {
        return new spell_war_unbreakable_absorb_AuraScript();
    }
};

class spell_trinket_resolute_barrier : public AuraScript
{
    PrepareAuraScript(spell_trinket_resolute_barrier);

    uint32 hitCap = 0;
    uint32 poolSize = 0;
    uint32 absorbedTotal = 0;
    uint32 backlashId = 0;

    void OnApply(AuraEffect const*, AuraEffectHandleModes)
    {
        if (auto* info = GetSpellInfo())
        {
            poolSize = info->Effects[EFFECT_0].BasePoints;
            hitCap = info->Effects[EFFECT_1].BasePoints ? info->Effects[EFFECT_1].BasePoints : 240;
            backlashId = info->Effects[EFFECT_2].BasePoints;
        }
    }

    void OnAbsorb(AuraEffect*, DamageInfo&, uint32& absorb)
    {
        uint32 capped = std::min(absorb, hitCap);
        absorb = capped;
        absorbedTotal += capped;

        if (Player* p = GetTarget()->ToPlayer())
        {
            ChatHandler ch(p->GetSession());
            ch.PSendSysMessage("Resolute Barrier absorbed {} (cap {}). "
                "Total absorbed: {} / {}",
                capped, hitCap, absorbedTotal, poolSize);
        }
    }

    void OnEffectRemove(AuraEffect const*, AuraEffectHandleModes)
    {
        if (!backlashId || absorbedTotal == 0)
            return;

        Unit* owner = GetTarget();
        if (!owner || !owner->IsAlive())
            return;

        /* 40 % total ⇒ 8 % per tick (5 ticks) */
        int32 dmgPerTick = int32(std::ceil(absorbedTotal * 0.08f));

        /* Apply aura directly */
        if (Aura* dot = owner->AddAura(backlashId, owner))
            if (AuraEffect* eff0 = dot->GetEffect(EFFECT_0))
                eff0->SetAmount(dmgPerTick);           // set per-tick damage

        if (Player* p = owner->ToPlayer())
            ChatHandler(p->GetSession())
            .PSendSysMessage("Barrier expired — Backlash will deal {} per tick ({} total)",
                dmgPerTick, dmgPerTick * 5);
    }

    void Register() override
    {
        AfterEffectApply += AuraEffectApplyFn(
            spell_trinket_resolute_barrier::OnApply,
            EFFECT_0, SPELL_AURA_SCHOOL_ABSORB, AURA_EFFECT_HANDLE_REAL);

        OnEffectAbsorb += AuraEffectAbsorbFn(
            spell_trinket_resolute_barrier::OnAbsorb,
            EFFECT_0);

        AfterEffectRemove += AuraEffectRemoveFn(
            spell_trinket_resolute_barrier::OnEffectRemove,
            EFFECT_0, SPELL_AURA_SCHOOL_ABSORB, AURA_EFFECT_HANDLE_REAL);
    }
};


namespace
{
    constexpr uint32 kBurstAuraId = 300237; // hard-coded burst spell
    constexpr uint8  kStacksToBurst = 11;      // hard-coded threshold
    constexpr uint32 kSurgingPowerId = 300236;
    constexpr uint32 kPctPerStack = 3;   // 3 % mana per stack
    constexpr uint32 kHealSpellId = 300241;
}

class spell_custom_periodic_burst : public AuraScript
{
    PrepareAuraScript(spell_custom_periodic_burst);

    /* fires on every application AND refresh */
    void HandleApplyOrRefresh(AuraEffect const*, AuraEffectHandleModes /*mode*/)
    {
        Unit* owner = GetTarget();
        if (!owner)
            return;

        /* Halt stacking if burst aura is active */
        if (owner->HasAura(kBurstAuraId) || owner->HasAura(300240))
        {
            GetAura()->Remove();          // cancel this attempted stack
            return;
        }

        /* Check current stacks */
        if (Aura* aura = GetAura())
        {
            if (aura->GetStackAmount() >= kStacksToBurst)
            {
                aura->SetStackAmount(0);  // consume stacks
                owner->CastSpell(owner, kBurstAuraId, true);
            }
        }
    }

    void Register() override
    {
        /* first apply */
        AfterEffectApply += AuraEffectApplyFn(
            spell_custom_periodic_burst::HandleApplyOrRefresh,
            EFFECT_0, SPELL_AURA_ANY, AURA_EFFECT_HANDLE_REAL);

        /* re-apply / stack refresh */
        AfterEffectApply += AuraEffectApplyFn(
            spell_custom_periodic_burst::HandleApplyOrRefresh,
            EFFECT_0, SPELL_AURA_ANY, AURA_EFFECT_HANDLE_REAPPLY);
    }
};

class spell_consume_surging_power : public SpellScriptLoader
{
public:
    spell_consume_surging_power() : SpellScriptLoader("spell_consume_surging_power") { }

    class ConsumePower_SpellScript : public SpellScript
    {
        PrepareSpellScript(ConsumePower_SpellScript);

        SpellCastResult CheckCast()                        // need at least 1 stack
        {
            return GetCaster()->HasAura(kSurgingPowerId)
                ? SPELL_CAST_OK
                : SPELL_FAILED_CANT_DO_THAT_RIGHT_NOW;
        }

        void HandleBeforeCast()                            // consume & apply burst
        {
            Unit* caster = GetCaster();
            Aura* surging = caster->GetAura(kSurgingPowerId);
            if (!surging)
                return;

            uint8 stacks = surging->GetStackAmount();
            surging->Remove();                              // consume stacks

            uint32 newDuration = 10 * IN_MILLISECONDS + stacks * IN_MILLISECONDS;

            caster->CastSpell(caster, 300240, true);  // apply haste aura

            if (Aura* burst = caster->GetAura(300240))
            {
                burst->SetMaxDuration(newDuration);   // raise the ceiling first
                burst->SetDuration(newDuration);      // then set the current time
            }

            PreventHitDefaultEffect(EFFECT_0);             // consume spell itself does nothing
        }

        void Register() override
        {
            OnCheckCast += SpellCheckCastFn(ConsumePower_SpellScript::CheckCast);
            BeforeCast += SpellCastFn(ConsumePower_SpellScript::HandleBeforeCast);
        }
    };

    SpellScript* GetSpellScript() const override
    {
        return new ConsumePower_SpellScript();
    }
};

class spell_custom_lifesteal_invscale : public AuraScript
{
    PrepareAuraScript(spell_custom_lifesteal_invscale);

    bool CheckProc(ProcEventInfo& eventInfo)
    {
        return eventInfo.GetDamageInfo() != nullptr;
    }

    /* helper – product of live outgoing & incoming healing multipliers */
    static float GetLiveHealMultiplier(Unit* caster, Unit* target)
    {
        /* OUTGOING (+healing done %) */
        float multDone = caster->GetTotalAuraMultiplier(SPELL_AURA_MOD_HEALING_DONE_PERCENT);

        /* INCOMING (+healing taken %) */
        float multTaken = target->GetTotalAuraMultiplier(SPELL_AURA_MOD_HEALING_PCT);

        /* other class/gear bonuses are usually rolled into those two  */
        return std::max(0.0001f, multDone * multTaken);
    }

    void HandleProc(AuraEffect const* aurEff, ProcEventInfo& eventInfo)
    {
        PreventDefaultAction();

        DamageInfo* dmg = eventInfo.GetDamageInfo();
        if (!dmg)
            return;

        Unit* owner = GetTarget();
        float pct = aurEff->GetAmount() / 100.f;                 // e.g. 8 % -> 0.08

        float liveMult = GetLiveHealMultiplier(owner, owner);      // self-heal
        int32 bp0 = int32(std::ceil(dmg->GetDamage() * pct / liveMult));

        owner->CastCustomSpell(kHealSpellId,
            SPELLVALUE_BASE_POINT0, bp0,
            owner, true, nullptr, aurEff);
    }

    void Register() override
    {
        DoCheckProc += AuraCheckProcFn(spell_custom_lifesteal_invscale::CheckProc);
        OnEffectProc += AuraEffectProcFn(
            spell_custom_lifesteal_invscale::HandleProc,
            EFFECT_0, SPELL_AURA_DUMMY);
    }
};

class spell_custom_crit_haste_rating_scaler : public SpellScript
{
    PrepareSpellScript(spell_custom_crit_haste_rating_scaler);

    void HandleBeforeCast()
    {
        Player* caster = GetCaster()->ToPlayer();
        if (!caster)
            return;

        /* -----------------------------------------------------------------
         * 1. Pull raw ratings (not percentages)
         * ----------------------------------------------------------------*/
        uint32 critRating = caster->GetUInt32Value(PLAYER_FIELD_COMBAT_RATING_1 + CR_CRIT_SPELL);
        uint32 hasteRating = caster->GetUInt32Value(PLAYER_FIELD_COMBAT_RATING_1 + CR_HASTE_SPELL);

        uint32 bestRating = (critRating > hasteRating) ? critRating : hasteRating;
        if (!bestRating)                                    // both are 0
            return;

        SpellInfo const* info = GetSpellInfo();
        if (!info)
            return;

        /* -----------------------------------------------------------------
         * 2. Scale Effect 0
         * ----------------------------------------------------------------*/
        if (uint8 pct0 = info->Effects[EFFECT_0].MiscValueB)   // 0-100
        {
            int32 bp0 = int32((bestRating * pct0) / 100);
            GetSpell()->SetSpellValue(SPELLVALUE_BASE_POINT0, bp0);
        }

        /* -----------------------------------------------------------------
         * 3. Scale Effect 1
         * ----------------------------------------------------------------*/
        if (uint8 pct1 = info->Effects[EFFECT_1].MiscValueB)
        {
            int32 bp1 = int32((bestRating * pct1) / 100);
            GetSpell()->SetSpellValue(SPELLVALUE_BASE_POINT1, bp1);
        }
    }

    void Register() override
    {
        BeforeCast += SpellCastFn(
            spell_custom_crit_haste_rating_scaler::HandleBeforeCast);
    }
};

/* -------------------------------------------------------------------------- */
/* 1.  Dalaran Teleport                                                       */
/* -------------------------------------------------------------------------- */

class spell_custom_dalaran_teleport : public SpellScriptLoader
{
public:
    spell_custom_dalaran_teleport() : SpellScriptLoader("custom_dalaran_teleport") { }

    class impl : public SpellScript
    {
        PrepareSpellScript(impl);

        SpellCastResult CheckCast()
        {
            Player* plr = GetCaster()->ToPlayer();
            return (!plr || plr->HasAura(300283))
                ? SPELL_FAILED_CANT_DO_THAT_RIGHT_NOW
                : SPELL_CAST_OK;
        }

        /* runs for every successful cast (self-target or not) */
        void HandleAfterCast()
        {
            Player* plr = GetCaster()->ToPlayer();
            if (plr && !plr->HasAura(300283))
                plr->CastSpell(plr, 300283, true);   // apply aura silently
        }

        void Register() override
        {
            OnCheckCast += SpellCheckCastFn(impl::CheckCast);
            AfterCast += SpellCastFn(impl::HandleAfterCast);
        }
    };

    SpellScript* GetSpellScript() const override { return new impl(); }
};

/* -------------------------------------------------------------------------- */
/* 2.  Shattrath Teleport                                                     */
/* -------------------------------------------------------------------------- */

class spell_custom_shattrath_teleport : public SpellScriptLoader
{
public:
    spell_custom_shattrath_teleport() : SpellScriptLoader("custom_shattrath_teleport") { }

    class impl : public SpellScript
    {
        PrepareSpellScript(impl);

        SpellCastResult CheckCast()
        {
            Player* plr = GetCaster()->ToPlayer();
            return (!plr || plr->HasAura(300282))
                ? SPELL_FAILED_CANT_DO_THAT_RIGHT_NOW
                : SPELL_CAST_OK;
        }

        void HandleAfterCast()
        {
            Player* plr = GetCaster()->ToPlayer();
            if (plr && !plr->HasAura(300282))
                plr->CastSpell(plr, 300282, true);
        }

        void Register() override
        {
            OnCheckCast += SpellCheckCastFn(impl::CheckCast);
            AfterCast += SpellCastFn(impl::HandleAfterCast);
        }
    };

    SpellScript* GetSpellScript() const override { return new impl(); }
};

/* -------------------------------------------------------------------------- */
/* 3.  Yojamba Isle Teleport                                                  */
/* -------------------------------------------------------------------------- */

class spell_custom_yojamba_teleport : public SpellScriptLoader
{
public:
    spell_custom_yojamba_teleport() : SpellScriptLoader("custom_yojamba_teleport") { }

    class impl : public SpellScript
    {
        PrepareSpellScript(impl);

        // Deny the cast if the caster already has the cooldown aura (300292)
        SpellCastResult CheckCast()
        {
            Player* plr = GetCaster() ? GetCaster()->ToPlayer() : nullptr;
            return (!plr || plr->HasAura(300292))
                ? SPELL_FAILED_CANT_DO_THAT_RIGHT_NOW
                : SPELL_CAST_OK;
        }

        // Apply the cooldown aura silently after a successful cast
        void HandleAfterCast()
        {
            Player* plr = GetCaster() ? GetCaster()->ToPlayer() : nullptr;
            if (plr && !plr->HasAura(300292))
                plr->CastSpell(plr, 300292, /* triggered = */ true);
        }

        void Register() override
        {
            OnCheckCast += SpellCheckCastFn(impl::CheckCast);
            AfterCast += SpellCastFn(impl::HandleAfterCast);
        }
    };

    SpellScript* GetSpellScript() const override { return new impl(); }
};

/* -------------------------------------------------------------------------- */
/* 4.  Cenarion Hold Teleport                                                 */
/* -------------------------------------------------------------------------- */

class spell_custom_cenarionh_teleport : public SpellScriptLoader
{
public:
    spell_custom_cenarionh_teleport() : SpellScriptLoader("custom_cenarionh_teleport") { }

    class impl : public SpellScript
    {
        PrepareSpellScript(impl);

        // Deny the cast if the caster already has the cooldown aura (300292)
        SpellCastResult CheckCast()
        {
            Player* plr = GetCaster() ? GetCaster()->ToPlayer() : nullptr;
            return (!plr || plr->HasAura(300294))
                ? SPELL_FAILED_CANT_DO_THAT_RIGHT_NOW
                : SPELL_CAST_OK;
        }

        // Apply the cooldown aura silently after a successful cast
        void HandleAfterCast()
        {
            Player* plr = GetCaster() ? GetCaster()->ToPlayer() : nullptr;
            if (plr && !plr->HasAura(300294))
                plr->CastSpell(plr, 300294, /* triggered = */ true);
        }

        void Register() override
        {
            OnCheckCast += SpellCheckCastFn(impl::CheckCast);
            AfterCast += SpellCastFn(impl::HandleAfterCast);
        }
    };

    SpellScript* GetSpellScript() const override { return new impl(); }
};

namespace
{
    // Hard cap on absurd DB values; adjust if you truly want >200% memes.
    inline int32 ClampPercent(int32 pct) { return std::clamp(pct, -200, 200); }

    inline uint32 GetPlayerDefenseRatingRaw(Player* p)
    {
        // Raw "combat rating" field — this is the canonical source.
        return p->GetUInt32Value(PLAYER_FIELD_COMBAT_RATING_1 + CR_DEFENSE_SKILL);
    }
}

class spell_custom_defense_rating_pct : public AuraScript
{
    PrepareAuraScript(spell_custom_defense_rating_pct);

    // Stored per-aura-instance during its lifetime (safe on apply/refresh/remove)
    int32 _appliedDelta = 0;

    // --- Core worker: (re)computes and applies delta according to current baseline.
    void ApplyOrReapply(AuraEffect const* aurEff, AuraEffectHandleModes /*mode*/)
    {
        Player* plr = GetTarget() ? GetTarget()->ToPlayer() : nullptr;
        if (!plr)
            return;

        // 1) If we already had a delta applied (refresh), cleanly remove it first.
        if (_appliedDelta != 0)
        {
            plr->ApplyRatingMod(CR_DEFENSE_SKILL, _appliedDelta, /*apply=*/false);
            _appliedDelta = 0;
        }

        // 2) Pull percent from DB (Effect slot of this aurEff). Keep it signed.
        SpellInfo const* info = GetSpellInfo();
        if (!info)
            return;

        uint8 effIndex = aurEff->GetEffIndex();
        int32 pct = ClampPercent(info->Effects[effIndex].BasePoints);
        if (pct == 0)
            return; // nothing to do

        // 3) Snapshot baseline rating (now guaranteed to be free of our previous delta)
        uint32 baseline = GetPlayerDefenseRatingRaw(plr);
        if (baseline == 0)
            return; // still nothing to scale

        // 4) Compute delta and apply
        //     round() to nearest; change to floor/ceil if you prefer a bias.
        int32 delta = static_cast<int32>(std::round(static_cast<double>(baseline) * (static_cast<double>(pct) / 100.0)));
        if (delta == 0)
            return;

        plr->ApplyRatingMod(CR_DEFENSE_SKILL, delta, /*apply=*/true);
        _appliedDelta = delta;

        LOG_ERROR("scripts", "Defense% aura {}: pct={} baseline={} delta={}",
                   GetId(), pct, baseline, delta);
    }

    // --- Removal: undo exactly what we did.
    void OnRemove(AuraEffect const* /*aurEff*/, AuraEffectHandleModes /*mode*/)
    {
        Player* plr = GetTarget() ? GetTarget()->ToPlayer() : nullptr;
        if (!plr)
            return;

        if (_appliedDelta != 0)
        {
            plr->ApplyRatingMod(CR_DEFENSE_SKILL, _appliedDelta, /*apply=*/false);
            _appliedDelta = 0;
        }
    }

    void Register() override
    {
        // Apply on first application
        AfterEffectApply += AuraEffectApplyFn(
            spell_custom_defense_rating_pct::ApplyOrReapply,
            EFFECT_0, SPELL_AURA_DUMMY, AURA_EFFECT_HANDLE_REAL);

        // Re-apply logic on refresh (e.g., aura duration re-application)
        AfterEffectApply += AuraEffectApplyFn(
            spell_custom_defense_rating_pct::ApplyOrReapply,
            EFFECT_0, SPELL_AURA_DUMMY, AURA_EFFECT_HANDLE_REAPPLY);

        // Clean removal
        AfterEffectRemove += AuraEffectRemoveFn(
            spell_custom_defense_rating_pct::OnRemove,
            EFFECT_0, SPELL_AURA_DUMMY, AURA_EFFECT_HANDLE_REAL);
    }
};

namespace
{
    constexpr uint32 kAuraId = 300314;           // +50% Defense rating aura
    constexpr char   kCfgKey[] = "DefenseRatingCheat"; // boolean toggle
    constexpr bool   kCfgDefault = false;            // default OFF (safer)

    std::atomic<bool> gCheatEnabled{ kCfgDefault };

    void LoadDefenseCheatConfig(bool reload)
    {
        const bool enabled = sConfigMgr->GetOption<bool>(kCfgKey, kCfgDefault);
        gCheatEnabled.store(enabled, std::memory_order_relaxed);
        LOG_INFO("scripts", "DefenseRatingCheat: {} (reload={})",
            enabled ? "ENABLED" : "DISABLED", reload ? "true" : "false");
    }
}

/* ----------------------------- Config hook ------------------------------ */

class login_defense_rating_cheat_World : public WorldScript
{
public:
    login_defense_rating_cheat_World()
        : WorldScript("login_defense_rating_cheat_World") {
    }

    void OnAfterConfigLoad(bool reload) override
    {
        LoadDefenseCheatConfig(reload);
    }
};

/* ---------------------------- Player login hook ------------------------- */

class login_defense_rating_cheat_Player : public PlayerScript
{
public:
    login_defense_rating_cheat_Player()
        : PlayerScript("login_defense_rating_cheat_Player") {
    }

    void OnPlayerLogin(Player* player) override
    {
        if (!player)
            return;

        if (!player->GetSession())
            return;

        if (gCheatEnabled.load(std::memory_order_relaxed))
        {
            // Apply if missing; triggered cast avoids client bar spam.
            if (!player->HasAura(kAuraId))
                player->CastSpell(player, kAuraId, /*triggered=*/true);
        }
        else
        {
            // When disabled, guarantee it is not present.
            if (player->HasAura(kAuraId))
                player->RemoveAurasDueToSpell(kAuraId);
        }
    }
};

class spell_custom_blacksmith_skillup : public SpellScript
{
    PrepareSpellScript(spell_custom_blacksmith_skillup);

    static uint16 GetCappedSkillGain(Player* player, uint32 skillId, uint16 requestedGain)
    {
        uint16 const currentValue = player->GetPureSkillValue(skillId);
        uint16 const currentMax = player->GetPureMaxSkillValue(skillId);

        if (currentValue >= currentMax)
            return 0;

        uint16 const remaining = currentMax - currentValue;
        return std::min<uint16>(requestedGain, remaining);
    }

    bool Load() override
    {
        return GetCaster() && GetCaster()->IsPlayer();
    }

    void HandleDummy(SpellEffIndex effIndex)
    {
        PreventHitDefaultEffect(effIndex);

        Player* player = GetCaster()->ToPlayer();
        if (!player)
            return;

        if (!player->HasSkill(SKILL_BLACKSMITHING))
            return;

        int32 const effectValue = GetEffectValue();
        if (effectValue <= 0)
            return;

        uint16 const requestedGain = static_cast<uint16>(effectValue);
        uint16 const currentValue = player->GetPureSkillValue(SKILL_BLACKSMITHING);
        uint16 const currentMax = player->GetPureMaxSkillValue(SKILL_BLACKSMITHING);

        if (currentMax == 0 || currentValue >= currentMax)
            return;

        uint16 const actualGain = GetCappedSkillGain(player, SKILL_BLACKSMITHING, requestedGain);
        if (actualGain == 0)
            return;

        uint16 const newValue = currentValue + actualGain;

        player->SetSkill(
            SKILL_BLACKSMITHING,
            player->GetSkillStep(SKILL_BLACKSMITHING),
            newValue,
            currentMax
        );
    }

    void Register() override
    {
        OnEffectHitTarget += SpellEffectFn(
            spell_custom_blacksmith_skillup::HandleDummy,
            EFFECT_0,
            SPELL_EFFECT_DUMMY
        );
    }
};

class spell_custom_add_arena_points : public SpellScript
{
    PrepareSpellScript(spell_custom_add_arena_points);

    bool Load() override
    {
        return GetCaster() && GetCaster()->IsPlayer();
    }

    void HandleDummy(SpellEffIndex effIndex)
    {
        PreventHitDefaultEffect(effIndex);

        Player* player = GetCaster()->ToPlayer();
        if (!player)
            return;

        int32 const points = GetEffectValue();
        if (points <= 0)
            return;

        uint32 const currentArenaPoints = player->GetArenaPoints();
        player->ModifyArenaPoints(points);

        uint32 const awardedArenaPoints = player->GetArenaPoints() - currentArenaPoints;
        if (awardedArenaPoints)
            ChatHandler(player->GetSession()).PSendSysMessage("|cff8080ffYou've been awarded {} arena points!|r", awardedArenaPoints);
    }

    void Register() override
    {
        OnEffectHitTarget += SpellEffectFn(
            spell_custom_add_arena_points::HandleDummy,
            EFFECT_0,
            SPELL_EFFECT_DUMMY
        );
    }
};

class custom_verdict_of_the_void : public AuraScript
{
    PrepareAuraScript(custom_verdict_of_the_void);

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo({ 502626 });
    }

    void AfterRemove(AuraEffect const* /*aurEff*/, AuraEffectHandleModes /*mode*/)
    {
        AuraApplication const* aurApp = GetTargetApplication();
        if (!aurApp || aurApp->GetRemoveMode() != AURA_REMOVE_BY_EXPIRE)
            return;

        Unit* caster = GetCaster();
        Unit* target = GetTarget();
        if (!caster || !target || !target->IsAlive())
            return;

        caster->CastSpell(target, 502626, true);
    }

    void Register() override
    {
        AfterEffectRemove += AuraEffectRemoveFn(
            custom_verdict_of_the_void::AfterRemove,
            EFFECT_0,
            SPELL_AURA_MOD_DAMAGE_FROM_CASTER,
            AURA_EFFECT_HANDLE_REAL
        );
    }
};

enum VerdictOfTheVoidSpells
{
    SPELL_VERDICT_OF_THE_VOID_ERUPTION_R2 = 502654,
    SPELL_VERDICT_OF_THE_VOID_ERUPTION_R3 = 600456,
    SPELL_VERDICT_OF_THE_VOID_ERUPTION_R4 = 600470,
    SPELL_VERDICT_OF_THE_VOID_STACK_AURA = 600441,
    SPELL_VERDICT_OF_THE_VOID_STACK_AURA_R2 = 600454,
    SPELL_VERDICT_OF_THE_VOID_STACK_AURA_R3 = 600468,
    SPELL_VERDICT_OF_THE_VOID_SHADOW_MEND = 600457
};

constexpr int32 VERDICT_OF_THE_VOID_SHADOW_MEND_HEALTH_PCT = 2;
constexpr int32 VERDICT_OF_THE_VOID_SHADOW_MEND_HEALTH_PCT_R2 = 3;
constexpr int32 VERDICT_OF_THE_VOID_SINGLE_TARGET_SHADOW_MEND_HEALTH_PCT = 10;
constexpr int32 VERDICT_OF_THE_VOID_SINGLE_TARGET_SHADOW_MEND_HEALTH_PCT_R2 = 15;
constexpr uint32 VERDICT_OF_THE_VOID_SINGLE_TARGET_STACKS = 3;
constexpr uint32 VERDICT_OF_THE_VOID_SINGLE_TARGET_STACKS_R2 = 4;

// This is the aura on the victim.
// When it expires naturally, it triggers the Shadow eruption spell.
class custom_verdict_of_the_void_rank_2 : public AuraScript
{
    PrepareAuraScript(custom_verdict_of_the_void_rank_2);

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo(
            {
                SPELL_VERDICT_OF_THE_VOID_ERUPTION_R2
            });
    }

    void AfterRemove(AuraEffect const* /*aurEff*/, AuraEffectHandleModes /*mode*/)
    {
        AuraApplication const* aurApp = GetTargetApplication();
        if (!aurApp || aurApp->GetRemoveMode() != AURA_REMOVE_BY_EXPIRE)
            return;

        Unit* caster = GetCaster();
        Unit* target = GetTarget();

        if (!caster || !target || !target->IsAlive())
            return;

        caster->CastSpell(target, SPELL_VERDICT_OF_THE_VOID_ERUPTION_R2, true);
    }

    void Register() override
    {
        AfterEffectRemove += AuraEffectRemoveFn(
            custom_verdict_of_the_void_rank_2::AfterRemove,
            EFFECT_0,
            SPELL_AURA_MOD_DAMAGE_FROM_CASTER,
            AURA_EFFECT_HANDLE_REAL
        );
    }
};

// This is the rank 3 aura on the victim.
// It erupts on natural expiration or immediately when the victim dies.
class custom_verdict_of_the_void_rank_3 : public AuraScript
{
    PrepareAuraScript(custom_verdict_of_the_void_rank_3);

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo(
            {
                SPELL_VERDICT_OF_THE_VOID_ERUPTION_R3
            });
    }

    void AfterRemove(AuraEffect const* /*aurEff*/, AuraEffectHandleModes /*mode*/)
    {
        AuraApplication const* aurApp = GetTargetApplication();
        if (!aurApp)
            return;

        AuraRemoveMode const removeMode = aurApp->GetRemoveMode();
        if (removeMode != AURA_REMOVE_BY_EXPIRE && removeMode != AURA_REMOVE_BY_DEATH)
            return;

        Unit* caster = GetCaster();
        Unit* target = GetTarget();

        if (!caster || !target)
            return;

        if (removeMode == AURA_REMOVE_BY_DEATH)
        {
            caster->CastSpell(target->GetPositionX(), target->GetPositionY(), target->GetPositionZ(), SPELL_VERDICT_OF_THE_VOID_ERUPTION_R3, true);
            return;
        }

        if (!target->IsAlive())
            return;

        caster->CastSpell(target, SPELL_VERDICT_OF_THE_VOID_ERUPTION_R3, true);
    }

    void Register() override
    {
        AfterEffectRemove += AuraEffectRemoveFn(
            custom_verdict_of_the_void_rank_3::AfterRemove,
            EFFECT_0,
            SPELL_AURA_MOD_DAMAGE_FROM_CASTER,
            AURA_EFFECT_HANDLE_REAL
        );
    }
};

class custom_verdict_of_the_void_rank_4 : public AuraScript
{
    PrepareAuraScript(custom_verdict_of_the_void_rank_4);

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo(
            {
                SPELL_VERDICT_OF_THE_VOID_ERUPTION_R4
            });
    }

    void AfterRemove(AuraEffect const* /*aurEff*/, AuraEffectHandleModes /*mode*/)
    {
        AuraApplication const* aurApp = GetTargetApplication();
        if (!aurApp)
            return;

        AuraRemoveMode const removeMode = aurApp->GetRemoveMode();
        if (removeMode != AURA_REMOVE_BY_EXPIRE && removeMode != AURA_REMOVE_BY_DEATH)
            return;

        Unit* caster = GetCaster();
        Unit* target = GetTarget();

        if (!caster || !target)
            return;

        if (removeMode == AURA_REMOVE_BY_DEATH)
        {
            caster->CastSpell(target->GetPositionX(), target->GetPositionY(), target->GetPositionZ(), SPELL_VERDICT_OF_THE_VOID_ERUPTION_R4, true);
            return;
        }

        if (!target->IsAlive())
            return;

        caster->CastSpell(target, SPELL_VERDICT_OF_THE_VOID_ERUPTION_R4, true);
    }

    void Register() override
    {
        AfterEffectRemove += AuraEffectRemoveFn(
            custom_verdict_of_the_void_rank_4::AfterRemove,
            EFFECT_0,
            SPELL_AURA_MOD_DAMAGE_FROM_CASTER,
            AURA_EFFECT_HANDLE_REAL
        );
    }
};

// This is the eruption spell, 502654.
// Every successful target hit grants the caster one stack of aura 600441.
class custom_verdict_of_the_void_eruption_rank_2 : public SpellScript
{
    PrepareSpellScript(custom_verdict_of_the_void_eruption_rank_2);

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo(
            {
                SPELL_VERDICT_OF_THE_VOID_STACK_AURA
            });
    }

    void HandleSchoolDamageHit(SpellEffIndex /*effIndex*/)
    {
        Unit* caster = GetCaster();
        Unit* target = GetHitUnit();

        if (!caster || !target || !target->IsAlive())
            return;

        // Optional safety: prevents weird self/friendly stacking if the spell data ever changes.
        if (target == caster)
            return;

        // Each live target hit by EFFECT_0 gives one stack.
        caster->CastSpell(caster, SPELL_VERDICT_OF_THE_VOID_STACK_AURA, true);
    }

    void Register() override
    {
        OnEffectHitTarget += SpellEffectFn(
            custom_verdict_of_the_void_eruption_rank_2::HandleSchoolDamageHit,
            EFFECT_0,
            SPELL_EFFECT_SCHOOL_DAMAGE
        );
    }
};

// This is the rank 3 eruption spell, 600456.
// Every live target hit grants one stack of aura 600454 and one 2% max-health Shadow Mend.
// A single live hit target instead grants 3 stacks and one 10% max-health Shadow Mend.
class custom_verdict_of_the_void_eruption_rank_3 : public SpellScript
{
    PrepareSpellScript(custom_verdict_of_the_void_eruption_rank_3);

    uint32 _liveHitCount = 0;

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo(
            {
                SPELL_VERDICT_OF_THE_VOID_STACK_AURA_R2,
                SPELL_VERDICT_OF_THE_VOID_SHADOW_MEND
            });
    }

    void HandleSchoolDamageHit(SpellEffIndex /*effIndex*/)
    {
        Unit* caster = GetCaster();
        Unit* target = GetHitUnit();

        if (!caster || !target || !target->IsAlive())
            return;

        if (target == caster)
            return;

        ++_liveHitCount;
    }

    void HandleAfterCast()
    {
        Unit* caster = GetCaster();
        if (!caster || _liveHitCount == 0)
            return;

        uint32 const stacksToGrant = _liveHitCount == 1 ? VERDICT_OF_THE_VOID_SINGLE_TARGET_STACKS : _liveHitCount;
        for (uint32 i = 0; i < stacksToGrant; ++i)
            caster->CastSpell(caster, SPELL_VERDICT_OF_THE_VOID_STACK_AURA_R2, true);

        int32 const healPct = _liveHitCount == 1
            ? VERDICT_OF_THE_VOID_SINGLE_TARGET_SHADOW_MEND_HEALTH_PCT
            : VERDICT_OF_THE_VOID_SHADOW_MEND_HEALTH_PCT;
        int32 const healAmount = int32(caster->CountPctFromMaxHealth(healPct));
        if (healAmount <= 0)
            return;

        uint32 const healCasts = _liveHitCount == 1 ? 1 : _liveHitCount;
        for (uint32 i = 0; i < healCasts; ++i)
        {
            caster->CastCustomSpell(
                SPELL_VERDICT_OF_THE_VOID_SHADOW_MEND,
                SPELLVALUE_BASE_POINT0,
                healAmount,
                caster,
                true
            );
        }
    }

    void Register() override
    {
        OnEffectHitTarget += SpellEffectFn(
            custom_verdict_of_the_void_eruption_rank_3::HandleSchoolDamageHit,
            EFFECT_0,
            SPELL_EFFECT_SCHOOL_DAMAGE
        );
        AfterCast += SpellCastFn(custom_verdict_of_the_void_eruption_rank_3::HandleAfterCast);
    }
};

class custom_verdict_of_the_void_eruption_rank_4 : public SpellScript
{
    PrepareSpellScript(custom_verdict_of_the_void_eruption_rank_4);

    uint32 _liveHitCount = 0;

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo(
            {
                SPELL_VERDICT_OF_THE_VOID_STACK_AURA_R3,
                SPELL_VERDICT_OF_THE_VOID_SHADOW_MEND
            });
    }

    void HandleSchoolDamageHit(SpellEffIndex /*effIndex*/)
    {
        Unit* caster = GetCaster();
        Unit* target = GetHitUnit();

        if (!caster || !target || !target->IsAlive())
            return;

        if (target == caster)
            return;

        ++_liveHitCount;
    }

    void HandleAfterCast()
    {
        Unit* caster = GetCaster();
        if (!caster || _liveHitCount == 0)
            return;

        uint32 const stacksToGrant = _liveHitCount == 1 ? VERDICT_OF_THE_VOID_SINGLE_TARGET_STACKS_R2 : _liveHitCount;
        for (uint32 i = 0; i < stacksToGrant; ++i)
            caster->CastSpell(caster, SPELL_VERDICT_OF_THE_VOID_STACK_AURA_R3, true);

        int32 const healPct = _liveHitCount == 1
            ? VERDICT_OF_THE_VOID_SINGLE_TARGET_SHADOW_MEND_HEALTH_PCT_R2
            : VERDICT_OF_THE_VOID_SHADOW_MEND_HEALTH_PCT_R2;
        int32 const healAmount = int32(caster->CountPctFromMaxHealth(healPct));
        if (healAmount <= 0)
            return;

        uint32 const healCasts = _liveHitCount == 1 ? 1 : _liveHitCount;
        for (uint32 i = 0; i < healCasts; ++i)
        {
            caster->CastCustomSpell(
                SPELL_VERDICT_OF_THE_VOID_SHADOW_MEND,
                SPELLVALUE_BASE_POINT0,
                healAmount,
                caster,
                true
            );
        }
    }

    void Register() override
    {
        OnEffectHitTarget += SpellEffectFn(
            custom_verdict_of_the_void_eruption_rank_4::HandleSchoolDamageHit,
            EFFECT_0,
            SPELL_EFFECT_SCHOOL_DAMAGE
        );
        AfterCast += SpellCastFn(custom_verdict_of_the_void_eruption_rank_4::HandleAfterCast);
    }
};

namespace
{
    constexpr uint32 SPELL_CUSTOM_HOOKSHOT = 600453;
    constexpr uint32 MAP_BATTLE_FOR_MOUNT_HYJAL = 534;
    constexpr uint32 NPC_HYJAL_GARGOYLE = 17906;
}

// 600453 - Custom Hookshot
class custom_hookshot : public SpellScript
{
    PrepareSpellScript(custom_hookshot);

    static bool IsValidHookshotTarget(Unit const* target)
    {
        Creature const* creature = target ? target->ToCreature() : nullptr;
        return creature && creature->IsAlive() && creature->GetEntry() == NPC_HYJAL_GARGOYLE;
    }

    SpellCastResult CheckCast()
    {
        Unit* caster = GetCaster();
        if (!caster || caster->GetMapId() != MAP_BATTLE_FOR_MOUNT_HYJAL)
            return SPELL_FAILED_INCORRECT_AREA;

        if (!IsValidHookshotTarget(GetExplTargetUnit()))
            return SPELL_FAILED_BAD_TARGETS;

        return SPELL_CAST_OK;
    }

    void HandleHit()
    {
        Unit* caster = GetCaster();
        Creature* target = GetHitCreature();
        if (!caster || !target || !IsValidHookshotTarget(target))
            return;

        if (target->GetMapId() != MAP_BATTLE_FOR_MOUNT_HYJAL)
            return;

        target->SetCanFly(false);
        target->SetDisableGravity(false);
        target->SetHover(false);
        target->RemoveUnitMovementFlag(MOVEMENTFLAG_FLYING | MOVEMENTFLAG_CAN_FLY | MOVEMENTFLAG_DISABLE_GRAVITY | MOVEMENTFLAG_HOVER);

        target->EngageWithTarget(caster);
        caster->EngageWithTarget(target);

        if (CreatureAI* ai = target->AI())
            ai->AttackStart(caster);

        float x = caster->GetPositionX();
        float y = caster->GetPositionY();
        float z = caster->GetPositionZ() + 0.5f;
        caster->GetContactPoint(target, x, y, z, 1.5f);
        z = caster->GetPositionZ() + 0.5f;

        target->GetMotionMaster()->MoveJump(x, y, z, 38.0f, 8.0f);
    }

    void Register() override
    {
        OnCheckCast += SpellCheckCastFn(custom_hookshot::CheckCast);
        OnHit += SpellHitFn(custom_hookshot::HandleHit);
    }
};

void AddSC_item_custom_spells()
{
//    new spell_custom_xp_15();
    new spell_gel_dispenser();
    RegisterSpellScript(spell_custom_sub_health_proc);
    RegisterSpellScript(spell_custom_health_stack_scale);
    new spell_warr_ubreakable_will_trigger();
    new spell_war_unbreakable_absorb();
    RegisterSpellScript(spell_trinket_resolute_barrier);
    RegisterSpellScript(spell_custom_periodic_burst);
    new spell_consume_surging_power();
    RegisterSpellScript(spell_custom_lifesteal_invscale);
    RegisterSpellScript(spell_custom_crit_haste_rating_scaler);
    new spell_custom_dalaran_teleport();
    new spell_custom_shattrath_teleport();
    new spell_custom_yojamba_teleport();
    new spell_custom_cenarionh_teleport();
    RegisterSpellScript(spell_custom_defense_rating_pct);
    new login_defense_rating_cheat_World();
    new login_defense_rating_cheat_Player();
    RegisterSpellScript(spell_custom_blacksmith_skillup);
    RegisterSpellScript(spell_custom_add_arena_points);
    RegisterSpellScript(custom_verdict_of_the_void);
    RegisterSpellScript(custom_verdict_of_the_void_rank_2);
    RegisterSpellScript(custom_verdict_of_the_void_eruption_rank_2);
    RegisterSpellScript(custom_verdict_of_the_void_rank_3);
    RegisterSpellScript(custom_verdict_of_the_void_eruption_rank_3);
    RegisterSpellScript(custom_verdict_of_the_void_rank_4);
    RegisterSpellScript(custom_verdict_of_the_void_eruption_rank_4);

    RegisterSpellScript(custom_hookshot);

}
