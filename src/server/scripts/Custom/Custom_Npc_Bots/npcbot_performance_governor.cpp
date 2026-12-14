// SPDX-License-Identifier: AGPL-3.0-or-later
//
// NPCBot Performance Governor
//
// Purpose:
//   Dynamically adjusts the existing NPCBot base update delay when the world loop
//   is under load. This uses the NPCBot system's existing bot_ai::Wait() path,
//   which already adds BotMgr::GetBaseUpdateDelay() to bot AI wait timers.
//
// Required small core addition:
//   botmgr.h:
//      static void SetBaseUpdateDelay(uint32 delay);
//
//   botmgr.cpp:
//      void BotMgr::SetBaseUpdateDelay(uint32 delay)
//      {
//          _npcBotUpdateDelayBase = delay;
//      }
//
// Build:
//   1. Place this file in:
//        src/server/scripts/Custom/npcbot_performance_governor.cpp
//
//   2. Register AddSC_npcbot_performance_governor() in your custom script loader.
//
//   3. Rebuild worldserver.

#include "ScriptMgr.h"
#include "Config.h"
#include "Log.h"
#include "botmgr.h"
#include "botconfig.h"
#include <algorithm>
#include <cstdint>

void AddSC_npcbot_performance_governor()
{
//    new npcbot_performance_governor_worldscript();
}
