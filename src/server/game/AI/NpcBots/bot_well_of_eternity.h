#ifndef NPCBOT_WELL_OF_ETERNITY_H
#define NPCBOT_WELL_OF_ETERNITY_H

#include "bot_ai.h"
#include "bot_GridNotifiers.h"
#include "CellImpl.h"
#include "Creature.h"
#include "CreatureAI.h"
#include "GridNotifiersImpl.h"

#include <algorithm>
#include <cmath>
#include <limits>
#include <list>

// This core-only adapter deliberately does not depend on linked custom-script functions.
// IDs mirror Custom/WellOfEternity/well_of_eternity_raid.h and the telegraph display library.
namespace WellOfEternityBot
{
    constexpr uint32 MapId = 939;
    constexpr uint32 DarkPortalMapId = 901;
    constexpr uint32 DarkPortalVanguardMapId = 902;
    constexpr uint32 BossAttackableData = 1000;
    constexpr uint32 CourtyardHeldData = 1002;
    constexpr uint32 PerotharnHideData = 1101;
    constexpr uint32 ShadowcloakSpell = 939107;
    constexpr uint32 TelegraphEntry = 972800;
    constexpr float ScanRange = 120.0f;
    constexpr float HeightTolerance = 5.0f;
    constexpr float Clearance = 1.5f;
    constexpr float MarchingDemonRadius = 2.6f;
    constexpr float MarchingDemonLookAhead = 6.0f;
    constexpr float GuardianRadius = 8.0f;
    constexpr float HuntingEyeRadius = 4.0f;
    constexpr float Pi = 3.14159265358979323846f;

    enum Entries : uint32
    {
        Perotharn = 939001,
        Azshara = 939002,
        Mannoroth = 939003,
        Varothen = 939004,
        HuntingEye = 939020,
        FireMagus = 939021,
        FrostMagus = 939022,
        ArcaneMagus = 939023,
        RoyalFocus = 939024,
        FinaleDemon = 939026,
        MarchingDemon = 939033,
        CourtyardGuardian = 939034,
        ServantHand = 939035
    };

    enum class WarningShape : uint8
    {
        None,
        Circle,
        Line,
        Cone
    };

    inline WarningShape GetWarningShape(uint32 display)
    {
        switch (display)
        {
            case 972800: case 972801: case 972802: case 972803: case 972804: case 972830: case 972836:
                return WarningShape::Circle;
            case 972807: case 972814: case 972818: case 972822: case 972825: case 972831: case 972837:
                return WarningShape::Line;
            case 972808: case 972809: case 972810: case 972819: case 972826: case 972832: case 972838:
                return WarningShape::Cone;
            default:
                return WarningShape::None;
        }
    }

    inline void AddDisc(AoeSpotsVec& spots, Position const& origin, float forward, float side, float radius)
    {
        float const cosine = std::cos(origin.GetOrientation());
        float const sine = std::sin(origin.GetOrientation());
        Position point = origin;
        point.m_positionX += forward * cosine - side * sine;
        point.m_positionY += forward * sine + side * cosine;
        spots.emplace_back(point, radius + Clearance);
    }

    inline void AddWarningCoverage(AoeSpotsVec& spots, Position const& origin, WarningShape shape, float scale)
    {
        if (!std::isfinite(scale) || scale <= 0.0f)
            return;

        float const baseExtent = shape == WarningShape::Circle ? 5.0f :
            shape == WarningShape::Line ? 20.0f : 10.0f;
        float const extent = baseExtent * scale;
        if (shape == WarningShape::None || extent < 0.5f || extent > 100.0f)
            return;

        if (shape == WarningShape::Circle)
        {
            AddDisc(spots, origin, 0.0f, 0.0f, extent);
            return;
        }

        if (shape == WarningShape::Line)
        {
            // Cover each slice of the scaled 4 x 20 rectangle with its circumscribed circle.
            // This also covers both end corners; a single large circle would erase nearby safe lanes.
            uint32 const slices = std::max(1u, static_cast<uint32>(std::ceil(extent / 3.0f)));
            float const step = extent / slices;
            float const halfWidth = 2.0f * scale;
            float const radius = std::sqrt(halfWidth * halfWidth + step * step * 0.25f);
            for (uint32 i = 0; i < slices; ++i)
                AddDisc(spots, origin, (i + 0.5f) * step, 0.0f, radius);
            return;
        }

        // The visual cone is a circular sector of 60 degrees. Polar cells are bounded by their
        // farthest corner from the cell center, conservatively covering every point in the sector.
        // Eight radial bands bound the work even for the library's largest supported warning.
        constexpr uint32 bands = 8;
        constexpr float angle = Pi / 3.0f;
        float const step = extent / bands;
        for (uint32 band = 0; band < bands; ++band)
        {
            float const inner = step * band;
            float const outer = step * (band + 1);
            float const middle = (inner + outer) * 0.5f;
            uint32 const slices = std::max(1u, static_cast<uint32>(std::ceil(angle * middle / step)));
            float const sliceAngle = angle / slices;
            float const cosine = std::cos(sliceAngle * 0.5f);
            float const innerDistance = inner * inner + middle * middle - 2.0f * inner * middle * cosine;
            float const outerDistance = outer * outer + middle * middle - 2.0f * outer * middle * cosine;
            float const radius = std::sqrt(std::max(innerDistance, outerDistance));
            for (uint32 slice = 0; slice < slices; ++slice)
            {
                float const direction = -angle * 0.5f + (slice + 0.5f) * sliceAngle;
                AddDisc(spots, origin, middle * std::cos(direction), middle * std::sin(direction), radius);
            }
        }
    }

    inline bool IsHideActive(Unit const* unit)
    {
        if (!unit || !unit->IsInWorld() || !unit->FindMap() || unit->GetMapId() != MapId)
            return false;

        Creature* boss = unit->FindNearestCreature(Perotharn, ScanRange, true);
        return boss && boss->FindMap() == unit->FindMap() && unit->InSamePhase(boss) &&
            boss->IsAIEnabled && boss->AI()->GetData(PerotharnHideData);
    }

    inline void AddAvoidanceSpots(Unit const* unit, AoeSpotsVec& spots)
    {
        if (!unit || !unit->IsInWorld() || !unit->FindMap() ||
            (unit->GetMapId() != MapId && unit->GetMapId() != DarkPortalMapId &&
                unit->GetMapId() != DarkPortalVanguardMapId))
            return;

        std::list<Creature*> helpers;
        Bcore::AllCreaturesOfEntryInRange check(unit, TelegraphEntry, ScanRange);
        Bcore::CreatureListSearcher<Bcore::AllCreaturesOfEntryInRange> searcher(unit, helpers, check);
        Cell::VisitObjects(unit, searcher, ScanRange);
        for (Creature const* helper : helpers)
        {
            if (!helper || !helper->IsInWorld() || !helper->IsAlive() || !helper->IsSummon() ||
                !unit->InSamePhase(helper) ||
                std::abs(unit->GetPositionZ() - helper->GetPositionZ()) > HeightTolerance)
                continue;

            AddWarningCoverage(spots, *helper, GetWarningShape(helper->GetDisplayId()), helper->GetObjectScale());
        }

        // Reuse danger avoidance only. Dark Portal's soak objectives deliberately require a human.
        if (unit->GetMapId() == DarkPortalMapId || unit->GetMapId() == DarkPortalVanguardMapId)
            return;

        bool const hiding = IsHideActive(unit);
        auto isCourtyardHazard = [hiding](Creature const* creature)
        {
            return creature && (creature->GetEntry() == MarchingDemon ||
                creature->GetEntry() == CourtyardGuardian ||
                (hiding && creature->GetEntry() == HuntingEye));
        };
        std::list<Creature*> hazards;
        Bcore::CreatureListSearcher<decltype(isCourtyardHazard)> hazardSearcher(unit, hazards, isCourtyardHazard);
        Cell::VisitObjects(unit, hazardSearcher, ScanRange);
        for (Creature const* hazard : hazards)
        {
            if (!hazard->IsInWorld() || !hazard->IsAlive() || hazard->FindMap() != unit->FindMap() ||
                !hazard->IsVisible() || !unit->InSamePhase(hazard) ||
                std::abs(unit->GetPositionZ() - hazard->GetPositionZ()) > HeightTolerance ||
                (hazard->IsAIEnabled && hazard->AI()->GetData(CourtyardHeldData)))
                continue;

            if (hazard->GetEntry() == MarchingDemon)
            {
                // Include the next stride, since the traffic keeps advancing between avoidance scans.
                AddDisc(spots, *hazard, 0.0f, 0.0f, MarchingDemonRadius);
                AddDisc(spots, *hazard, MarchingDemonLookAhead * 0.5f, 0.0f, MarchingDemonRadius);
                AddDisc(spots, *hazard, MarchingDemonLookAhead, 0.0f, MarchingDemonRadius);
            }
            else if (hazard->GetEntry() == HuntingEye)
                AddDisc(spots, *hazard, 0.0f, 0.0f, HuntingEyeRadius);
            else if (!unit->HasAura(ShadowcloakSpell))
                AddDisc(spots, *hazard, 0.0f, 0.0f, GuardianRadius);
        }
    }

    inline uint32 GetPriority(uint32 entry)
    {
        switch (entry)
        {
            case RoyalFocus: case ServantHand: return 0;
            case Varothen: return 2;
            case FireMagus: case FrostMagus: case ArcaneMagus: return 3;
            case FinaleDemon: return 4;
            case Perotharn: case Azshara: case Mannoroth: return 5;
            default: return 6;
        }
    }

    inline bool IsProtectedBoss(Creature const* target)
    {
        return target && (target->GetEntry() == Azshara ||
            ((target->GetEntry() == Perotharn || target->GetEntry() == Mannoroth) &&
                target->IsAIEnabled && !target->AI()->GetData(BossAttackableData)));
    }

    inline bool IsAttackable(bot_ai const* ai, Creature* bot, Creature* target, int8 byspell)
    {
        return target && target->IsInWorld() && target->IsAlive() && target->IsInCombat() &&
            target->GetMap() == bot->GetMap() && bot->InSamePhase(target) &&
            !target->IsImmuneToAll() && !IsProtectedBoss(target) &&
            !target->HasUnitFlag(UNIT_FLAG_NON_ATTACKABLE | UNIT_FLAG_NOT_SELECTABLE) &&
            target->IsVisible() && target->isTargetableForAttack(false) &&
            bot->IsWithinDistInMap(target, ScanRange) &&
            std::abs(bot->GetPositionZ() - target->GetPositionZ()) <= 12.0f &&
            bot->IsWithinLOSInMap(target) && bot->IsValidAttackTarget(target) && ai->CanBotAttack(target, byspell);
    }

    // Returning true with no target deliberately waits out a protected boss phase. Returning false
    // retains the ordinary targeting flow, including explicit player orders and encounter tank assignments.
    inline bool SelectPriorityTarget(bot_ai const* ai, Creature* bot, Unit* current, int8 byspell,
        Creature*& selected, bool& reset)
    {
        selected = nullptr;
        if (!ai || !bot || !bot->IsInWorld() || bot->GetMapId() != MapId || bot->IsFreeBot() ||
            ai->HasBotCommandState(BOT_COMMAND_FULLSTOP | BOT_COMMAND_INACTION | BOT_COMMAND_ISSUED_ORDER |
                BOT_COMMAND_FOLLOW | BOT_COMMAND_STAY))
            return false;

        Creature* currentCreature = current ? current->ToCreature() : nullptr;
        if (bot->HasAura(ShadowcloakSpell) && currentCreature &&
            (currentCreature->GetEntry() == MarchingDemon || currentCreature->GetEntry() == CourtyardGuardian) &&
            !ai->IsPointedAnyAttackTarget(currentCreature))
        {
            // The cloak is a passage mechanic. Do not turn incidental traffic into an autonomous pull.
            reset = true;
            return true;
        }

        if (!bot->IsInCombat() ||
            (ai->HasRole(BOT_ROLE_HEAL) && !ai->HasRole(BOT_ROLE_DPS | BOT_ROLE_TANK | BOT_ROLE_TANK_OFF)))
            return false;

        bool const currentAttackable = IsAttackable(ai, bot, currentCreature, byspell);
        if (currentAttackable && ai->IsPointedAnyAttackTarget(currentCreature))
            return false;

        bool const tank = ai->IsTank() || ai->IsOffTank() || ai->HasRole(BOT_ROLE_TANK | BOT_ROLE_TANK_OFF);
        if (tank && currentAttackable && currentCreature->GetVictim() == bot &&
            currentCreature->GetEntry() != RoyalFocus && currentCreature->GetEntry() != HuntingEye)
            return false;

        auto relevant = [](Creature const* creature)
        {
            return creature && GetPriority(creature->GetEntry()) < 6;
        };
        std::list<Creature*> candidates;
        Bcore::CreatureListSearcher<decltype(relevant)> searcher(bot, candidates, relevant);
        Cell::VisitObjects(bot, searcher, ScanRange);
        uint32 bestPriority = 6;
        float bestDistance = std::numeric_limits<float>::max();
        for (Creature* target : candidates)
        {
            if (!IsAttackable(ai, bot, target, byspell))
                continue;

            uint32 const priority = GetPriority(target->GetEntry());
            float const distance = bot->GetExactDist2d(target);
            if (priority < bestPriority || (priority == bestPriority && distance < bestDistance))
            {
                selected = target;
                bestPriority = priority;
                bestDistance = distance;
            }
        }

        if (!selected && !IsProtectedBoss(currentCreature))
            return false;

        if (current != selected)
            reset = true;
        return true;
    }
}

#endif
