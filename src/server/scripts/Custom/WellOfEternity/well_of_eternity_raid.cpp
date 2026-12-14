#include "well_of_eternity_raid.h"
#include "botmgr.h"
#include "Creature.h"
#include "InstanceScript.h"
#include "Map.h"
#include "ObjectAccessor.h"
#include "Player.h"
#include "SpellMgr.h"

#include <cmath>
#include <unordered_set>

namespace FTAWell
{
    std::vector<Unit*> GetRaidTargets(Creature* source, float range)
    {
        std::vector<Unit*> result;
        if (!source || !source->IsInWorld() || source->GetMapId() != MAP_ID)
            return result;

        std::unordered_set<ObjectGuid> seen;
        auto append = [&](Unit* target)
        {
            if (target && target->IsAlive() && target->IsInWorld() && target->GetMap() == source->GetMap()
                && source->InSamePhase(target) && source->IsWithinDistInMap(target, range)
                && seen.insert(target->GetGUID()).second)
                result.push_back(target);
        };

        for (auto const& reference : source->GetMap()->GetPlayers())
        {
            Player* player = reference.GetSource();
            if (!player || player->IsGameMaster())
                continue;

            append(player);
            if (player->HaveBot())
                for (auto const& [guid, bot] : *player->GetBotMgr()->GetBotMap())
                    append(bot);
        }

        return result;
    }

    Creature* GetActor(Creature const& source, uint32 entry)
    {
        if (InstanceScript* instance = source.GetInstanceScript())
            return ObjectAccessor::GetCreature(source, instance->GetGuidData(entry));
        return nullptr;
    }

    bool HasLivingPlayer(Creature const& source, float range)
    {
        for (auto const& reference : source.GetMap()->GetPlayers())
            if (Player const* player = reference.GetSource())
                if (player->IsAlive() && !player->IsGameMaster() && source.InSamePhase(player)
                    && source.IsWithinDistInMap(player, range))
                    return true;
        return false;
    }

    void WarnHazard(Creature& source, EncounterTelegraph::Collection& warnings, Position const& position,
        EncounterTelegraph::Geometry geometry, EncounterTelegraph::Theme theme, float extent, uint32 durationMs)
    {
        warnings.Spawn(source, position, geometry, EncounterTelegraph::Purpose::Danger, theme, extent, durationMs);
    }

    void HitHazard(Creature& source, Position const& position, EncounterTelegraph::Geometry geometry,
        EncounterTelegraph::Theme theme, float extent, uint32 spellId, int32 damage)
    {
        auto const* definition = EncounterTelegraph::GetDefinition(geometry, EncounterTelegraph::Purpose::Danger,
            theme);
        if (!definition || damage <= 0 || !sSpellMgr->GetSpellInfo(spellId))
            return;

        for (Unit* target : GetRaidTargets(&source, 200.0f))
            if (std::abs(target->GetPositionZ() - position.GetPositionZ()) <= 5.0f
                && EncounterTelegraph::ContainsPoint2D(position, *target, *definition, extent)
                && source.IsWithinLOSInMap(target))
                source.CastCustomSpell(spellId, SPELLVALUE_BASE_POINT0, damage, target, true);
    }

    void HitFrontal(Creature& source, float extent, uint32 spellId, int32 damage)
    {
        Unit* victim = source.GetVictim();
        if (!source.IsInWorld() || source.GetMapId() != MAP_ID || !source.IsAlive() || !victim ||
            !victim->IsInWorld() || !victim->IsAlive() || victim->FindMap() != source.FindMap() ||
            !source.InSamePhase(victim) || !std::isfinite(extent) || extent <= 0.0f || damage <= 0 ||
            !sSpellMgr->GetSpellInfo(spellId))
            return;

        Position origin = source.GetPosition();
        origin.SetOrientation(source.GetAngle(victim));
        source.SetOrientation(origin.GetOrientation());
        source.SetFacingTo(origin.GetOrientation());
        // Installed kits represent a six-yard trash shockwave and a roughly twenty-yard boss wave.
        // The boss visual approximates the existing eighteen/twenty-two-yard damage cones.
        source.SendPlaySpellVisual(extent <= 6.0f ? SPELL_VISUAL_KIT_FTA_FEL_TRASH_SHOCKWAVE
            : SPELL_VISUAL_KIT_FTA_FEL_BOSS_SHOCKWAVE);
        HitHazard(source, origin, EncounterTelegraph::Geometry::Cone, EncounterTelegraph::Theme::Fel,
            extent, spellId, damage);
    }

    void CastRaidDamage(Creature& source, uint32 spellId, int32 damage, float range)
    {
        if (damage <= 0 || !sSpellMgr->GetSpellInfo(spellId))
            return;

        for (Unit* target : GetRaidTargets(&source, range))
            if (source.IsWithinLOSInMap(target))
                source.CastCustomSpell(spellId, SPELLVALUE_BASE_POINT0, damage, target, true);
    }

    void HealRaid(Creature& source, Position const& position, float radius, int32 amount)
    {
        if (amount <= 0 || !sSpellMgr->GetSpellInfo(SPELL_LUNAR_HEAL))
            return;

        for (Unit* target : GetRaidTargets(&source, 200.0f))
            if (target->GetExactDist2d(position.GetPositionX(), position.GetPositionY()) <= radius
                && std::abs(target->GetPositionZ() - position.GetPositionZ()) <= 5.0f)
                target->CastCustomSpell(SPELL_LUNAR_HEAL, SPELLVALUE_BASE_POINT0, amount, target, true);
    }

    ObjectGuid SpawnRaidPowerUp(Creature& source, PowerUps::Type type, Position const& position)
    {
        PowerUps::SpawnOptions options;
        options.MinLevel = 70;
        options.LifetimeMs = 30000;
        options.AuraDurationMs = 15000;
        options.PhaseMask = source.GetPhaseMask();
        return PowerUps::SpawnPowerUp(source, position, type, options);
    }
}
