/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 * This program is free software; you can redistribute it and/or modify it under the terms of the
 * GNU General Public License as published by the Free Software Foundation; either version 2 of
 * the License, or (at your option) any later version.
 */

#include "ScriptMgr.h"
#include "LevelingChallengeMgr.h"
#include "Creature.h"
#include "DatabaseEnv.h"
#include "EventMap.h"
#include "ObjectAccessor.h"
#include "Player.h"
#include "QuestDef.h"
#include "ScriptedCreature.h"
#include "SpellAuras.h"
#include "SpellInfo.h"
#include "StringFormat.h"
#include "TemporarySummon.h"

namespace
{
    enum HunterEntries : uint32
    {
        HunterMelee = 748000,
        HunterRanged = 748001,
        HunterCaster = 748002
    };

    enum HunterEvents : uint32
    {
        EventValidate = 1,
        EventSpecialAttack = 2
    };

    enum HunterSpells : uint32
    {
        SpellKick = 1766,
        SpellShoot = 6660,
        SpellFireball = 133
    };

    void ClearQuestProof(Player* player, uint32 questId)
    {
        auto& state = player->GetLevelingChallengeState();
        bool changed = state.soloQuests.erase(questId) != 0;
        for (uint8 campaign = 0; campaign < LevelingChallenges::CampaignCount; ++campaign)
        {
            std::string const prefix = Acore::StringFormat("quest.{}.{}.", uint32(campaign), questId);
            for (auto it = state.progress.begin(); it != state.progress.end();)
                if (it->first.starts_with(prefix))
                {
                    it = state.progress.erase(it);
                    changed = true;
                }
                else
                    ++it;
        }
        if (changed)
            state.dirty = true;
    }
}

class leveling_challenge_world : public WorldScript
{
public:
    leveling_challenge_world() : WorldScript("leveling_challenge_world") { }
    void OnAfterConfigLoad(bool /*reload*/) override { sLevelingChallengeMgr->LoadConfig(); }
    void OnStartup() override { sLevelingChallengeMgr->LoadAccountRewards(); }
};

class leveling_challenge_player : public PlayerScript
{
public:
    leveling_challenge_player() : PlayerScript("leveling_challenge_player") { }

    void OnPlayerLogin(Player* player) override { sLevelingChallengeMgr->OnLogin(player); }
    void OnPlayerBeforeLogout(Player* player) override { sLevelingChallengeMgr->OnLogout(player); }
    bool OnPlayerBeforeTeleport(Player* player, uint32 /*map*/, float /*x*/, float /*y*/, float /*z*/,
        float /*orientation*/, uint32 /*options*/, Unit* /*target*/) override
    {
        sLevelingChallengeMgr->OnTeleport(player);
        return true;
    }
    void OnPlayerUpdate(Player* player, uint32 diff) override { sLevelingChallengeMgr->Update(player, diff); }
    void OnPlayerQuestComputeXP(Player* player, Quest const* quest, uint32& xp) override
    {
        sLevelingChallengeMgr->QuestXP(player, quest, xp);
    }
    void OnPlayerQuestAccept(Player* player, Quest const* quest) override
    {
        sLevelingChallengeMgr->BeginActivity(player);
        ClearQuestProof(player, quest->GetQuestId());
    }
    void OnPlayerQuestAbandon(Player* player, uint32 questId) override
    {
        ClearQuestProof(player, questId);
    }
    void OnPlayerQuestReward(Player* player, Quest const* quest, uint32 /*reward*/, bool /*previouslyRewarded*/,
        CharacterDatabaseTransaction /*trans*/) override
    {
        // XP has consumed its verified proof; native SaveToDB follows in the same reward transaction.
        ClearQuestProof(player, quest->GetQuestId());
    }
    void OnPlayerStoreNewItem(Player* player, Item* /*item*/, uint32 /*count*/) override
    {
        sLevelingChallengeMgr->BeginActivity(player);
    }
    void OnPlayerCreatureKill(Player* player, Creature* /*creature*/) override
    {
        sLevelingChallengeMgr->BeginActivity(player);
    }
    void OnPlayerDeleteFromDB(CharacterDatabaseTransaction trans, uint32 guid) override
    {
        auto* statement = CharacterDatabase.GetPreparedStatement(CHAR_DEL_LEVELING_CHALLENGES);
        statement->SetData(0, guid);
        trans->Append(statement);
    }
};

class leveling_challenge_aura : public UnitScript
{
public:
    leveling_challenge_aura() : UnitScript("leveling_challenge_aura") { }
    void OnAuraApply(Unit* unit, Aura* aura) override
    {
        Unit* caster = aura->GetCaster();
        if (aura->GetSpellInfo()->IsPositive())
            sLevelingChallengeMgr->RecordSupport(caster, unit);
        else
            sLevelingChallengeMgr->RecordDamage(caster, unit);
    }
};

struct npc_leveling_challenge_hunter : public ScriptedAI
{
    explicit npc_leveling_challenge_hunter(Creature* creature) : ScriptedAI(creature) { }

    ObjectGuid _owner;
    EventMap _events;
    bool _defeatRecorded = false;

    void ClearEncounter()
    {
        if (Player* player = ObjectAccessor::FindPlayer(_owner))
        {
            auto& state = player->GetLevelingChallengeState();
            if (state.hunterGuid == me->GetGUID().GetRawValue())
            {
                state.hunterGuid = 0;
                state.activeHunterEntry = 0;
                state.progress.erase("hunterEncounter");
                state.dirty = true;
            }
        }
    }

    bool CanAIAttack(Unit const* target) const override
    {
        Player const* owner = target ? target->GetAffectingPlayer() : nullptr;
        return owner && owner->GetGUID() == _owner && !target->IsNPCBotOrPet();
    }

    void JustDied(Unit* /*killer*/) override
    {
        ClearEncounter();
        me->DespawnOrUnsummon(Milliseconds(1000));
    }

    void SetGUID(ObjectGuid const& guid, int32 /*id*/) override
    {
        _owner = guid;
        Player* player = ObjectAccessor::FindPlayer(_owner);
        if (!player)
            return;
        uint32 const level = player->GetLevel();
        me->SetLevel(uint8(level));
        uint32 const health = 140 + level * level * 2;
        me->SetCreateHealth(health);
        me->SetMaxHealth(health);
        me->SetHealth(health);
        me->SetBaseWeaponDamage(BASE_ATTACK, MINDAMAGE, 3.0f + float(level) * 1.5f);
        me->SetBaseWeaponDamage(BASE_ATTACK, MAXDAMAGE, 6.0f + float(level) * 2.0f);
        me->UpdateDamagePhysical(BASE_ATTACK);
        me->SetPower(POWER_MANA, me->GetMaxPower(POWER_MANA));
        _events.ScheduleEvent(EventValidate, Milliseconds(1000));
        _events.ScheduleEvent(EventSpecialAttack, Milliseconds(3000));
    }

    void DamageTaken(Unit* attacker, uint32& damage, DamageEffectType /*type*/, SpellSchoolMask /*school*/) override
    {
        Player const* owner = attacker ? attacker->GetAffectingPlayer() : nullptr;
        if (!owner || owner->GetGUID() != _owner || attacker->IsNPCBotOrPet())
            damage = 0;
    }

    void KilledUnit(Unit* victim) override
    {
        if (!_defeatRecorded && victim->GetGUID() == _owner)
        {
            _defeatRecorded = true;
            sLevelingChallengeMgr->HunterDefeat(victim->ToPlayer());
            ClearEncounter();
            me->DespawnOrUnsummon(Milliseconds(1000));
        }
    }

    void UpdateAI(uint32 diff) override
    {
        _events.Update(diff);
        while (uint32 event = _events.ExecuteEvent())
        {
            Player* player = ObjectAccessor::FindPlayer(_owner);
            if (!player || !player->IsAlive() || player->FindMap() != me->FindMap()
                || !sLevelingChallengeMgr->IsActive(player, LevelingChallenges::Id::Hunted)
                || player->IsBeingTeleported() || player->IsInFlight() || player->GetVehicle()
                || player->GetTransport() || player->IsInWater() || me->GetDistance(player) > 90.0f)
            {
                me->DespawnOrUnsummon();
                return;
            }
            switch (event)
            {
                case EventValidate:
                    if (!me->GetVictim())
                        AttackStart(player);
                    _events.ScheduleEvent(EventValidate, Milliseconds(1000));
                    break;
                case EventSpecialAttack:
                    if (me->GetEntry() == HunterMelee)
                    {
                        if (player->IsNonMeleeSpellCast(false) && me->IsWithinMeleeRange(player))
                            DoCast(player, SpellKick, true);
                    }
                    else
                    {
                        int32 const damage = int32(8 + player->GetLevel() * 3);
                        me->CastCustomSpell(player, me->GetEntry() == HunterRanged ? SpellShoot : SpellFireball,
                            &damage, nullptr, nullptr, true);
                    }
                    _events.ScheduleEvent(EventSpecialAttack,
                        Milliseconds(me->GetEntry() == HunterMelee ? 9000 : 5000));
                    break;
                default:
                    break;
            }
        }
        if (UpdateVictim())
            DoMeleeAttackIfReady();
    }
};

void AddSC_leveling_challenges()
{
    new leveling_challenge_world();
    new leveling_challenge_player();
    new leveling_challenge_aura();
    RegisterCreatureAI(npc_leveling_challenge_hunter);
}
