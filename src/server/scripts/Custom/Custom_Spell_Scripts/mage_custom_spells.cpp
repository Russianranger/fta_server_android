#include "Chat.h"
#include "ScriptMgr.h"
#include "SpellScript.h"
#include "Creature.h"
#include "Player.h"

#include "GridNotifiers.h"     // AnyUnfriendlyUnitInObjectRangeCheck
#include "CellImpl.h"          // Acore::VisitNearbyObject
#include <sstream>

namespace
{
    constexpr uint32 BLINK_SPELL_ID = 1953;
    constexpr uint32 BLINK_CHARGE_SPELL_ID = 300133;
    constexpr char BLINK_CHARGE_ADDON_PREFIX[] = "BLINKCHG";

    enum ArcaneBarrageGlyphSpells
    {
        ARCANE_BLAST_CHARGE_AURA_ID = 36032,
        ARCANE_BARRAGE_GLYPH_AURA_ID = 601653,
        ARCANE_BARRAGE_GLYPH_ENERGIZE_ID = 601656
    };

    constexpr uint32 ARCANE_BARRAGE_DAMAGE_BONUS_PER_STACK = 10;
    constexpr uint32 ARCANE_BARRAGE_MANA_RESTORE_PER_STACK = 2;

    void SendBlinkChargeState(Player* player)
    {
        if (!player || !player->GetSession() || !player->HasSpell(BLINK_SPELL_ID))
            return;

        uint32 blinkCooldownMs = player->GetSpellCooldownDelay(BLINK_SPELL_ID);
        uint32 chargeCooldownMs = player->GetSpellCooldownDelay(BLINK_CHARGE_SPELL_ID);
        uint32 charges = blinkCooldownMs ? 0 : (chargeCooldownMs ? 1 : 2);

        std::ostringstream msg;
        msg << BLINK_CHARGE_ADDON_PREFIX << '\t'
            << charges << '\t'
            << blinkCooldownMs << '\t'
            << chargeCooldownMs;

        WorldPacket data;
        ChatHandler::BuildChatPacket(data, CHAT_MSG_WHISPER, LANG_ADDON, player, player, msg.str());
        player->SendDirectMessage(&data);
    }
}

class spell_mage_blink : public SpellScript
{
    PrepareSpellScript(spell_mage_blink);

    // Use AfterCast to delay the dummy spell until Blink has fully finished casting
    void HandleAfterCast()
    {
        if (Player* player = GetCaster()->ToPlayer())
        {
            if (!player->HasSpellCooldown(BLINK_CHARGE_SPELL_ID))
            {
                player->CastSpell(player, BLINK_CHARGE_SPELL_ID, false);
                return;
            }

            SendBlinkChargeState(player);
        }
    }

    void Register() override
    {
        AfterCast += SpellCastFn(spell_mage_blink::HandleAfterCast);
    }
};

class spell_mage_blink_charge : public SpellScript
{
    PrepareSpellScript(spell_mage_blink_charge);

    void HandleDummy(SpellEffIndex /*effIndex*/)
    {
        if (Player* caster = GetCaster()->ToPlayer())
        {
            if (caster->HasSpellCooldown(BLINK_SPELL_ID))
            {
                caster->RemoveSpellCooldown(BLINK_SPELL_ID, true);
            }

            SendBlinkChargeState(caster);
        }
    }

    void Register() override
    {
        OnEffectHitTarget += SpellEffectFn(spell_mage_blink_charge::HandleDummy, EFFECT_0, SPELL_EFFECT_DUMMY);
    }
};

class spell_mage_glyph_of_arcane_barrage_custom : public SpellScript
{
    PrepareSpellScript(spell_mage_glyph_of_arcane_barrage_custom);

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo(
            {
                ARCANE_BLAST_CHARGE_AURA_ID,
                ARCANE_BARRAGE_GLYPH_AURA_ID,
                ARCANE_BARRAGE_GLYPH_ENERGIZE_ID
            });
    }

    bool Load() override
    {
        _arcaneBlastStacks = 0;

        Unit const* caster = GetCaster();
        if (caster->IsPlayer())
            return caster->HasAura(ARCANE_BARRAGE_GLYPH_AURA_ID);

        Creature const* bot = caster->ToCreature();
        return bot && bot->IsNPCBot() && bot->GetBotClass() == CLASS_MAGE;
    }

    void CaptureArcaneBlastStacks(SpellEffIndex /*effIndex*/)
    {
        Unit* caster = GetCaster();

        // Arcane Blast's 36032 charge is a caster-side aura. Capture it at missile launch so the
        // bonus reflects the charge state committed to this Arcane Barrage cast.
        if (Aura const* arcaneBlast = caster->GetAura(ARCANE_BLAST_CHARGE_AURA_ID, caster->GetGUID()))
            _arcaneBlastStacks = arcaneBlast->GetStackAmount();
    }

    void HandleHit()
    {
        int32 damage = GetHitDamage();
        if (!_arcaneBlastStacks || damage <= 0)
            return;

        AddPct(damage, ARCANE_BARRAGE_DAMAGE_BONUS_PER_STACK * _arcaneBlastStacks);
        SetHitDamage(damage);

        Unit* caster = GetCaster();
        int32 mana = CalculatePct(
            static_cast<int32>(caster->GetMaxPower(POWER_MANA)),
            ARCANE_BARRAGE_MANA_RESTORE_PER_STACK * _arcaneBlastStacks);
        if (mana > 0)
            caster->CastCustomSpell(caster, ARCANE_BARRAGE_GLYPH_ENERGIZE_ID, &mana, nullptr, nullptr, true);
    }

    void Register() override
    {
        OnEffectLaunchTarget += SpellEffectFn(
            spell_mage_glyph_of_arcane_barrage_custom::CaptureArcaneBlastStacks,
            EFFECT_0,
            SPELL_EFFECT_SCHOOL_DAMAGE);
        OnHit += SpellHitFn(spell_mage_glyph_of_arcane_barrage_custom::HandleHit);
    }

private:
    uint8 _arcaneBlastStacks = 0;
};

class spell_mage_scorch_execute : public SpellScript
{
    PrepareSpellScript(spell_mage_scorch_execute);

    void HandleOnHit()
    {
        Unit* target = GetHitUnit();
        Unit* caster = GetCaster();
        if (!target || !caster)
            return;

        int32 damage = GetHitDamage();

        // Determine if we are in a non-raid dungeon (e.g. a 5-man instance)
        bool isNonRaidDungeon = false;
        if (Map* map = caster->GetMap())
            isNonRaidDungeon = (map->IsDungeon() && !map->IsRaid());
        
        // Always apply 3.25x if the target is under 35% HP, ignoring the map
        if (target->GetHealthPct() < 35.0f)
        {
            damage = int32(damage * 2.0f);
        }
        else
        {
            // If target is NOT under 30% HP and we are in a non-raid dungeon, do 1.3x
            if (isNonRaidDungeon)
            {
                damage = int32(damage * 1.30f);
            }
            // Otherwise, do normal damage
        }

        // Finally, set the new damage
        SetHitDamage(damage);
    }

    void Register() override
    {
        OnHit += SpellHitFn(spell_mage_scorch_execute::HandleOnHit);
    }
};

namespace
{
    constexpr uint32 AURA_HIGH_HEALTH_BONUS = 300248;  // Tier-set aura on the caster
    constexpr float  HEALTH_THRESHOLD_PCT = 75.0f;   // Target must be above this %
}

/// ---------------------------------------------------------------------------
/// Helper mix-in: applies a caller-supplied multiplier when conditions match
/// ---------------------------------------------------------------------------
class SpellScript_HighHealthBonus : public SpellScript
{
protected:
    void ApplyBonusIfEligible(float multiplier)
    {
        Unit* caster = GetCaster();
        Unit* target = GetHitUnit();

        if (!caster || !target)
            return;

        if (!caster->HasAura(AURA_HIGH_HEALTH_BONUS))
            return;

        if (target->GetHealthPct() <= HEALTH_THRESHOLD_PCT)
            return;

        int32 dmg = GetHitDamage();
        dmg = int32(dmg * multiplier);
        SetHitDamage(dmg);
    }
};

/// ---------------------------------------------------------------------------
/// 133 – Fireball (+8 %)
/// ---------------------------------------------------------------------------
class spell_mage_custom_fireball : public SpellScript_HighHealthBonus
{
    PrepareSpellScript(spell_mage_custom_fireball);

    void HandleOnHit() { ApplyBonusIfEligible(1.13f); }

    void Register() override
    {
        OnHit += SpellHitFn(spell_mage_custom_fireball::HandleOnHit);
    }
};

/// ---------------------------------------------------------------------------
/// 116 – Frostbolt (+12 %)
/// ---------------------------------------------------------------------------
class spell_mage_custom_frostbolt : public SpellScript_HighHealthBonus
{
    PrepareSpellScript(spell_mage_custom_frostbolt);

    void HandleOnHit() { ApplyBonusIfEligible(1.09f); }   // ← 12 % multiplier

    void Register() override
    {
        OnHit += SpellHitFn(spell_mage_custom_frostbolt::HandleOnHit);
    }
};

namespace
{
    constexpr uint32 kBurstAuraId = 300260;   // 25 % bonus trigger aura
    constexpr uint32 kBurstSpellId = 300259;   // 25 % burst spell

    constexpr uint32 kDoTEnableAuraId = 300272;   // enables Ignite-style DoT
    constexpr uint32 kDoTSpellId = 300273;   // actual DoT spell
    constexpr uint32 kDoTDetonationSpellId = 300276;

    constexpr uint8  kDoTPercent = 10;       // 10 % of Pyro damage
    constexpr float  kSpreadRadius = 25.0f;    // copy range

    bool IsValidManaFlareSpreadTarget(Unit* caster, Unit* source, Unit* candidate, SpellInfo const* dotInfo)
    {
        if (!caster || !source || !candidate || !dotInfo || candidate == source || candidate == caster)
            return false;

        if (!candidate->IsInWorld() || !candidate->IsAlive() || !candidate->IsVisible())
            return false;

        if (!candidate->IsInMap(caster) || !candidate->IsInMap(source) || !candidate->InSamePhase(caster) || !candidate->InSamePhase(source))
            return false;

        if (!source->IsWithinDistInMap(candidate, kSpreadRadius))
            return false;

        if (candidate->HasAura(kDoTSpellId))
            return false;

        if (!candidate->isTargetableForAttack(false, caster) || !caster->IsValidAttackTarget(candidate, dotInfo))
            return false;

        if (candidate->HasUnitFlag(UNIT_FLAG_IMMUNE))
            return false;

        if (candidate->HasUnitState(UNIT_STATE_ROOT | UNIT_STATE_ISOLATED | UNIT_STATE_EVADE | UNIT_STATE_LOST_CONTROL | UNIT_STATE_UNATTACKABLE) ||
            candidate->HasRootAura() || candidate->HasUnattackableAura() || candidate->HasInvisibilityAura() || candidate->HasStealthAura())
            return false;

        if (candidate->IsTotem() || candidate->IsCritter() || candidate->GetCreatureType() == CREATURE_TYPE_NON_COMBAT_PET)
            return false;

        if (Creature* creature = candidate->ToCreature())
            if (creature->IsTrigger() || creature->IsCivilian())
                return false;

        if (candidate->IsImmunedToSpell(dotInfo) || candidate->IsImmunedToDamageOrSchool(dotInfo->GetSchoolMask()))
            return false;

        if (!caster->CanSeeOrDetect(candidate) || !caster->IsWithinLOSInMap(candidate) || !source->IsWithinLOSInMap(candidate))
            return false;

        return true;
    }

    Unit* SelectManaFlareSpreadTarget(Unit* caster, Unit* source, SpellInfo const* dotInfo)
    {
        if (!caster || !source || !dotInfo)
            return nullptr;

        std::list<Unit*> targets;
        Acore::AnyUnfriendlyUnitInObjectRangeCheck checker(source, caster, kSpreadRadius);
        Acore::UnitListSearcher<Acore::AnyUnfriendlyUnitInObjectRangeCheck> searcher(source, targets, checker);
        Cell::VisitObjects(source, searcher, kSpreadRadius);

        Unit* bestTarget = nullptr;
        float bestDist = kSpreadRadius + 1.0f;
        for (Unit* candidate : targets)
        {
            if (!IsValidManaFlareSpreadTarget(caster, source, candidate, dotInfo))
                continue;

            float dist = source->GetExactDist(candidate);
            if (dist < bestDist)
            {
                bestDist = dist;
                bestTarget = candidate;
            }
        }

        return bestTarget;
    }
}

class spell_mage_custom_pyroblast : public SpellScript
{
    PrepareSpellScript(spell_mage_custom_pyroblast);

    void HandleOnHit()
    {
        Unit* caster = GetCaster();
        Unit* target = GetHitUnit();
        if (!caster || !target)
            return;

        int32 hitDamage = GetHitDamage();

        /* -------------- 1. 20 % burst (unchanged) ---------------------- */
        if (caster->HasAura(kBurstAuraId) && hitDamage > 0)
        {
            int32 bonus = int32(hitDamage * 0.25f);
            caster->CastCustomSpell(target, kBurstSpellId,
                &bonus, nullptr, nullptr, true);
        }

        /* -------------- 2. Ignite-style DoT + stacking ----------------- */
        if (!caster->HasAura(kDoTEnableAuraId) || hitDamage <= 0)
            return;                                         // feature off

        SpellInfo const* dotInfo = sSpellMgr->GetSpellInfo(kDoTSpellId);
        if (!dotInfo)
            return;

        /* total extra damage to apply this cast */
        int32 totalIgnite = CalculatePct(hitDamage, kDoTPercent);

        int32 amplitude = dotInfo->Effects[EFFECT_0].Amplitude;   // ms
        uint32 maxDur = dotInfo->GetMaxDuration();              // ms
        if (amplitude <= 0 || maxDur == 0)
            return;

        /* how many ticks would a *fresh* DoT have? */
        uint32 maxTickCount = maxDur / amplitude;
        if (!maxTickCount)
            return;

        int32 baseTickDmg = totalIgnite / maxTickCount;
        if (totalIgnite > 0 && baseTickDmg <= 0)
            baseTickDmg = 1;

        /* -------------------------------------------------------------- */
        Aura* igniteAura = target->GetAura(kDoTSpellId, caster->GetGUID());
        bool const spreadBurn = igniteAura != nullptr;
        uint32  remainingDurMs = maxDur;   // assume fresh unless we find active
        int32   tickToApply = baseTickDmg;
        int32   spreadTickDmg = 0;

        if (igniteAura)   // already burning → stack damage onto existing DoT
        {
            remainingDurMs = igniteAura->GetDuration();
            uint32 ticksLeft = std::max<uint32>(1u, remainingDurMs / amplitude);

            tickToApply = totalIgnite / ticksLeft;          // full 10 % over rest
            if (totalIgnite > 0 && tickToApply <= 0)
                tickToApply = 1;

            if (AuraEffect* eff = igniteAura->GetEffect(EFFECT_0))
            {
                eff->SetAmount(eff->GetAmount() + tickToApply);
                spreadTickDmg = eff->GetAmount();
            }
        }
        else               // fresh application
        {
            caster->CastCustomSpell(target, kDoTSpellId,
                &tickToApply, nullptr, nullptr, true);

            if (Aura* newAura = target->GetAura(kDoTSpellId, caster->GetGUID()))
                if (AuraEffect* eff = newAura->GetEffect(EFFECT_0))
                    spreadTickDmg = eff->GetAmount();
        }

        /*-------------- 3. Spread to ONE nearby enemy ------------------*/
        if (spreadBurn && spreadTickDmg > 0)
        {
            // Search around the CURRENT TARGET (the burning unit).
            // “Unfriendly” is computed relative to 'caster'.
            // New API (VisitAllObjects was removed): use VisitObjects(center, visitor, radius)
            // LOS-gated spread + don’t reapply if already burning
            if (Unit* spreadTarget = SelectManaFlareSpreadTarget(caster, target, dotInfo))
            {
                caster->CastCustomSpell(spreadTarget, kDoTSpellId, &spreadTickDmg, nullptr, nullptr, true);

                if (Aura* newAura = spreadTarget->GetAura(kDoTSpellId, caster->GetGUID()))
                {
                    newAura->SetMaxDuration(remainingDurMs);
                    newAura->SetDuration(remainingDurMs);
                }
            }
        }
    }

    void Register() override
    {
        OnHit += SpellHitFn(spell_mage_custom_pyroblast::HandleOnHit);
    }
};

class spell_mage_mana_flare : public AuraScript
{
    PrepareAuraScript(spell_mage_mana_flare);

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        // Make sure the detonation spell exists in DBC
        return ValidateSpellInfo({ kDoTDetonationSpellId });
    }

    void AfterRemove(AuraEffect const* aurEff, AuraEffectHandleModes /*mode*/)
    {
        if (!GetTargetApplication() || GetTargetApplication()->GetRemoveMode() != AURA_REMOVE_BY_EXPIRE)
            return;

        Unit* holder = GetTarget();          // Unit that had the aura
        Unit* caster = GetCaster();          // Original caster (may equal holder)

        if (!holder || !caster || !holder->IsAlive() || !caster->IsAlive())
            return;

        // ---------------------------------------------------------------------
        //  Calculate 8 % of the caster’s total mana
        // ---------------------------------------------------------------------
        int32 manaBonus = CalculatePct(int32(caster->GetMaxPower(POWER_MANA)), 8);

        // Cast the detonation with custom base-points (Effect 0 = SCHOOL_DAMAGE)
        caster->CastCustomSpell(holder,        // target
            kDoTDetonationSpellId,             // spellId
            &manaBonus,                        // Effect 0 base-points
            nullptr, nullptr,
            true,                              // triggered
            nullptr, aurEff);                  // original aura link
    }

    void Register() override
    {
        AfterEffectRemove += AuraEffectRemoveFn(
            spell_mage_mana_flare::AfterRemove,
            EFFECT_0,                          // any effect index is fine
            SPELL_AURA_ANY,
            AURA_EFFECT_HANDLE_REAL);
    }
};

class player_mage_blink_charge_bridge : public PlayerScript
{
public:
    player_mage_blink_charge_bridge() : PlayerScript("player_mage_blink_charge_bridge", { PLAYERHOOK_ON_LOGIN, PLAYERHOOK_ON_LEARN_SPELL, PLAYERHOOK_ON_BEFORE_SEND_CHAT_MESSAGE }) { }

    void OnPlayerLogin(Player* player) override
    {
        SendBlinkChargeState(player);
    }

    void OnPlayerLearnSpell(Player* player, uint32 spellID) override
    {
        if (spellID == BLINK_SPELL_ID)
            SendBlinkChargeState(player);
    }

    void OnPlayerBeforeSendChatMessage(Player* player, uint32& /*type*/, uint32& lang, std::string& msg) override
    {
        if (lang != LANG_ADDON)
            return;

        if (msg == "BLINKCHG\tQ" || msg == "BLINKCHG\tQUERY")
            SendBlinkChargeState(player);
    }
};

void AddSC_mage_custom_spells()
{
    RegisterSpellScript(spell_mage_blink);
    RegisterSpellScript(spell_mage_blink_charge);
    RegisterSpellScript(spell_mage_glyph_of_arcane_barrage_custom);
    RegisterSpellScript(spell_mage_scorch_execute);
    RegisterSpellScript(spell_mage_custom_fireball);
    RegisterSpellScript(spell_mage_custom_frostbolt);
    RegisterSpellScript(spell_mage_custom_pyroblast);
    RegisterSpellScript(spell_mage_mana_flare);
    new player_mage_blink_charge_bridge();
}
