/*
 * Dress NPC module for AzerothCore.
 */

#include "DressNPCMgr.h"

#include "DatabaseScript.h"
#include "GlobalScript.h"
#include "ObjectGuid.h"
#include "Unit.h"
#include "WorldSession.h"

class dress_npc_database_script : public DatabaseScript
{
public:
    dress_npc_database_script() : DatabaseScript("dress_npc_database_script", { DATABASEHOOK_ON_AFTER_DATABASE_LOAD_CREATURETEMPLATES }) { }

    void OnAfterDatabaseLoadCreatureTemplates(std::vector<CreatureTemplate*> creatureTemplates) override
    {
        sDressNPCMgr->LoadFromDB(creatureTemplates);
    }
};

class dress_npc_global_script : public GlobalScript
{
public:
    dress_npc_global_script() : GlobalScript("dress_npc_global_script", { GLOBALHOOK_ON_BEFORE_MIRRORIMAGE_DATA_REQUEST }) { }

    bool OnBeforeMirrorImageDataRequest(WorldSession* session, Unit* unit, ObjectGuid const& guid) override
    {
        return sDressNPCMgr->SendMirrorImageData(session, unit, guid);
    }
};

void AddDressNPCScripts()
{
    new dress_npc_database_script();
    new dress_npc_global_script();
}
