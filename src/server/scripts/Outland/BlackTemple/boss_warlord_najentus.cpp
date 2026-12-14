/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation; either version 2 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful, but WITHOUT
 * ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
 * FITNESS FOR A PARTICULAR PURPOSE. See the GNU General Public License for
 * more details.
 *
 * You should have received a copy of the GNU General Public License along
 * with this program. If not, see <http://www.gnu.org/licenses/>.
 */

#include "CreatureScript.h"
#include "GameObjectAI.h"
#include "GameObjectScript.h"
#include "Group.h"
#include "ScriptedCreature.h"
#include "SpellScriptLoader.h"
#include "black_temple.h"
#include "bot_ai.h"
#include "Player.h"
#include "SpellMgr.h"
#include "SpellScript.h"

#include <vector>

enum Yells
{
    SAY_AGGRO                       = 0,
    SAY_NEEDLE                      = 1,
    SAY_SLAY                        = 2,
    SAY_SPECIAL                     = 3,
    SAY_ENRAGE                      = 4,
    SAY_DEATH                       = 5
};

enum Spells
{
    SPELL_NEEDLE_SPINE              = 39992,
    SPELL_NEEDLE_SPINE_DAMAGE       = 39835,
    SPELL_TIDAL_BURST               = 39878,
    SPELL_TIDAL_SHIELD              = 39872,
    SPELL_IMPALING_SPINE            = 39837,
    SPELL_SUMMON_IMPALING_SPINE     = 39929,
    SPELL_BERSERK                   = 26662,
    SPELL_REMOVE_SPINES             = 40354
};

enum Events
{
    EVENT_ENRAGE                    = 2,
    EVENT_AUTO_PULL_SPINE           = 3
};

enum Misc
{
    ITEM_NAJENTUS_SPINE             = 32408,
    GO_NAJENTUS_SPINE               = 185584
};

namespace
{
    bool IsPlayerOrNPCBot(Unit* target)
    {
        if (!target || !target->IsAlive())
            return false;

        if (target->IsPlayer())
            return true;

        if (Creature* creature = target->ToCreature())
            return creature->IsNPCBot() && !creature->IsTempBot() && !creature->IsFreeBot() && creature->GetBotAI();

        return false;
    }

    Unit* SelectRandomPlayerOrNPCBotFromThreat(Creature* source, float range)
    {
        if (!source)
            return nullptr;

        std::vector<Unit*> targets;
        targets.reserve(source->GetThreatMgr().GetThreatListSize());

        for (ThreatReference const* ref : source->GetThreatMgr().GetUnsortedThreatList())
        {
            if (!ref || ref->IsOffline())
                continue;

            Unit* target = ref->GetVictim();
            if (!IsPlayerOrNPCBot(target))
                continue;

            if (!source->IsValidAttackTarget(target))
                continue;

            if (range > 0.0f && !source->IsWithinDistInMap(target, range))
                continue;

            targets.push_back(target);
        }

        if (targets.empty())
            return nullptr;

        return targets[urand(0u, uint32(targets.size() - 1))];
    }

    void NotifyImpaledBot(Unit* target)
    {
        Creature* bot = target ? target->ToCreature() : nullptr;
        if (!bot || !bot->IsNPCBot())
            return;

        bot->Yell("Impaled! Pull the Naj'entus Spine!", LANG_UNIVERSAL);
        if (Player* owner = bot->GetBotOwner())
            bot->Whisper("I'm impaled by Naj'entus. Pull the spine and use it on the shield!", LANG_UNIVERSAL, owner);
    }
}

struct boss_najentus : public BossAI
{
    boss_najentus(Creature* creature) : BossAI(creature, DATA_HIGH_WARLORD_NAJENTUS) { }

    void Reset() override
    {
        _Reset();
        me->m_Events.CancelEventGroup(EVENT_ENRAGE);
        DoCastSelf(SPELL_REMOVE_SPINES);
    }

    void JustEngagedWith(Unit* who) override
    {
        BossAI::JustEngagedWith(who);
        Talk(SAY_AGGRO);
        DoCastSelf(SPELL_REMOVE_SPINES);

        me->m_Events.AddEventAtOffset([this] {
            Talk(SAY_ENRAGE);
            DoCastSelf(SPELL_BERSERK, true);
        }, 8min, EVENT_ENRAGE);

        ScheduleTimedEvent(25s, 100s, [&]
        {
            Talk(SAY_SPECIAL);
        }, 25s, 100s);

        ScheduleTimedEvent(10s, [&]
        {
            me->CastCustomSpell(SPELL_NEEDLE_SPINE, SPELLVALUE_MAX_TARGETS, 3, me, false);
        }, 15s, 15s);

        ScheduleTimedEvent(21s, [&]
        {
            if (Unit* target = SelectRandomPlayerOrNPCBotFromThreat(me, 100.0f))
            {
                DoCast(target, SPELL_IMPALING_SPINE);
                // The stock spell summons an ownerless object. Keep the exact impaled unit as owner.
                float x, y, z;
                target->GetClosePoint(x, y, z, DEFAULT_WORLD_OBJECT_SIZE);
                uint32 duration = sSpellMgr->GetSpellInfo(SPELL_SUMMON_IMPALING_SPINE)->GetDuration() / IN_MILLISECONDS;
                if (GameObject* spine = target->SummonGameObject(GO_NAJENTUS_SPINE, x, y, z,
                    target->GetOrientation(), 0.0f, 0.0f, 0.0f, 0.0f, duration))
                {
                    spine->SetSpellId(SPELL_SUMMON_IMPALING_SPINE);
                    NotifyImpaledBot(target);
                }
                else
                    target->RemoveAurasDueToSpell(SPELL_IMPALING_SPINE);
                Talk(SAY_NEEDLE);
            }
        }, 20s, 20s);

        ScheduleTimedEvent(45s, [&]
        {
            DoCastSelf(SPELL_TIDAL_SHIELD);
            scheduler.DelayAll(10s);
        }, 45s, 45s);
    }

    void KilledUnit(Unit* victim) override
    {
        Talk(SAY_SLAY, victim);
    }

    void JustDied(Unit* killer) override
    {
        BossAI::JustDied(killer);
        me->m_Events.CancelEventGroup(EVENT_ENRAGE);
        Talk(SAY_DEATH);
    }

};

struct go_najentus_spine : public GameObjectAI
{
    go_najentus_spine(GameObject* go) : GameObjectAI(go) { }

    void Reset() override
    {
        _events.Reset();
        _claimed = false;
        _events.ScheduleEvent(EVENT_AUTO_PULL_SPINE, 5s);
    }

    bool GossipHello(Player* player, bool /*reportUse*/) override
    {
        // A player pulling the spine always bypasses the automatic collection delay.
        TryRemoveSpine(player);
        // The stock linked trap only targets players. Handle the exact owner here,
        // and suppress the stock item spell so a click cannot award a second spine.
        return true;
    }

    void UpdateAI(uint32 diff) override
    {
        if (_claimed || me->getLootState() == GO_JUST_DEACTIVATED)
            return;

        _events.Update(diff);
        if (_events.ExecuteEvent() != EVENT_AUTO_PULL_SPINE)
            return;

        Unit* owner = me->GetOwner();
        InstanceScript* instance = me->GetInstanceScript();
        if (!owner || !owner->IsAlive() || !owner->HasAura(SPELL_IMPALING_SPINE) ||
            !instance || instance->GetBossState(DATA_HIGH_WARLORD_NAJENTUS) != IN_PROGRESS)
        {
            if (owner)
                owner->RemoveAurasDueToSpell(SPELL_IMPALING_SPINE);
            me->SetLootState(GO_JUST_DEACTIVATED);
            return;
        }

        if (Player* player = owner->ToPlayer())
        {
            // Automatic collection is assistance for groups with NPCBots only.
            Group const* group = player->GetGroup();
            if (!group || !group->GetFirstBotMember())
                return;

            if (!TryRemoveSpine(player))
                // Full bags must not consume the spine or silently lose the item.
                _events.ScheduleEvent(EVENT_AUTO_PULL_SPINE, 5s);
        }
    }

private:
    bool TryRemoveSpine(Player* clicker)
    {
        if (_claimed || me->getLootState() == GO_JUST_DEACTIVATED || !clicker || !clicker->IsAlive())
            return false;

        Unit* owner = me->GetOwner();
        InstanceScript* instance = me->GetInstanceScript();
        if (!IsPlayerOrNPCBot(owner) || !owner->HasAura(SPELL_IMPALING_SPINE) ||
            !instance || instance->GetBossState(DATA_HIGH_WARLORD_NAJENTUS) != IN_PROGRESS)
            return false;

        // Manual pulls reward the clicker; automatic collection passes the impaled player.
        if (!clicker->AddItem(ITEM_NAJENTUS_SPINE, 1))
            return false;

        _claimed = true;
        owner->RemoveAurasDueToSpell(SPELL_IMPALING_SPINE);
        me->SetLootState(GO_JUST_DEACTIVATED);
        _events.Reset();
        return true;
    }

    EventMap _events;
    bool _claimed = false;
};

class spell_najentus_needle_spine : public SpellScript
{
    PrepareSpellScript(spell_najentus_needle_spine);

    void HandleDummy(SpellEffIndex  /*effIndex*/)
    {
        if (Unit* target = GetHitUnit())
            GetCaster()->CastSpell(target, SPELL_NEEDLE_SPINE_DAMAGE, true);
    }

    void Register() override
    {
        OnEffectHitTarget += SpellEffectFn(spell_najentus_needle_spine::HandleDummy, EFFECT_0, SPELL_EFFECT_DUMMY);
    }
};

class spell_najentus_hurl_spine : public SpellScript
{
    PrepareSpellScript(spell_najentus_hurl_spine);

    void HandleSchoolDamage(SpellEffIndex  /*effIndex*/)
    {
        Unit* target = GetHitUnit();
        if (target && target->HasAura(SPELL_TIDAL_SHIELD))
        {
            target->RemoveAurasDueToSpell(SPELL_TIDAL_SHIELD);
            target->CastSpell(target, SPELL_TIDAL_BURST, true);
        }
    }

    void Register() override
    {
        OnEffectHitTarget += SpellEffectFn(spell_najentus_hurl_spine::HandleSchoolDamage, EFFECT_0, SPELL_EFFECT_SCHOOL_DAMAGE);
    }
};

class spell_najentus_remove_spines : public SpellScript
{
    PrepareSpellScript(spell_najentus_remove_spines);

    void RemoveSpines()
    {
        if (Unit* caster = GetCaster())
        {
            caster->GetMap()->DoForAllPlayers([&](Player* player)
            {
                player->DestroyItemCount(ITEM_NAJENTUS_SPINE, 5, true);
            });
        }
    }

    void Register() override
    {
        OnCast += SpellCastFn(spell_najentus_remove_spines::RemoveSpines);
    }
};

void AddSC_boss_najentus()
{
    RegisterBlackTempleCreatureAI(boss_najentus);
    RegisterGameObjectAI(go_najentus_spine);
    RegisterSpellScript(spell_najentus_needle_spine);
    RegisterSpellScript(spell_najentus_hurl_spine);
    RegisterSpellScript(spell_najentus_remove_spines);
}
