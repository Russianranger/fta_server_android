#include "TimewalkingMgr.h"

#include "Chat.h"
#include "Creature.h"
#include "Player.h"
#include "ScriptMgr.h"
#include "Spell.h"
#include "SpellInfo.h"
#include "SpellMgr.h"
#include "Unit.h"

#include <string_view>

using namespace Timewalking;

namespace
{
    constexpr char const* TIMEWALKING_ADDON_PREFIX = "DinkleTW";

    bool StartsWith(std::string_view text, std::string_view prefix)
    {
        return text.size() >= prefix.size() && text.substr(0, prefix.size()) == prefix;
    }
}

class Timewalking_WorldScript : public WorldScript
{
public:
    Timewalking_WorldScript() : WorldScript("Timewalking_WorldScript", {
        WORLDHOOK_ON_AFTER_CONFIG_LOAD,
        WORLDHOOK_ON_STARTUP
    }) { }

    void OnAfterConfigLoad(bool reload) override
    {
        sTimewalking->LoadConfig(reload);
        if (reload)
            sTimewalking->LoadFromDB();
    }

    void OnStartup() override
    {
        sTimewalking->LoadConfig(false);
        sTimewalking->LoadFromDB();
    }
};

class Timewalking_AllMapScript : public AllMapScript
{
public:
    Timewalking_AllMapScript() : AllMapScript("Timewalking_AllMapScript", {
        ALLMAPHOOK_ON_PLAYER_ENTER_ALL,
        ALLMAPHOOK_ON_PLAYER_LEAVE_ALL,
        ALLMAPHOOK_ON_MAP_UPDATE
    }) { }

    void OnPlayerEnterAll(Map* map, Player* player) override
    {
        sTimewalking->OnPlayerEnterMap(map, player);
    }

    void OnPlayerLeaveAll(Map* map, Player* player) override
    {
        sTimewalking->OnPlayerLeaveMap(map, player);
    }

    void OnMapUpdate(Map* map, uint32 diff) override
    {
        sTimewalking->OnMapUpdate(map, diff);
    }
};

class Timewalking_AllSpellScript : public AllSpellScript
{
public:
    Timewalking_AllSpellScript() : AllSpellScript("Timewalking_AllSpellScript", {
        ALLSPELLHOOK_CAN_PREPARE
    }) { }

    bool CanPrepare(Spell* spell, SpellCastTargets const* targets, AuraEffect const* triggeredByAura) override
    {
        static thread_local bool replacing = false;

        if (replacing || !spell || !targets)
            return true;

        SpellInfo const* spellInfo = spell->GetSpellInfo();
        Unit* caster = spell->GetCaster();
        if (!spellInfo || !caster)
            return true;

        uint32 replacementSpellId = sTimewalking->GetSpellReplacement(caster, spellInfo->Id);
        if (!replacementSpellId || replacementSpellId == spellInfo->Id)
            return true;

        SpellInfo const* replacementSpellInfo = sSpellMgr->GetSpellInfo(replacementSpellId);
        if (!replacementSpellInfo)
            return true;

        ObjectGuid originalCaster = spell->GetOriginalCaster() ? spell->GetOriginalCaster()->GetGUID() : ObjectGuid::Empty;
        TriggerCastFlags triggerFlags = spell->IsTriggered() ? TRIGGERED_FULL_MASK : TRIGGERED_NONE;

        replacing = true;
        caster->CastSpell(*targets, replacementSpellInfo, nullptr, triggerFlags, nullptr, triggeredByAura, originalCaster);
        replacing = false;

        return false;
    }
};

class Timewalking_AllCreatureScript : public AllCreatureScript
{
public:
    Timewalking_AllCreatureScript() : AllCreatureScript("Timewalking_AllCreatureScript") { }

    void OnBeforeCreatureSelectLevel(CreatureTemplate const* /*creatureTemplate*/, Creature* creature, uint8& level) override
    {
        sTimewalking->OnBeforeCreatureSelectLevel(creature, level);
    }

    void OnCreatureSelectLevel(CreatureTemplate const* /*creatureTemplate*/, Creature* creature) override
    {
        sTimewalking->OnCreatureSelectLevel(creature);
    }

    void OnCreatureAddWorld(Creature* creature) override
    {
        sTimewalking->OnCreatureSelectLevel(creature);
    }

    void OnAllCreatureUpdate(Creature* creature, uint32 diff) override
    {
        sTimewalking->OnCreatureUpdate(creature, diff);
    }
};

class Timewalking_UnitScript : public UnitScript
{
public:
    Timewalking_UnitScript() : UnitScript("Timewalking_UnitScript", true, {
        UNITHOOK_MODIFY_PERIODIC_DAMAGE_AURAS_TICK,
        UNITHOOK_MODIFY_MELEE_DAMAGE,
        UNITHOOK_MODIFY_SPELL_DAMAGE_TAKEN,
        UNITHOOK_MODIFY_HEAL_RECEIVED,
        UNITHOOK_ON_UNIT_DEATH
    }) { }

    void ModifyPeriodicDamageAurasTick(Unit* target, Unit* attacker, uint32& damage, SpellInfo const* spellInfo) override
    {
        sTimewalking->ModifyPeriodicDamage(target, attacker, damage, spellInfo);
    }

    void ModifyMeleeDamage(Unit* target, Unit* attacker, uint32& damage) override
    {
        sTimewalking->ModifyMeleeDamage(target, attacker, damage);
    }

    void ModifySpellDamageTaken(Unit* target, Unit* attacker, int32& damage, SpellInfo const* spellInfo) override
    {
        sTimewalking->ModifySpellDamageTaken(target, attacker, damage, spellInfo);
    }

    void ModifyHealReceived(Unit* target, Unit* healer, uint32& heal, SpellInfo const* spellInfo) override
    {
        sTimewalking->ModifyHealReceived(target, healer, heal, spellInfo);
    }

    void OnUnitDeath(Unit* unit, Unit* killer) override
    {
        sTimewalking->OnUnitDeath(unit, killer);
    }
};

class Timewalking_PlayerScript : public PlayerScript
{
public:
    Timewalking_PlayerScript() : PlayerScript("Timewalking_PlayerScript", {
        PLAYERHOOK_ON_PLAYER_RELEASED_GHOST,
        PLAYERHOOK_CAN_REPOP_AT_GRAVEYARD,
        PLAYERHOOK_CAN_PLAYER_USE_PRIVATE_CHAT
    }) { }

    void OnPlayerReleasedGhost(Player* player) override
    {
        sTimewalking->OnPlayerReleasedGhost(player);
    }

    bool OnPlayerCanRepopAtGraveyard(Player* player) override
    {
        return sTimewalking->OnPlayerCanRepopAtGraveyard(player);
    }

    bool OnPlayerCanUseChat(Player* player, uint32 type, uint32 language, std::string& msg, Player* receiver) override
    {
        if (type != CHAT_MSG_WHISPER || language != LANG_ADDON || !player || receiver != player)
            return true;

        std::string_view raw(msg);
        std::string_view prefix(TIMEWALKING_ADDON_PREFIX);

        if (!StartsWith(raw, prefix) || raw.size() <= prefix.size() || raw[prefix.size()] != '\t')
            return true;

        sTimewalking->HandleAddonRequest(player, raw.substr(prefix.size() + 1));
        return false;
    }
};

void AddSC_mod_timewalking()
{
    new Timewalking_WorldScript();
    new Timewalking_AllMapScript();
    new Timewalking_AllSpellScript();
    new Timewalking_AllCreatureScript();
    new Timewalking_UnitScript();
    new Timewalking_PlayerScript();
}
