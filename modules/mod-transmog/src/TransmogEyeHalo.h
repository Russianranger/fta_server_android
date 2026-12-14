#ifndef TRANSMOG_EYE_HALO_H
#define TRANSMOG_EYE_HALO_H

#include "Define.h"
#include "EyeHaloPolicy.h"

class Player;

namespace TransmogEyeHalo
{
void Load(Player* player);
uint8 GetTheme(uint32 ownerId);
void Forget(uint32 ownerId);
bool SetTheme(Player* player, uint32 theme);
void QueueSync(uint32 ownerId);
void Sync(Player* player, uint8 race, uint8 gender, bool humanoid, uint32 diff = 0);
}

#endif
