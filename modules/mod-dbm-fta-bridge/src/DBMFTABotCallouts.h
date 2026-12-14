#ifndef DBM_FTA_BOT_CALLOUTS_H
#define DBM_FTA_BOT_CALLOUTS_H

#include "Define.h"

#include <string>

class Creature;
class Unit;

namespace DBMFTABotCallouts
{
    void LoadConfig();
    bool IsEnabled();
    bool IsDebugEnabled();
    bool GetUseSay();
    bool GetUseYell();
    bool GetSendAddonMirror();
    uint32 GetCooldownMs();
    uint32 GetMaxPerBotPerMinute();
    uint32 GetMaxPerEncounterPerMinute();

    bool IsNPCBot(Unit* unit);
    Creature* AsNPCBotCreature(Unit* unit);

    void AnnounceDebuffOnMe(Creature* bot, uint32 spellId, std::string const& mechanicName, uint32 cooldownMs = 5000);
    void AnnounceDispelMe(Creature* bot, uint32 spellId, std::string const& mechanicName, uint32 cooldownMs = 5000);
    void AnnounceFixateOnMe(Creature* bot, Unit* source, uint32 spellId, std::string const& mechanicName, uint32 cooldownMs = 5000);
    void AnnounceStackOnMe(Creature* bot, uint32 spellId, std::string const& mechanicName, uint32 cooldownMs = 5000);
    void AnnounceMoveAwayFromMe(Creature* bot, uint32 spellId, std::string const& mechanicName, uint32 cooldownMs = 5000);
    void AnnounceBombOnMe(Creature* bot, uint32 spellId, std::string const& mechanicName, uint32 cooldownMs = 5000);
    void AnnounceCustom(Creature* bot, uint32 spellId, std::string const& message, uint32 cooldownMs = 5000);

    void AnnounceDebuffOnMeForModule(Creature* bot, uint32 spellId, char const* moduleFolder, char const* moduleId, std::string const& mechanicName, uint32 cooldownMs = 5000);
    void AnnounceMoveAwayFromMeForModule(Creature* bot, uint32 spellId, char const* moduleFolder, char const* moduleId, std::string const& mechanicName, uint32 cooldownMs = 5000);
    void AnnounceCustomForModule(Creature* bot, uint32 spellId, char const* moduleFolder, char const* moduleId, std::string const& message, uint32 cooldownMs = 5000);
}

#endif // DBM_FTA_BOT_CALLOUTS_H
