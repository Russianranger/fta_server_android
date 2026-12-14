#include "ScriptMgr.h"
#include "SpellScript.h"
#include "SpellAuraEffects.h"
#include "ObjectAccessor.h"
#include "Player.h"
#include "Creature.h"
#include "Log.h"
#include "World.h"
#include "Map.h"

#include "botmgr.h"
#include "bot_ai.h"

#include <cmath>
#include <limits>

// Notes:
// - Movement now happens ONLY at OnEffectLaunch.
// - OnEffectHit hooks removed to prevent a second move after retargeting.
// - Keeps WMO safety by probing around the PLAYER Z and clamping per-bot.

namespace
{
    // Treat a VMAP miss as "deep void"
    inline bool IsInvalidZ(float z) { return z <= -5000.0f; }

    // Tri-ray VMAP probe around a reference height (prevZ) to pick the correct WMO floor.
    // Probes prevZ+H, prevZ, prevZ-H/2 with bounded search distance and selects the shortest 3D ray.
    inline float ResolveHeightTriRay(Map* map, uint32 phaseMask, float x, float y, float prevZ, float maxTravelDistZ = 6.0f)
    {
        if (!map)
            return prevZ;

        float z1 = map->GetHeight(phaseMask, x, y, prevZ + maxTravelDistZ, /*useVmaps=*/true, /*searchDist=*/25.0f);
        float z2 = map->GetHeight(phaseMask, x, y, prevZ,               /*useVmaps=*/true, /*searchDist=*/25.0f);
        float z3 = map->GetHeight(phaseMask, x, y, prevZ - maxTravelDistZ / 2.0f, /*useVmaps=*/true, /*searchDist=*/25.0f);

        bool v1 = !IsInvalidZ(z1);
        bool v2 = !IsInvalidZ(z2);
        bool v3 = !IsInvalidZ(z3);

        if (!v1 && !v2 && !v3)
            return prevZ;

        auto d3 = [&](float zr) -> float { float dz = zr - prevZ; return std::sqrt(dz * dz); };

        float bestZ = prevZ;
        float bestD = std::numeric_limits<float>::max();
        if (v1) { float d = d3(z1); if (d < bestD) { bestD = d; bestZ = z1; } }
        if (v2) { float d = d3(z2); if (d < bestD) { bestD = d; bestZ = z2; } }
        if (v3) { float d = d3(z3); if (d < bestD) { bestD = d; bestZ = z3; } }
        return bestZ;
    }

    inline Unit* GetPlayerSelectedUnit(Player* player)
    {
        if (!player)
            return nullptr;

        ObjectGuid selGuid = player->GetTarget();
        if (!selGuid)
            return nullptr;

        return ObjectAccessor::GetUnit(*player, selGuid);
    }

    inline bool IsGroupNpcBotOf(Player* player, Unit* unit)
    {
        if (!player || !unit)
            return false;

        Creature* c = unit->ToCreature();
        if (!c || !c->IsNPCBot())
            return false;

        for (Unit* member : BotMgr::GetAllGroupMembers(player))
            if (member && member->GetGUID() == unit->GetGUID())
                return true;

        return false;
    }

    // Per-bot safety: clamp Z to allowed ground/water before sending.
    inline void SafeMoveOneBotTo(Creature* bot, Position const& dest)
    {
        if (!bot || !bot->IsAlive())
            return;

        float x = dest.GetPositionX();
        float y = dest.GetPositionY();
        float z = dest.GetPositionZ();

        if (!bot->CanFly())
            bot->UpdateAllowedPositionZ(x, y, z);

        Position finalPos;
        finalPos.Relocate(x, y, z, dest.GetOrientation());

        if (bot_ai* ai = bot->GetBotAI())
            ai->MoveToSendPosition(finalPos);
    }

    template <class Pred>
    inline void MoveGroupBotsFilteredTo(Player* player, Position const& dest, Pred&& predicate)
    {
        if (!player)
            return;

        Map* playerMap = player->GetMap();
        for (Unit* member : BotMgr::GetAllGroupMembers(player))
        {
            if (!member || !member->IsInWorld() || !member->IsAlive())
                continue;

            if (member->FindMap() != playerMap)
                continue;

            Creature* c = member->ToCreature();
            if (!c || !c->IsNPCBot())
                continue;

            bot_ai* ai = c->GetBotAI();
            if (!ai)
                continue;

            if (predicate(c, ai))
                SafeMoveOneBotTo(c, dest);
        }
    }

    inline bool IsRangedBot(Creature* /*c*/, bot_ai* ai)
    {
        return ai && ai->HasRole(BOT_ROLE_RANGED);
    }

    inline bool IsMeleeDPS(Creature* c, bot_ai* ai)
    {
        if (!ai)
            return false;
        if (!ai->HasRole(BOT_ROLE_DPS))
            return false;
        if (ai->HasRole(BOT_ROLE_RANGED))
            return false;
        if (ai->IsTank(c))
            return false;
        return true;
    }

    inline bool IsTankBot(Creature* c, bot_ai* ai)
    {
        if (!ai)
            return false;

        if (ai->HasRole(BOT_ROLE_TANK))
            return true;

        return ai->IsTank(c);
    }

    // Helper: fire the instant ground visual 300321 at pos (no travel time)
    inline void FireVisual300321(Player* player, Position const& pos)
    {
        if (!player)
            return;
        player->CastSpell(pos.GetPositionX(), pos.GetPositionY(), pos.GetPositionZ(), 300321, false);
    }

    // Resolve destination from spell context and make it WMO-safe.
    inline Position GetResolvedClickPosition(SpellScript* script, Player* playerCaster)
    {
        float x, y, z;
        if (auto loc = script->GetExplTargetDest())
        {
            x = loc->GetPositionX();
            y = loc->GetPositionY();
            z = loc->GetPositionZ();
        }
        else if (GameObject* go = script->GetHitGObj())
        {
            x = go->GetPositionX(); y = go->GetPositionY(); z = go->GetPositionZ();
        }
        else if (Unit* hu = script->GetHitUnit())
        {
            x = hu->GetPositionX(); y = hu->GetPositionY(); z = hu->GetPositionZ();
        }
        else
        {
            x = playerCaster->GetPositionX(); y = playerCaster->GetPositionY(); z = playerCaster->GetPositionZ();
        }

        // WMO-safe: probe around the PLAYER's current Z, not the raw click Z
        float refZ = playerCaster->GetPositionZ();
        float rz = ResolveHeightTriRay(playerCaster->GetMap(), playerCaster->GetPhaseMask(), x, y, refZ);

        Position finalPos;
        finalPos.Relocate(x, y, rz);
        return finalPos;
    }
}

// ============================================================================
// RANGED
// ============================================================================
class spell_npc_bot_smoke_flare_ranged : public SpellScriptLoader
{
public:
    spell_npc_bot_smoke_flare_ranged() : SpellScriptLoader("spell_npc_bot_smoke_flare_ranged") {}

    class script_impl : public SpellScript
    {
        PrepareSpellScript(script_impl);

        void HandleLaunch(SpellEffIndex /*effIndex*/)
        {
            Unit* caster = GetCaster();
            if (!caster || caster->GetTypeId() != TYPEID_PLAYER)
                return;

            Player* playerCaster = caster->ToPlayer();

            Position finalPos = GetResolvedClickPosition(this, playerCaster);

            // Visual at destination
            FireVisual300321(playerCaster, finalPos);

            // Selected NPCBot override
            if (Unit* selected = GetPlayerSelectedUnit(playerCaster))
            {
                if (IsGroupNpcBotOf(playerCaster, selected))
                {
                    if (Creature* bot = selected->ToCreature())
                    {
                        SafeMoveOneBotTo(bot, finalPos);
                        return;
                    }
                }
            }

            MoveGroupBotsFilteredTo(playerCaster, finalPos, IsRangedBot);
        }

        void Register() override
        {
            OnEffectLaunch += SpellEffectFn(script_impl::HandleLaunch, EFFECT_0, SPELL_EFFECT_ANY);
            // Removed OnEffectHit to avoid double dispatch
        }
    };

    SpellScript* GetSpellScript() const override { return new script_impl(); }
};

// ============================================================================
// MELEE (exclude tanks)
// ============================================================================
class spell_npc_bot_smoke_flare_melee : public SpellScriptLoader
{
public:
    spell_npc_bot_smoke_flare_melee() : SpellScriptLoader("spell_npc_bot_smoke_flare_melee") {}

    class script_impl : public SpellScript
    {
        PrepareSpellScript(script_impl);

        void HandleLaunch(SpellEffIndex /*effIndex*/)
        {
            Unit* caster = GetCaster();
            if (!caster || caster->GetTypeId() != TYPEID_PLAYER)
                return;

            Player* playerCaster = caster->ToPlayer();

            Position finalPos = GetResolvedClickPosition(this, playerCaster);

            FireVisual300321(playerCaster, finalPos);

            if (Unit* selected = GetPlayerSelectedUnit(playerCaster))
            {
                if (IsGroupNpcBotOf(playerCaster, selected))
                {
                    if (Creature* bot = selected->ToCreature())
                    {
                        SafeMoveOneBotTo(bot, finalPos);
                        return;
                    }
                }
            }

            MoveGroupBotsFilteredTo(playerCaster, finalPos, IsMeleeDPS);
        }

        void Register() override
        {
            OnEffectLaunch += SpellEffectFn(script_impl::HandleLaunch, EFFECT_0, SPELL_EFFECT_ANY);
            // Removed OnEffectHit to avoid double dispatch
        }
    };

    SpellScript* GetSpellScript() const override { return new script_impl(); }
};

// ============================================================================
// TANK
// ============================================================================
class spell_npc_bot_smoke_flare_tank : public SpellScriptLoader
{
public:
    spell_npc_bot_smoke_flare_tank() : SpellScriptLoader("spell_npc_bot_smoke_flare_tank") {}

    class script_impl : public SpellScript
    {
        PrepareSpellScript(script_impl);

        void HandleLaunch(SpellEffIndex /*effIndex*/)
        {
            Unit* caster = GetCaster();
            if (!caster || caster->GetTypeId() != TYPEID_PLAYER)
                return;

            Player* playerCaster = caster->ToPlayer();

            Position finalPos = GetResolvedClickPosition(this, playerCaster);

            FireVisual300321(playerCaster, finalPos);

            if (Unit* selected = GetPlayerSelectedUnit(playerCaster))
            {
                if (IsGroupNpcBotOf(playerCaster, selected))
                {
                    if (Creature* bot = selected->ToCreature())
                    {
                        SafeMoveOneBotTo(bot, finalPos);
                        return;
                    }
                }
            }

            MoveGroupBotsFilteredTo(playerCaster, finalPos, IsTankBot);
        }

        void Register() override
        {
            OnEffectLaunch += SpellEffectFn(script_impl::HandleLaunch, EFFECT_0, SPELL_EFFECT_ANY);
            // Removed OnEffectHit to avoid double dispatch
        }
    };

    SpellScript* GetSpellScript() const override { return new script_impl(); }
};

void AddSC_spell_npc_bot_smoke_flare_variants()
{
    new spell_npc_bot_smoke_flare_ranged();
    new spell_npc_bot_smoke_flare_melee();
    new spell_npc_bot_smoke_flare_tank();
}
