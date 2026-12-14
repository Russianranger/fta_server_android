/*
 * Dress NPC module for AzerothCore.
 *
 * Keeps creature dress-up data outside ObjectMgr and answers mirror-image
 * appearance requests through a tiny GlobalScript hook.
 */

#ifndef MOD_DRESS_NPC_MGR_H
#define MOD_DRESS_NPC_MGR_H

#include "Common.h"
#include <array>
#include <unordered_map>
#include <vector>

struct CreatureTemplate;
class WorldSession;
class Unit;
class ObjectGuid;

namespace DressNPC
{
    constexpr uint8 MaxVisibleSlots = 11;

    struct Outfit
    {
        uint32 Entry = 0;
        uint8 Race = 1;
        uint8 Gender = 0;
        uint8 Skin = 0;
        uint8 Face = 0;
        uint8 Hair = 0;
        uint8 HairColor = 0;
        uint8 FacialHair = 0;
        uint32 ModelDisplayId = 0;
        std::array<uint32, MaxVisibleSlots> VisibleDisplays = { };
    };

    class DressNPCMgr
    {
    public:
        static DressNPCMgr* instance();

        void LoadFromDB(std::vector<CreatureTemplate*> const& creatureTemplates);
        Outfit const* GetOutfit(uint32 entry) const;
        bool SendMirrorImageData(WorldSession* session, Unit* unit, ObjectGuid const& guid) const;

        uint32 GetLoadedCount() const { return static_cast<uint32>(_outfits.size()); }

    private:
        DressNPCMgr() = default;

        void Clear();
        void LoadConfig();
        bool ApplyTemplateData(CreatureTemplate* creatureTemplate, Outfit const& outfit) const;

        bool _replaceCreatureModels = true;
        bool _debug = false;
        std::unordered_map<uint32, Outfit> _outfits;
    };
}

#define sDressNPCMgr DressNPC::DressNPCMgr::instance()

#endif // MOD_DRESS_NPC_MGR_H
