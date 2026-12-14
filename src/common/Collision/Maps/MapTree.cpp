/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation; either version 2 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful, but WITHOUT
 * ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
 * FITNESS FOR A PARTICULAR PURPOSE. See the GNU General Public License for
 * more details.
 *
 * You should have received a copy of the GNU General Public License along
 * with this program. If not, see <http://www.gnu.org/licenses/>.
 */

#include "MapTree.h"
#include "Errors.h"
#include "Log.h"
#include "Metric.h"
#include "ModelInstance.h"
#include "VMapDefinitions.h"
#include "VMapMgr2.h"
#include "WorldModelStore.h"
#include <algorithm>
#include <cerrno>
#include <iomanip>
#include <limits>
#include <new>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

using G3D::Vector3;

namespace VMAP
{
    namespace
    {
        bool GetRemainingBytes(FILE* file, uint64& remaining)
        {
            long const position = ftell(file);
            if (position < 0 || fseek(file, 0, SEEK_END) != 0)
                return false;

            long const end = ftell(file);
            if (end < position || fseek(file, position, SEEK_SET) != 0)
                return false;

            remaining = uint64(end - position);
            return true;
        }

        bool IsFiniteVector(Vector3 const& value)
        {
            return std::isfinite(value.x) && std::isfinite(value.y) && std::isfinite(value.z);
        }

        bool IsValidSpawn(ModelSpawn const& spawn)
        {
            if (!IsValidVMapModelName(spawn.name) || !IsFiniteVector(spawn.iPos) ||
                !IsFiniteVector(spawn.iRot) || !std::isfinite(spawn.iScale) || spawn.iScale <= 0.0f)
                return false;

            if (!(spawn.flags & MOD_HAS_BOUND))
                return true;

            Vector3 const& low = spawn.iBound.low();
            Vector3 const& high = spawn.iBound.high();
            return IsFiniteVector(low) && IsFiniteVector(high) &&
                low.x <= high.x && low.y <= high.y && low.z <= high.z;
        }
    }

    class MapRayCallback
    {
    public:
        MapRayCallback(ModelInstance* val, ModelIgnoreFlags ignoreFlags): prims(val), flags(ignoreFlags), hit(false) { }
        bool operator()(G3D::Ray const& ray, uint32 entry, float& distance, bool StopAtFirstHit)
        {
            bool result = prims[entry].intersectRay(ray, distance, StopAtFirstHit, flags);
            if (result)
            {
                hit = true;
            }
            return result;
        }
        bool didHit() { return hit; }
    protected:
        ModelInstance* prims;
        ModelIgnoreFlags flags;
        bool hit;
    };

    class LocationInfoCallback
    {
    public:
        LocationInfoCallback(ModelInstance* val, LocationInfo& info): prims(val), locInfo(info), result(false) {}
        void operator()(Vector3 const& point, uint32 entry)
        {
#if defined(VMAP_DEBUG)
            LOG_DEBUG("maps", "LocationInfoCallback: trying to intersect '{}'", prims[entry].name);
#endif
            if (prims[entry].GetLocationInfo(point, locInfo))
            {
                result = true;
            }
        }

        ModelInstance* prims;
        LocationInfo& locInfo;
        bool result;
    };

    //=========================================================

    std::string StaticMapTree::getTileFileName(uint32 mapID, uint32 tileX, uint32 tileY)
    {
        std::stringstream tilefilename;
        tilefilename.fill('0');
        tilefilename << std::setw(3) << mapID << '_';
        //tilefilename << std::setw(2) << tileX << '_' << std::setw(2) << tileY << ".vmtile";
        tilefilename << std::setw(2) << tileY << '_' << std::setw(2) << tileX << ".vmtile";
        return tilefilename.str();
    }

    bool StaticMapTree::GetLocationInfo(Vector3 const& pos, LocationInfo& info) const
    {
        LocationInfoCallback intersectionCallBack(iTreeValues, info);
        iTree.intersectPoint(pos, intersectionCallBack);
        return intersectionCallBack.result;
    }

    StaticMapTree::StaticMapTree(uint32 mapID, std::string const& basePath)
        : iMapID(mapID), iIsTiled(false), iTreeValues(nullptr), iNTreeValues(0), iBasePath(basePath)
    {
        if (iBasePath.length() > 0 && iBasePath[iBasePath.length() - 1] != '/' && iBasePath[iBasePath.length() - 1] != '\\')
        {
            iBasePath.push_back('/');
        }
    }

    //=========================================================
    //! Make sure to call unloadMap() to unregister acquired model references before destroying
    StaticMapTree::~StaticMapTree()
    {
        delete[] iTreeValues;
    }

    //=========================================================
    /**
    If intersection is found within pMaxDist, sets pMaxDist to intersection distance and returns true.
    Else, pMaxDist is not modified and returns false;
    */

    bool StaticMapTree::GetIntersectionTime(G3D::Ray const& pRay, float& pMaxDist, bool StopAtFirstHit, ModelIgnoreFlags ignoreFlags) const
    {
        float distance = pMaxDist;
        MapRayCallback intersectionCallBack(iTreeValues, ignoreFlags);
        iTree.intersectRay(pRay, intersectionCallBack, distance, StopAtFirstHit);
        if (intersectionCallBack.didHit())
        {
            pMaxDist = distance;
        }
        return intersectionCallBack.didHit();
    }
    //=========================================================

    bool StaticMapTree::isInLineOfSight(Vector3 const& pos1, Vector3 const& pos2, ModelIgnoreFlags ignoreFlags) const
    {
        float maxDist = (pos2 - pos1).magnitude();
        // return false if distance is over max float, in case of cheater teleporting to the end of the universe
        if (maxDist == std::numeric_limits<float>::max() || !std::isfinite(maxDist))
        {
            return false;
        }

        // valid map coords should *never ever* produce float overflow, but this would produce NaNs too
        ASSERT(maxDist < std::numeric_limits<float>::max());
        // prevent NaN values which can cause BIH intersection to enter infinite loop
        if (maxDist < 1e-10f)
        {
            return true;
        }
        // direction with length of 1
        G3D::Ray ray = G3D::Ray::fromOriginAndDirection(pos1, (pos2 - pos1) / maxDist);

        return !GetIntersectionTime(ray, maxDist, true, ignoreFlags);
    }
    //=========================================================
    /**
    When moving from pos1 to pos2 check if we hit an object. Return true and the position if we hit one
    Return the hit pos or the original dest pos
    */

    bool StaticMapTree::GetObjectHitPos(Vector3 const& pPos1, Vector3 const& pPos2, Vector3& pResultHitPos, float pModifyDist) const
    {
        bool result = false;
        float maxDist = (pPos2 - pPos1).magnitude();
        // valid map coords should *never ever* produce float overflow, but this would produce NaNs too
        ASSERT(maxDist < std::numeric_limits<float>::max());
        // prevent NaN values which can cause BIH intersection to enter infinite loop
        if (maxDist < 1e-10f)
        {
            pResultHitPos = pPos2;
            return false;
        }
        Vector3 dir = (pPos2 - pPos1) / maxDist;            // direction with length of 1
        G3D::Ray ray(pPos1, dir);
        float dist = maxDist;
        if (GetIntersectionTime(ray, dist, false, ModelIgnoreFlags::Nothing))
        {
            pResultHitPos = pPos1 + dir * dist;
            if (pModifyDist < 0)
            {
                if ((pResultHitPos - pPos1).magnitude() > -pModifyDist)
                {
                    pResultHitPos = pResultHitPos + dir * pModifyDist;
                }
                else
                {
                    pResultHitPos = pPos1;
                }
            }
            else
            {
                pResultHitPos = pResultHitPos + dir * pModifyDist;
            }
            result = true;
        }
        else
        {
            pResultHitPos = pPos2;
            result = false;
        }
        return result;
    }

    //=========================================================

    float StaticMapTree::getHeight(Vector3 const& pPos, float maxSearchDist) const
    {
        float height = G3D::finf();
        Vector3 dir = Vector3(0, 0, -1);
        G3D::Ray ray(pPos, dir);   // direction with length of 1
        float maxDist = maxSearchDist;
        if (GetIntersectionTime(ray, maxDist, false, ModelIgnoreFlags::Nothing))
        {
            height = pPos.z - maxDist;
        }
        return (height);
    }

    //=========================================================

    LoadResult StaticMapTree::CanLoadMap(std::string const& vmapPath, uint32 mapID, uint32 tileX, uint32 tileY)
    {
        std::string basePath = vmapPath;
        if (basePath.length() > 0 && basePath[basePath.length() - 1] != '/' && basePath[basePath.length() - 1] != '\\')
        {
            basePath.push_back('/');
        }
        std::string fullname = basePath + VMapMgr2::getMapFileName(mapID);

        LoadResult result = LoadResult::Success;

        errno = 0;
        FILE* rf = fopen(fullname.c_str(), "rb");
        if (!rf)
        {
            return errno == ENOENT ? LoadResult::FileNotFound : LoadResult::ReadError;
        }

        char tiled;
        char chunk[8];
        if (!readChunk(rf, chunk, VMAP_MAGIC, 8) || fread(&tiled, sizeof(char), 1, rf) != 1)
        {
            result = ferror(rf) ? LoadResult::ReadError : LoadResult::VersionMismatch;
        }
        if (result == LoadResult::Success && tiled)
        {
            std::string tilefile = basePath + getTileFileName(mapID, tileX, tileY);
            errno = 0;
            FILE* tf = fopen(tilefile.c_str(), "rb");
            if (!tf)
            {
                result = errno == ENOENT ? LoadResult::FileNotFound : LoadResult::ReadError;
            }
            else
            {
                if (!readChunk(tf, chunk, VMAP_MAGIC, 8))
                {
                    result = ferror(tf) ? LoadResult::ReadError : LoadResult::VersionMismatch;
                }
                if (fclose(tf) != 0)
                    result = LoadResult::ReadError;
            }
        }
        if (fclose(rf) != 0)
            result = LoadResult::ReadError;
        return result;
    }

    //=========================================================

    bool StaticMapTree::InitMap(std::string const& fname)
    {
        //VMAP_DEBUG_LOG(LOG_FILTER_MAPS, "StaticMapTree::InitMap() : initializing StaticMapTree '{}'", fname);
        bool success = false;
        std::string fullname = iBasePath + fname;
        FILE* rf = fopen(fullname.c_str(), "rb");
        if (!rf)
        {
            return false;
        }

        char chunk[8];
        char tiled = '\0';

        if (readChunk(rf, chunk, VMAP_MAGIC, 8) && fread(&tiled, sizeof(char), 1, rf) == 1 &&
                readChunk(rf, chunk, "NODE", 4) && iTree.readFromFile(rf))
        {
            iNTreeValues = iTree.primCount();
            iTreeValues = new (std::nothrow) ModelInstance[iNTreeValues ? iNTreeValues : 1];
            success = iTreeValues && readChunk(rf, chunk, "GOBJ", 4);
        }

        iIsTiled = bool(tiled);

        // Global WDT maps can include both the root WMO and collision-bearing embedded doodads.
        // TileAssembler builds the primitive array from UniqueEntryMap (ascending spawn ID), so
        // sort the serialized global records the same way before assigning tree value slots.
#ifdef VMAP_DEBUG
        //LOG_DEBUG(LOG_FILTER_MAPS, "StaticMapTree::InitMap() : map isTiled: {}", static_cast<uint32>(iIsTiled));
#endif
        if (success && !iIsTiled)
        {
            std::vector<ModelSpawn> globalSpawns;
            try
            {
                globalSpawns.reserve(iNTreeValues);
            }
            catch (std::bad_alloc const&)
            {
                success = false;
            }

            for (uint32 i = 0; i < iNTreeValues && success; ++i)
            {
                ModelSpawn spawn;
                if (!ModelSpawn::readFromFile(rf, spawn) || !IsValidSpawn(spawn))
                {
                    LOG_ERROR("maps", "StaticMapTree::InitMap() : invalid global model spawn in '{}'", fullname);
                    success = false;
                }
                else
                    globalSpawns.push_back(std::move(spawn));
            }

            if (success)
            {
                std::sort(globalSpawns.begin(), globalSpawns.end(),
                    [](ModelSpawn const& left, ModelSpawn const& right) { return left.ID < right.ID; });
                for (uint32 i = 0; i < globalSpawns.size(); ++i)
                {
                    ModelSpawn const& spawn = globalSpawns[i];
                    if (i && globalSpawns[i - 1].ID == spawn.ID)
                    {
                        LOG_ERROR("maps", "StaticMapTree::InitMap() : duplicate global spawn {} in '{}'", spawn.ID, fullname);
                        success = false;
                        break;
                    }

                    std::shared_ptr<WorldModel> model = sWorldModelStore->AcquireModelInstance(iBasePath, spawn.name, spawn.flags);
                    if (!model)
                    {
                        LOG_ERROR("maps", "StaticMapTree::InitMap() : could not acquire WorldModel pointer for '{}'", spawn.name);
                        success = false;
                        break;
                    }
                    iTreeValues[i] = ModelInstance(spawn, model);
                }
            }
        }

        uint64 remaining = 0;
        if (success && (!GetRemainingBytes(rf, remaining) || remaining != 0))
        {
            LOG_ERROR("maps", "StaticMapTree::InitMap() : unexpected trailing data in '{}'", fullname);
            success = false;
        }

        if (fclose(rf) != 0)
        {
            LOG_ERROR("maps", "StaticMapTree::InitMap() : could not close '{}'", fullname);
            success = false;
        }

        if (!success)
        {
            delete[] iTreeValues;
            iTreeValues = nullptr;
            iNTreeValues = 0;
        }

        return success;
    }

    //=========================================================

    void StaticMapTree::UnloadMap()
    {
        iLoadedTiles.clear();
    }

    //=========================================================

    bool StaticMapTree::LoadMapTile(uint32 tileX, uint32 tileY, bool* tileFileExists)
    {
        if (tileFileExists)
            *tileFileExists = false;

        if (!iIsTiled)
        {
            // currently, core creates grids for all maps, whether it has terrain tiles or not
            // so we need "fake" tile loads to know when we can unload map geometry
            iLoadedTiles[packTileID(tileX, tileY)] = false;
            if (tileFileExists)
                *tileFileExists = true;
            return true;
        }
        if (!iTreeValues)
        {
            LOG_ERROR("maps", "StaticMapTree::LoadMapTile() : tree has not been initialized [{}, {}]", tileX, tileY);
            return false;
        }
        bool result = true;
        std::vector<std::pair<uint32, ModelInstance>> pendingInstances;

        std::string tilefile = iBasePath + getTileFileName(iMapID, tileX, tileY);
        errno = 0;
        FILE* tf = fopen(tilefile.c_str(), "rb");
        if (tf)
        {
            if (tileFileExists)
                *tileFileExists = true;

            char chunk[8];

            if (!readChunk(tf, chunk, VMAP_MAGIC, 8))
            {
                result = false;
            }
            uint32 numSpawns = 0;
            if (result && fread(&numSpawns, sizeof(uint32), 1, tf) != 1)
            {
                result = false;
            }
            uint64 remaining = 0;
            constexpr uint64 MinimumTileSpawnSize = 4 + 2 + 4 + 3 * 4 + 3 * 4 + 4 + 4 + 4;
            if (result && (!GetRemainingBytes(tf, remaining) || uint64(numSpawns) > remaining / MinimumTileSpawnSize))
                result = false;
            if (result)
            {
                try
                {
                    pendingInstances.reserve(std::min<std::size_t>(numSpawns, iNTreeValues));
                }
                catch (std::bad_alloc const&)
                {
                    result = false;
                }
            }
            for (uint32 i = 0; i < numSpawns && result; ++i)
            {
                // read model spawns
                ModelSpawn spawn;
                result = ModelSpawn::readFromFile(tf, spawn);
                if (!result || !IsValidSpawn(spawn))
                {
                    if (result)
                        LOG_ERROR("maps", "StaticMapTree::LoadMapTile() : invalid model spawn [{}, {}]", tileX, tileY);
                    result = false;
                    break;
                }

                uint32 referencedVal = 0;
                if (fread(&referencedVal, sizeof(uint32), 1, tf) != 1)
                {
                    result = false;
                    break;
                }

                if (referencedVal >= iNTreeValues)
                {
                    LOG_ERROR("maps", "StaticMapTree::LoadMapTile() : invalid tree element ({}/{})", referencedVal, iNTreeValues);
                    result = false;
                    break;
                }

                std::shared_ptr<WorldModel> model = sWorldModelStore->AcquireModelInstance(iBasePath, spawn.name, spawn.flags);
                if (!model)
                {
                    LOG_ERROR("maps", "StaticMapTree::LoadMapTile() : could not acquire '{}' [{}, {}]", spawn.name, tileX, tileY);
                    result = false;
                    break;
                }

                auto const pendingInstance = std::find_if(pendingInstances.begin(), pendingInstances.end(),
                    [referencedVal](auto const& entry) { return entry.first == referencedVal; });

                // This looks odd and is confusing, took some research to figure it out:
                // the first WorldModel will create a "groupmodel" of all other same-models in the tile
                // we don't actually care about anything else. Keep it staged until the whole tile is valid.
                if (!iTreeValues[referencedVal].getWorldModel() && pendingInstance == pendingInstances.end())
                {
                    pendingInstances.emplace_back(referencedVal, ModelInstance(spawn, model));
                }
                else
                {
                    ModelInstance const& existingInstance = pendingInstance != pendingInstances.end() ?
                        pendingInstance->second : iTreeValues[referencedVal];
                    bool const boundsMismatch = (spawn.flags & MOD_HAS_BOUND) &&
                        (existingInstance.iBound.low() != spawn.iBound.low() ||
                            existingInstance.iBound.high() != spawn.iBound.high());
                    if (existingInstance.ID != spawn.ID || existingInstance.name != spawn.name ||
                        existingInstance.flags != spawn.flags || existingInstance.adtId != spawn.adtId ||
                        existingInstance.iPos != spawn.iPos || existingInstance.iRot != spawn.iRot ||
                        existingInstance.iScale != spawn.iScale || boundsMismatch)
                    {
                        LOG_ERROR("maps", "StaticMapTree::LoadMapTile() : spawn '{}' (GUID {}) does not match tree element {}", spawn.name, spawn.ID, referencedVal);
                        result = false;
                        break;
                    }
                }
            }

            if (result && (!GetRemainingBytes(tf, remaining) || remaining != 0))
            {
                LOG_ERROR("maps", "StaticMapTree::LoadMapTile() : unexpected trailing data in '{}'", tilefile);
                result = false;
            }

            if (fclose(tf) != 0)
            {
                LOG_ERROR("maps", "StaticMapTree::LoadMapTile() : could not close '{}'", tilefile);
                result = false;
            }

            if (result)
            {
                for (auto& [referencedVal, instance] : pendingInstances)
                    if (!iTreeValues[referencedVal].getWorldModel())
                        iTreeValues[referencedVal] = std::move(instance);

                iLoadedTiles[packTileID(tileX, tileY)] = true;
            }
        }
        else
        {
            int const openError = errno;
            if (openError == ENOENT)
                iLoadedTiles[packTileID(tileX, tileY)] = false;
            else
            {
                LOG_ERROR("maps", "StaticMapTree::LoadMapTile() : could not open '{}' (error {})", tilefile, openError);
                result = false;
            }
        }

        METRIC_EVENT("map_events", "LoadMapTile",
            "Map: " + std::to_string(iMapID) + " TileX: " + std::to_string(tileX) + " TileY: " + std::to_string(tileY));

        return result;
    }

    //=========================================================

    void StaticMapTree::UnloadMapTile(uint32 tileX, uint32 tileY)
    {
        uint32 tileID = packTileID(tileX, tileY);
        loadedTileMap::iterator tile = iLoadedTiles.find(tileID);
        if (tile == iLoadedTiles.end())
        {
            LOG_ERROR("maps", "StaticMapTree::UnloadMapTile() : trying to unload non-loaded tile - Map:{} X:{} Y:{}", iMapID, tileX, tileY);
            return;
        }
        iLoadedTiles.erase(tile);

        METRIC_EVENT("map_events", "UnloadMapTile",
            "Map: " + std::to_string(iMapID) + " TileX: " + std::to_string(tileX) + " TileY: " + std::to_string(tileY));
    }

    void StaticMapTree::GetModelInstances(ModelInstance*& models, uint32& count)
    {
        models = iTreeValues;
        count = iNTreeValues;
    }
}
