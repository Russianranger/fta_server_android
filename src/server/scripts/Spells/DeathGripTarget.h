/* AzerothCore custom Death Knight utilities. GPL-2.0-or-later. */
#ifndef DEATH_GRIP_TARGET_H
#define DEATH_GRIP_TARGET_H

#include "Creature.h"

namespace DeathGrip
{
// Keep the existing Faction Champion exception shared by single and area grips.
inline bool IsBossImmune(Unit const* target)
{
    Creature const* creature = target->ToCreature();
    if (!creature || (!creature->isWorldBoss() && !creature->IsDungeonBoss()))
        return false;

    switch (creature->GetEntry())
    {
        case 34461: case 34460: case 34469: case 34467: case 34468: case 34465: case 34471:
        case 34466: case 34473: case 34472: case 34470: case 34463: case 34474: case 34475:
        case 34458: case 34451: case 34459: case 34448: case 34449: case 34456: case 34447:
        case 34445: case 34441: case 34454: case 34444: case 34455: case 34450: case 34453:
            return false;
        default:
            return true;
    }
}
}
#endif
