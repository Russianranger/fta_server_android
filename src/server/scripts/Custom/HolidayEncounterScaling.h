#ifndef HOLIDAY_ENCOUNTER_SCALING_H
#define HOLIDAY_ENCOUNTER_SCALING_H

#include "Define.h"

class Creature;
class Player;
class WorldObject;

namespace HolidayEncounter
{
    // These encounters own their scaling even inside an otherwise scaled dungeon.
    bool IsManagedEntry(uint32 entry);
    uint8 SelectBracket(Player* starter, WorldObject const* source, uint8 minimum = 60);
    uint16 LootMode(uint8 bracket);
    void Apply(Creature* creature, uint8 bracket);
    uint8 GetBracket(Creature const* creature);
}

#endif
