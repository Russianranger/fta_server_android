/* AzerothCore custom Death Knight mechanics. GPL-2.0-or-later. */
#ifndef AC_DEATH_KNIGHT_CUSTOM_H
#define AC_DEATH_KNIGHT_CUSTOM_H

#include "Define.h"
#include "Unit.h"

namespace DeathKnightCustom
{
    constexpr uint32 SPELL_WRAITH_WALK = 979600;
    constexpr uint32 SPELL_GOREFIENDS_GRASP = 979610;
    constexpr uint32 SPELL_GRAVEHOOK = 979613;
    constexpr uint32 SPELL_RUNIC_SURGE = 979616;
    constexpr uint32 SPELL_RUNIC_SURGE_COOLDOWN = 979617;
    constexpr uint32 SPELL_SCOURGE_CLEAVE_PHYSICAL = 979618;
    constexpr uint32 SPELL_SCOURGE_CLEAVE_SHADOW = 979619;

    constexpr uint32 SPELL_FREEZING_TRAP_EFFECT = 3355;
    constexpr uint32 SPELL_FREEZING_ARROW_EFFECT = 60210;
    constexpr uint32 SPELL_REPENTANCE = 20066;

    inline bool HasProtectedGraspControl(Unit const* target)
    {
        // Polymorph's mechanic includes all animal variants and Hex. Ordinary roots remain eligible.
        return target && (target->HasAuraWithMechanic(1u << MECHANIC_POLYMORPH) ||
            target->GetAuraOfRankedSpell(SPELL_FREEZING_TRAP_EFFECT) ||
            target->HasAura(SPELL_FREEZING_ARROW_EFFECT) || target->HasAura(SPELL_REPENTANCE));
    }
}

#endif
