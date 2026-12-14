/*
 * Dress NPC module for AzerothCore.
 */

#include "DressNPCMgr.h"

#include "Config.h"
#include "CreatureData.h"
#include "DBCStores.h"
#include "DatabaseEnv.h"
#include "Log.h"
#include "ObjectGuid.h"
#include "Opcodes.h"
#include "SharedDefines.h"
#include "Unit.h"
#include "WorldPacket.h"
#include "WorldSession.h"
#include "QueryResult.h"

namespace DressNPC
{
    namespace
    {
        char constexpr TableName[] = "mod_dress_npc_outfit";
    }

    DressNPCMgr* DressNPCMgr::instance()
    {
        static DressNPCMgr instance;
        return &instance;
    }

    void DressNPCMgr::Clear()
    {
        _outfits.clear();
    }

    void DressNPCMgr::LoadConfig()
    {
        _replaceCreatureModels = sConfigMgr->GetOption<bool>("DressNPC.ReplaceCreatureModels", true);
        _debug = sConfigMgr->GetOption<bool>("DressNPC.Debug", false);
    }

    Outfit const* DressNPCMgr::GetOutfit(uint32 entry) const
    {
        auto itr = _outfits.find(entry);
        return itr != _outfits.end() ? &itr->second : nullptr;
    }

    bool DressNPCMgr::ApplyTemplateData(CreatureTemplate* creatureTemplate, Outfit const& outfit) const
    {
        if (!creatureTemplate)
            return false;

        creatureTemplate->unit_flags2 |= UNIT_FLAG2_MIRROR_IMAGE;

        if (_replaceCreatureModels)
        {
            // Explicit player-model entries may carry an authored NPC size. Preserve that size;
            // scales for a different baked model cannot safely be reused for the player model.
            float displayScale = 1.0f;
            if (creatureTemplate->Models.size() == 1 &&
                creatureTemplate->Models.front().CreatureDisplayID == outfit.ModelDisplayId)
                displayScale = creatureTemplate->Models.front().DisplayScale;
            creatureTemplate->Models.clear();
            creatureTemplate->Models.emplace_back(outfit.ModelDisplayId, displayScale, 1.0f);
        }

        // unit_flags2 and Models are both client-query-visible template data.
        creatureTemplate->InitializeQueryData();
        return true;
    }

    void DressNPCMgr::LoadFromDB(std::vector<CreatureTemplate*> const& creatureTemplates)
    {
        Clear();

        LoadConfig();

        uint32 oldMSTime = getMSTime();

        QueryResult result = WorldDatabase.Query(
            "SELECT entry, race, gender, skin, face, hair, haircolor, facialhair, "
            "head, shoulders, body, chest, waist, legs, feet, wrists, hands, back, tabard "
            "FROM mod_dress_npc_outfit");

        if (!result)
        {
            LOG_INFO("server.loading", "[DressNPC] Loaded 0 dressed NPC outfits. Table `{}` is empty or unavailable.", TableName);
            return;
        }

        uint32 loaded = 0;
        uint32 skipped = 0;

        do
        {
            Field* fields = result->Fetch();
            uint32 index = 0;

            Outfit outfit;
            outfit.Entry = fields[index++].Get<uint32>();

            CreatureTemplate* creatureTemplate = nullptr;
            if (outfit.Entry < creatureTemplates.size())
                creatureTemplate = creatureTemplates[outfit.Entry];

            if (!creatureTemplate)
            {
                LOG_ERROR("server.loading", "[DressNPC] Entry {} exists in `{}` but not in creature_template. Skipping.", outfit.Entry, TableName);
                ++skipped;
                continue;
            }

            outfit.Race = fields[index++].Get<uint8>();
            ChrRacesEntry const* raceEntry = sChrRacesStore.LookupEntry(outfit.Race);
            if (!raceEntry)
            {
                LOG_ERROR("server.loading", "[DressNPC] Entry {} has invalid race {}. Skipping.", outfit.Entry, uint32(outfit.Race));
                ++skipped;
                continue;
            }

            outfit.Gender = fields[index++].Get<uint8>();
            switch (outfit.Gender)
            {
                case GENDER_MALE:
                    outfit.ModelDisplayId = raceEntry->model_m;
                    break;
                case GENDER_FEMALE:
                    outfit.ModelDisplayId = raceEntry->model_f;
                    break;
                default:
                    LOG_ERROR("server.loading", "[DressNPC] Entry {} has invalid gender {}. Use 0 male or 1 female. Skipping.", outfit.Entry, uint32(outfit.Gender));
                    ++skipped;
                    continue;
            }

            if (!outfit.ModelDisplayId)
            {
                LOG_ERROR("server.loading", "[DressNPC] Entry {} resolved to display id 0 for race {} gender {}. Skipping.", outfit.Entry, uint32(outfit.Race), uint32(outfit.Gender));
                ++skipped;
                continue;
            }

            outfit.Skin = fields[index++].Get<uint8>();
            outfit.Face = fields[index++].Get<uint8>();
            outfit.Hair = fields[index++].Get<uint8>();
            outfit.HairColor = fields[index++].Get<uint8>();
            outfit.FacialHair = fields[index++].Get<uint8>();

            for (uint8 slot = 0; slot < MaxVisibleSlots; ++slot)
                outfit.VisibleDisplays[slot] = fields[index++].Get<uint32>();

            if (!ApplyTemplateData(creatureTemplate, outfit))
            {
                ++skipped;
                continue;
            }

            _outfits[outfit.Entry] = outfit;
            ++loaded;

            if (_debug)
            {
                LOG_INFO("server.loading", "[DressNPC] Loaded outfit for entry {}: race {}, gender {}, model {}.",
                    outfit.Entry, uint32(outfit.Race), uint32(outfit.Gender), outfit.ModelDisplayId);
            }
        } while (result->NextRow());

        if (skipped)
        {
            LOG_INFO("server.loading", "[DressNPC] Loaded {} dressed NPC outfit{} in {} ms ({} skipped).",
                loaded, loaded == 1 ? "" : "s", GetMSTimeDiffToNow(oldMSTime), skipped);
        }
        else
        {
            LOG_INFO("server.loading", "[DressNPC] Loaded {} dressed NPC outfit{} in {} ms.",
                loaded, loaded == 1 ? "" : "s", GetMSTimeDiffToNow(oldMSTime));
        }
    }

    bool DressNPCMgr::SendMirrorImageData(WorldSession* session, Unit* unit, ObjectGuid const& guid) const
    {
        if (!session || !unit || !unit->IsCreature())
            return false;

        Outfit const* outfit = GetOutfit(unit->GetEntry());
        if (!outfit)
            return false;

        WorldPacket data(SMSG_MIRRORIMAGE_DATA, 68);
        data << guid;
        data << uint32(outfit->ModelDisplayId);
        data << uint8(outfit->Race);
        data << uint8(outfit->Gender);
        data << uint8(unit->getClass());
        data << uint8(outfit->Skin);
        data << uint8(outfit->Face);
        data << uint8(outfit->Hair);
        data << uint8(outfit->HairColor);
        data << uint8(outfit->FacialHair);
        data << uint32(0); // Guild id. NPCs do not have one.

        for (uint8 slot = 0; slot < MaxVisibleSlots; ++slot)
            data << uint32(outfit->VisibleDisplays[slot]);

        session->SendPacket(&data);

        if (_debug)
            LOG_INFO("network", "[DressNPC] Sent mirror-image outfit for entry {} guid {}.", unit->GetEntry(), guid.ToString());

        return true;
    }
}
