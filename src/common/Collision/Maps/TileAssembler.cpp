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

#include "TileAssembler.h"
#include "BoundingIntervalHierarchy.h"
#include "MapDefines.h"
#include "MapTree.h"
#include "VMapDefinitions.h"
#include <boost/filesystem.hpp>
#include <algorithm>
#include <cerrno>
#include <climits>
#include <cmath>
#include <cstdio>
#include <iomanip>
#include <limits>
#include <set>
#include <sstream>

using G3D::Vector3;
using G3D::AABox;
using G3D::inf;
using std::pair;

namespace
{
    bool ReadExact(FILE* file, void* destination, std::size_t size)
    {
        return size == 0 || fread(destination, 1, size, file) == size;
    }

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

    bool HasRemainingBytes(FILE* file, uint64 required)
    {
        uint64 remaining = 0;
        return GetRemainingBytes(file, remaining) && required <= remaining;
    }

    bool IsFiniteVector(G3D::Vector3 const& value)
    {
        return std::isfinite(value.x) && std::isfinite(value.y) && std::isfinite(value.z);
    }

    bool IsFiniteOrderedBox(G3D::AABox const& bounds)
    {
        G3D::Vector3 const& low = bounds.low();
        G3D::Vector3 const& high = bounds.high();
        return IsFiniteVector(low) && IsFiniteVector(high) &&
            low.x <= high.x && low.y <= high.y && low.z <= high.z;
    }
}

template<> struct BoundsTrait<VMAP::ModelSpawn*>
{
    static void GetBounds(VMAP::ModelSpawn const* const& obj, G3D::AABox& out) { out = obj->GetBounds(); }
};

namespace VMAP
{
    bool readChunk(FILE* rf, char* dest, char const* compare, uint32 len)
    {
        if (fread(dest, sizeof(char), len, rf) != len) { return false; }
        return memcmp(dest, compare, len) == 0;
    }

    Vector3 ModelPosition::transform(Vector3 const& pIn) const
    {
        Vector3 out = pIn * iScale;
        out = iRotation * out;
        return (out);
    }

    //=================================================================

    TileAssembler::TileAssembler(std::string const& pSrcDirName, std::string const& pDestDirName)
        : iDestDir(pDestDirName), iSrcDir(pSrcDirName), iDestinationReady(false), iDestinationLockHeld(false)
    {
        boost::filesystem::path const destination(iDestDir);
        bool const destinationExists = boost::filesystem::exists(destination);
        boost::system::error_code error;

        if (destinationExists)
        {
            if (!boost::filesystem::is_directory(destination, error) || error)
            {
                std::cout << "Vmap destination '" << iDestDir << "' is not a usable directory." << std::endl;
                return;
            }

            if (!boost::filesystem::is_empty(destination, error) || error)
            {
                std::cout << "Refusing to overwrite non-empty vmap destination '" << iDestDir <<
                    "'. Generate into a fresh empty directory." << std::endl;
                return;
            }
        }
        else if (!boost::filesystem::create_directories(destination, error) || error)
        {
            std::cout << "Cannot create vmap destination '" << iDestDir << "': " << error.message() << std::endl;
            return;
        }

        iDestinationLockDirectory = (destination / ".vmap4_assembler.lock").string();
        if (!boost::filesystem::create_directory(iDestinationLockDirectory, error) || error)
        {
            std::cout << "Cannot lock vmap destination '" << iDestDir <<
                "'. Another vmap4_assembler may already be using it." << std::endl;
            return;
        }

        iDestinationLockHeld = true;
        iDestinationReady = true;
        //init();
    }

    TileAssembler::~TileAssembler()
    {
        for (auto const& [mapID, spawns] : mapData)
            delete spawns;
        mapData.clear();

        if (iDestinationLockHeld)
        {
            boost::system::error_code error;
            if (!boost::filesystem::remove(iDestinationLockDirectory, error) || error)
                std::cout << "Could not release vmap destination lock '" << iDestinationLockDirectory << "'." << std::endl;
        }
    }

    bool TileAssembler::convertWorld2()
    {
        if (!iDestinationReady)
            return false;

        bool success = readMapSpawns();

        // export Map data
        for (MapData::iterator map_iter = mapData.begin(); map_iter != mapData.end() && success; ++map_iter)
        {
            // build global map tree
            std::vector<ModelSpawn*> mapSpawns;
            UniqueEntryMap::iterator entry;
            printf("Calculating model bounds for map %u...\n", map_iter->first);
            for (entry = map_iter->second->UniqueEntries.begin(); entry != map_iter->second->UniqueEntries.end(); ++entry)
            {
                // M2 models don't have a bound set in WDT/ADT placement data, i still think they're not used for LoS at all on retail
                if (entry->second.flags & MOD_M2)
                {
                    if (!calculateTransformedBound(entry->second))
                    {
                        success = false;
                        break;
                    }
                }
                else if (entry->second.flags & MOD_WORLDSPAWN) // WMO maps and terrain maps use different origin, so we need to adapt :/
                {
                    /// @todo remove extractor hack and uncomment below line:
                    //entry->second.iPos += Vector3(533.33333f*32, 533.33333f*32, 0.f);
                    entry->second.iBound = entry->second.iBound + Vector3(533.33333f * 32, 533.33333f * 32, 0.f);
                    if (!IsFiniteOrderedBox(entry->second.iBound))
                    {
                        printf("Invalid transformed world-spawn bound for spawn %u.\n", entry->second.ID);
                        success = false;
                        break;
                    }
                }
                mapSpawns.push_back(&(entry->second));
                spawnedModelFiles.insert(entry->second.name);
            }

            if (!success)
                break;

            printf("Creating map tree for map %u...\n", map_iter->first);
            BIH pTree;

            try
            {
                pTree.build(mapSpawns, BoundsTrait<ModelSpawn*>::GetBounds);
            }
            catch (std::exception& e)
            {
                printf("Exception ""%s"" when calling pTree.build", e.what());
                success = false;
                break;
            }

            // ===> possibly move this code to StaticMapTree class
            std::map<uint32, uint32> modelNodeIdx;
            for (uint32 i = 0; i < mapSpawns.size(); ++i)
            {
                modelNodeIdx.insert(pair<uint32, uint32>(mapSpawns[i]->ID, i));
            }

            // write map tree file
            std::stringstream mapfilename;
            mapfilename << iDestDir << '/' << std::setfill('0') << std::setw(3) << map_iter->first << ".vmtree";
            std::string const finalMapFilename = mapfilename.str();
            FILE* mapfile = fopen(finalMapFilename.c_str(), "wb");
            if (!mapfile)
            {
                success = false;
                printf("Cannot open %s\n", finalMapFilename.c_str());
                break;
            }

            //general info
            if (success && fwrite(VMAP_MAGIC, 1, 8, mapfile) != 8) { success = false; }
            uint32 globalTileID = StaticMapTree::packTileID(65, 65);
            pair<TileMap::iterator, TileMap::iterator> globalRange = map_iter->second->TileEntries.equal_range(globalTileID);
            char isTiled = globalRange.first == globalRange.second; // only maps without terrain (tiles) have global WMO
            if (success && fwrite(&isTiled, sizeof(char), 1, mapfile) != 1) { success = false; }
            // Nodes
            if (success && fwrite("NODE", 4, 1, mapfile) != 1) { success = false; }
            if (success) { success = pTree.writeToFile(mapfile); }
            // global map spawns (WDT), if any (most instances)
            if (success && fwrite("GOBJ", 4, 1, mapfile) != 1) { success = false; }

            for (TileMap::iterator glob = globalRange.first; glob != globalRange.second && success; ++glob)
            {
                success = ModelSpawn::writeToFile(mapfile, map_iter->second->UniqueEntries[glob->second]);
            }

            if (fclose(mapfile) != 0)
                success = false;
            if (!success && remove(finalMapFilename.c_str()) != 0 && errno != ENOENT)
                printf("Could not remove incomplete output %s\n", finalMapFilename.c_str());

            // <====

            // write map tile files, similar to ADT files, only with extra BSP tree node info
            TileMap& tileEntries = map_iter->second->TileEntries;
            TileMap::iterator tile;
            for (tile = tileEntries.begin(); tile != tileEntries.end() && success; ++tile)
            {
                ModelSpawn const& spawn = map_iter->second->UniqueEntries[tile->second];
                if (spawn.flags & MOD_WORLDSPAWN) // WDT spawn, saved as tile 65/65 currently...
                {
                    continue;
                }
                uint32 nSpawns = tileEntries.count(tile->first);
                std::stringstream tilefilename;
                tilefilename.fill('0');
                tilefilename << iDestDir << '/' << std::setw(3) << map_iter->first << '_';
                uint32 x, y;
                StaticMapTree::unpackTileID(tile->first, x, y);
                tilefilename << std::setw(2) << x << '_' << std::setw(2) << y << ".vmtile";
                std::string const finalTileFilename = tilefilename.str();
                if (FILE* tilefile = fopen(finalTileFilename.c_str(), "wb"))
                {
                    // file header
                    if (success && fwrite(VMAP_MAGIC, 1, 8, tilefile) != 8) { success = false; }
                    // write number of tile spawns
                    if (success && fwrite(&nSpawns, sizeof(uint32), 1, tilefile) != 1) { success = false; }
                    // write tile spawns
                    for (uint32 s = 0; s < nSpawns; ++s)
                    {
                        if (s)
                        {
                            ++tile;
                        }
                        ModelSpawn const& spawn2 = map_iter->second->UniqueEntries[tile->second];
                        success = success && ModelSpawn::writeToFile(tilefile, spawn2);
                        // MapTree nodes to update when loading tile:
                        std::map<uint32, uint32>::iterator nIdx = modelNodeIdx.find(spawn2.ID);
                        if (nIdx == modelNodeIdx.end() ||
                            (success && fwrite(&nIdx->second, sizeof(uint32), 1, tilefile) != 1))
                            success = false;
                    }
                    if (fclose(tilefile) != 0)
                        success = false;
                    if (!success && remove(finalTileFilename.c_str()) != 0 && errno != ENOENT)
                        printf("Could not remove incomplete output %s\n", finalTileFilename.c_str());
                }
                else
                {
                    printf("Cannot open %s\n", finalTileFilename.c_str());
                    success = false;
                }
            }
            // break; //test, extract only first map; TODO: remvoe this line
        }

        // add an object models, listed in temp_gameobject_models file
        if (success && !exportGameobjectModels())
            success = false;
        // export objects
        std::cout << "\nConverting Model Files" << std::endl;
        for (std::set<std::string>::iterator mfile = spawnedModelFiles.begin();
            mfile != spawnedModelFiles.end() && success; ++mfile)
        {
            std::cout << "Converting " << *mfile << std::endl;
            if (!convertRawFile(*mfile))
            {
                std::cout << "error converting " << *mfile << std::endl;
                success = false;
                break;
            }
        }

        //cleanup:
        for (MapData::iterator map_iter = mapData.begin(); map_iter != mapData.end(); ++map_iter)
        {
            delete map_iter->second;
        }
        mapData.clear();
        return success;
    }

    bool TileAssembler::readMapSpawns()
    {
        std::string fname = iSrcDir + "/dir_bin";
        FILE* dirf = fopen(fname.c_str(), "rb");
        if (!dirf)
        {
            printf("Could not read dir_bin file!\n");
            return false;
        }
        printf("Read coordinate mapping...\n");
        uint32 mapID, tileX, tileY;
        G3D::Vector3 v1, v2;
        ModelSpawn spawn;
        bool success = true;
        while (true)
        {
            // read mapID, tileX, tileY, Flags, NameSet, UniqueId, Pos, Rot, Scale, Bound_lo, Bound_hi, name
            size_t const mapIdBytes = fread(&mapID, 1, sizeof(mapID), dirf);
            if (mapIdBytes != sizeof(mapID))
            {
                if (mapIdBytes != 0 || !feof(dirf) || ferror(dirf))
                    success = false;
                break;
            }
            if (fread(&tileX, sizeof(uint32), 1, dirf) != 1 ||
                fread(&tileY, sizeof(uint32), 1, dirf) != 1 ||
                !ModelSpawn::readFromFile(dirf, spawn))
            {
                success = false;
                break;
            }

            bool const invalidBound = (spawn.flags & MOD_HAS_BOUND) && !IsFiniteOrderedBox(spawn.iBound);
            if (tileX > 65 || tileY > 65 || !IsValidVMapModelName(spawn.name) ||
                !IsFiniteVector(spawn.iPos) || !IsFiniteVector(spawn.iRot) ||
                !std::isfinite(spawn.iScale) || spawn.iScale <= 0.0f || invalidBound)
            {
                printf("Invalid map tile or model name in dir_bin for spawn %u.\n", spawn.ID);
                success = false;
                break;
            }

            MapSpawns* current;
            MapData::iterator map_iter = mapData.find(mapID);
            if (map_iter == mapData.end())
            {
                printf("spawning Map %d\n", mapID);
                mapData[mapID] = current = new MapSpawns();
            }
            else
            {
                current = map_iter->second;
            }

            auto const [existing, inserted] = current->UniqueEntries.emplace(spawn.ID, spawn);
            if (!inserted)
            {
                ModelSpawn const& previous = existing->second;
                bool const boundsMatch = !(spawn.flags & MOD_HAS_BOUND) ||
                    (previous.iBound.low() == spawn.iBound.low() && previous.iBound.high() == spawn.iBound.high());
                if (previous.flags != spawn.flags || previous.adtId != spawn.adtId ||
                    previous.iPos != spawn.iPos || previous.iRot != spawn.iRot ||
                    previous.iScale != spawn.iScale || previous.name != spawn.name || !boundsMatch)
                {
                    printf("Conflicting duplicate spawn %u in dir_bin.\n", spawn.ID);
                    success = false;
                    break;
                }
            }
            uint32 const tileID = StaticMapTree::packTileID(tileX, tileY);
            auto const tileRange = current->TileEntries.equal_range(tileID);
            bool const duplicateTileEntry = std::any_of(tileRange.first, tileRange.second,
                [&](auto const& entry) { return entry.second == spawn.ID; });
            if (!duplicateTileEntry)
                current->TileEntries.insert(pair<uint32, uint32>(tileID, spawn.ID));
        }
        if (fclose(dirf) != 0)
            success = false;
        return success;
    }

    bool TileAssembler::calculateTransformedBound(ModelSpawn& spawn)
    {
        if (!IsValidVMapModelName(spawn.name))
            return false;

        std::string modelFilename(iSrcDir);
        modelFilename.push_back('/');
        modelFilename.append(spawn.name);

        ModelPosition modelPosition;
        modelPosition.iDir = spawn.iRot;
        modelPosition.iScale = spawn.iScale;
        modelPosition.init();

        WorldModel_Raw raw_model;
        if (!raw_model.Read(modelFilename.c_str()))
        {
            return false;
        }

        uint32 groups = raw_model.groupsArray.size();
        if (groups != 1)
        {
            printf("Warning: '%s' does not seem to be a M2 model!\n", modelFilename.c_str());
        }

        AABox modelBound;
        bool boundEmpty = true;

        for (uint32 g = 0; g < groups; ++g) // should be only one for M2 files...
        {
            std::vector<Vector3>& vertices = raw_model.groupsArray[g].vertexArray;

            if (vertices.empty())
            {
                std::cout << "error: model '" << spawn.name << "' has no geometry!" << std::endl;
                continue;
            }

            uint32 nvectors = vertices.size();
            for (uint32 i = 0; i < nvectors; ++i)
            {
                Vector3 v = modelPosition.transform(vertices[i]);
                if (!IsFiniteVector(v))
                {
                    std::cout << "error: model '" << spawn.name << "' produced a non-finite transformed vertex!" << std::endl;
                    return false;
                }

                if (boundEmpty)
                {
                    modelBound = AABox(v, v), boundEmpty = false;
                }
                else
                {
                    modelBound.merge(v);
                }
            }
        }

        if (boundEmpty)
        {
            std::cout << "error: model '" << spawn.name << "' has no usable geometry!" << std::endl;
            return false;
        }

        spawn.iBound = modelBound + spawn.iPos;
        if (!IsFiniteOrderedBox(spawn.iBound))
        {
            std::cout << "error: model '" << spawn.name << "' produced an invalid transformed bound!" << std::endl;
            return false;
        }
        spawn.flags |= MOD_HAS_BOUND;
        return true;
    }

#pragma pack(push, 1)
    struct WMOLiquidHeader
    {
        int xverts, yverts, xtiles, ytiles;
        float pos_x;
        float pos_y;
        float pos_z;
        short material;
    };
#pragma pack(pop)
    //=================================================================
    bool TileAssembler::convertRawFile(std::string const& pModelFilename)
    {
        if (!IsValidVMapModelName(pModelFilename))
        {
            std::cout << "Refusing unsafe vmap model name '" << pModelFilename << "'." << std::endl;
            return false;
        }

        bool success = true;
        std::string filename = iSrcDir;
        if (filename.length() > 0)
        {
            filename.push_back('/');
        }
        filename.append(pModelFilename);

        WorldModel_Raw raw_model;
        if (!raw_model.Read(filename.c_str()))
        {
            return false;
        }

        // write WorldModel
        WorldModel model;
        model.setRootWmoID(raw_model.RootWMOID);
        if (!raw_model.groupsArray.empty())
        {
            std::vector<GroupModel> groupsArray;

            uint32 groups = raw_model.groupsArray.size();
            for (uint32 g = 0; g < groups; ++g)
            {
                GroupModel_Raw& raw_group = raw_model.groupsArray[g];
                groupsArray.push_back(GroupModel(raw_group.mogpflags, raw_group.GroupWMOID, raw_group.bounds ));
                groupsArray.back().setMeshData(raw_group.vertexArray, raw_group.triangles);
                groupsArray.back().setLiquidData(raw_group.liquid);
            }

            model.setGroupModels(groupsArray);
        }

        std::string const finalPath = iDestDir + "/" + pModelFilename + ".vmo";
        success = model.writeFile(finalPath);
        if (!success && remove(finalPath.c_str()) != 0 && errno != ENOENT)
            std::cout << "Could not remove incomplete output '" << finalPath << "'." << std::endl;
        //std::cout << "readRawFile2: '" << pModelFilename << "' tris: " << nElements << " nodes: " << nNodes << std::endl;
        return success;
    }

    bool TileAssembler::exportGameobjectModels()
    {
        std::string const sourcePath = iSrcDir + "/" + "temp_gameobject_models";
        FILE* model_list = fopen(sourcePath.c_str(), "rb");
        if (!model_list)
        {
            printf("Could not read %s\n", sourcePath.c_str());
            return false;
        }

        char ident[8];
        if (fread(ident, 1, 8, model_list) != 8 || memcmp(ident, VMAP::RAW_VMAP_MAGIC, 8) != 0)
        {
            fclose(model_list);
            printf("File '%s' has an invalid header.\n", sourcePath.c_str());
            return false;
        }

        std::string const destinationPath = iDestDir + "/" + GAMEOBJECT_MODELS;
        FILE* model_list_copy = fopen(destinationPath.c_str(), "wb");
        if (!model_list_copy)
        {
            fclose(model_list);
            printf("Could not write %s\n", destinationPath.c_str());
            return false;
        }

        bool success = fwrite(VMAP::VMAP_MAGIC, 1, 8, model_list_copy) == 8;

        uint32 name_length, displayId;
        uint8 isWmo;
        char buff[500];
        while (success)
        {
            size_t const displayIdBytes = fread(&displayId, 1, sizeof(displayId), model_list);
            if (displayIdBytes != sizeof(displayId))
            {
                if (displayIdBytes != 0 || !feof(model_list) || ferror(model_list))
                    success = false;
                break;
            }

            if (fread(&isWmo, sizeof(uint8), 1, model_list) != 1 ||
                fread(&name_length, sizeof(uint32), 1, model_list) != 1 ||
                name_length >= sizeof(buff) ||
                fread(&buff, sizeof(char), name_length, model_list) != name_length)
            {
                std::cout << "\nFile 'temp_gameobject_models' seems to be corrupted" << std::endl;
                success = false;
                break;
            }

            std::string model_name(buff, name_length);
            if (!IsValidVMapModelName(model_name))
            {
                std::cout << "\nUnsafe model name in 'temp_gameobject_models'" << std::endl;
                success = false;
                break;
            }

            WorldModel_Raw raw_model;
            if (!raw_model.Read((iSrcDir + "/" + model_name).c_str()))
            {
                std::cout << "\nCould not read GameObject model '" << model_name << "'" << std::endl;
                success = false;
                break;
            }

            AABox bounds;
            bool boundEmpty = true;
            for (uint32 g = 0; g < raw_model.groupsArray.size(); ++g)
            {
                std::vector<Vector3>& vertices = raw_model.groupsArray[g].vertexArray;

                uint32 nvectors = vertices.size();
                for (uint32 i = 0; i < nvectors; ++i)
                {
                    Vector3& v = vertices[i];
                    if (boundEmpty)
                    {
                        bounds = AABox(v, v), boundEmpty = false;
                    }
                    else
                    {
                        bounds.merge(v);
                    }
                }
            }

            if (boundEmpty)
            {
                std::cout << "\nSkipping collision-empty GameObject model '" << model_name << "'" << std::endl;
                continue;
            }

            spawnedModelFiles.insert(model_name);

            success = fwrite(&displayId, sizeof(uint32), 1, model_list_copy) == 1 &&
                fwrite(&isWmo, sizeof(uint8), 1, model_list_copy) == 1 &&
                fwrite(&name_length, sizeof(uint32), 1, model_list_copy) == 1 &&
                fwrite(&buff, sizeof(char), name_length, model_list_copy) == name_length &&
                fwrite(&bounds.low(), sizeof(Vector3), 1, model_list_copy) == 1 &&
                fwrite(&bounds.high(), sizeof(Vector3), 1, model_list_copy) == 1;
        }

        if (fclose(model_list) != 0)
            success = false;
        if (fclose(model_list_copy) != 0)
            success = false;

        if (!success && remove(destinationPath.c_str()) != 0 && errno != ENOENT)
            std::cout << "Could not remove incomplete output '" << destinationPath << "'." << std::endl;
        return success;
    }
    bool GroupModel_Raw::Read(FILE* rf)
    {
        char blockId[4];
        int blocksize;
        triangles.clear();
        vertexArray.clear();
        delete liquid;
        liquid = nullptr;

        if (!ReadExact(rf, &mogpflags, sizeof(uint32)) || !ReadExact(rf, &GroupWMOID, sizeof(uint32)))
            return false;

        Vector3 vec1, vec2;
        if (!ReadExact(rf, &vec1, sizeof(Vector3)) || !ReadExact(rf, &vec2, sizeof(Vector3)) ||
            !IsFiniteVector(vec1) || !IsFiniteVector(vec2) ||
            vec1.x > vec2.x || vec1.y > vec2.y || vec1.z > vec2.z)
            return false;
        bounds.set(vec1, vec2);

        if (!ReadExact(rf, &liquidflags, sizeof(uint32)))
            return false;

        // will this ever be used? what is it good for anyway??
        uint32 branches;
        if (!ReadExact(rf, blockId, sizeof(blockId)) || memcmp(blockId, "GRP ", sizeof(blockId)) != 0 ||
            !ReadExact(rf, &blocksize, sizeof(int)) || !ReadExact(rf, &branches, sizeof(uint32)))
            return false;

        uint64 const branchBytes = uint64(branches) * sizeof(uint32);
        if (blocksize < 0 || uint64(blocksize) != sizeof(uint32) + branchBytes || !HasRemainingBytes(rf, branchBytes))
            return false;
        for (uint32 b = 0; b < branches; ++b)
        {
            uint32 indexes;
            // indexes for each branch (not used jet)
            if (!ReadExact(rf, &indexes, sizeof(uint32)))
                return false;
        }

        // ---- indexes
        if (!ReadExact(rf, blockId, sizeof(blockId)) || memcmp(blockId, "INDX", sizeof(blockId)) != 0 ||
            !ReadExact(rf, &blocksize, sizeof(int)))
            return false;
        uint32 nindexes;
        if (!ReadExact(rf, &nindexes, sizeof(uint32)))
            return false;

        uint64 const indexBytes = uint64(nindexes) * sizeof(uint16);
        if (blocksize < 0 || uint64(blocksize) != sizeof(uint32) + indexBytes || nindexes % 3 ||
            !HasRemainingBytes(rf, indexBytes) || nindexes > std::vector<uint16>().max_size())
            return false;

        std::vector<uint16> indexArray(nindexes);
        if (nindexes > 0)
        {
            if (!ReadExact(rf, indexArray.data(), std::size_t(indexBytes)))
                return false;
            triangles.reserve(nindexes / 3);
            for (uint32 i = 0; i < nindexes; i += 3)
                triangles.push_back(MeshTriangle(indexArray[i], indexArray[i + 1], indexArray[i + 2]));
        }

        // ---- vectors
        if (!ReadExact(rf, blockId, sizeof(blockId)) || memcmp(blockId, "VERT", sizeof(blockId)) != 0 ||
            !ReadExact(rf, &blocksize, sizeof(int)))
            return false;
        uint32 nvectors;
        if (!ReadExact(rf, &nvectors, sizeof(uint32)))
            return false;

        uint64 const vectorValueCount = uint64(nvectors) * 3;
        uint64 const vectorBytes = vectorValueCount * sizeof(float);
        if (blocksize < 0 || uint64(blocksize) != sizeof(uint32) + vectorBytes ||
            vectorValueCount > std::vector<float>().max_size() || !HasRemainingBytes(rf, vectorBytes))
            return false;

        std::vector<float> vectorArray(static_cast<std::size_t>(vectorValueCount));
        if (nvectors > 0)
        {
            if (!ReadExact(rf, vectorArray.data(), std::size_t(vectorBytes)))
                return false;
            vertexArray.reserve(nvectors);
            for (uint32 i = 0; i < nvectors; ++i)
            {
                Vector3 const vertex(vectorArray.data() + 3 * i);
                if (!IsFiniteVector(vertex))
                    return false;
                vertexArray.push_back(vertex);
            }
        }

        for (MeshTriangle const& triangle : triangles)
            if (triangle.idx0 >= nvectors || triangle.idx1 >= nvectors || triangle.idx2 >= nvectors)
                return false;

        // ----- liquid
        if (liquidflags & 3)
        {
            if (!ReadExact(rf, blockId, sizeof(blockId)) || memcmp(blockId, "LIQU", sizeof(blockId)) != 0 ||
                !ReadExact(rf, &blocksize, sizeof(int)))
                return false;
            uint32 liquidType;
            if (!ReadExact(rf, &liquidType, sizeof(uint32)))
                return false;
            if (liquidflags & 1)
            {
                WMOLiquidHeader hlq;
                if (!ReadExact(rf, &hlq, sizeof(WMOLiquidHeader)) || hlq.xtiles <= 0 || hlq.ytiles <= 0 ||
                    int64(hlq.xverts) != int64(hlq.xtiles) + 1 || int64(hlq.yverts) != int64(hlq.ytiles) + 1 ||
                    !std::isfinite(hlq.pos_x) || !std::isfinite(hlq.pos_y) || !std::isfinite(hlq.pos_z))
                    return false;

                uint64 const vertexCount = uint64(hlq.xverts) * uint64(hlq.yverts);
                uint64 const tileCount = uint64(hlq.xtiles) * uint64(hlq.ytiles);
                uint64 const fixedLiquidBytes = sizeof(uint32) + sizeof(WMOLiquidHeader);
                if (vertexCount > (uint64(INT_MAX) - fixedLiquidBytes) / sizeof(float))
                    return false;
                uint64 const heightBytes = vertexCount * sizeof(float);
                if (tileCount > uint64(INT_MAX) - fixedLiquidBytes - heightBytes)
                    return false;
                uint64 const liquidBytes = fixedLiquidBytes + heightBytes + tileCount;
                if (blocksize < 0 || uint64(blocksize) != liquidBytes ||
                    vertexCount > std::numeric_limits<std::size_t>::max() / sizeof(float) ||
                    tileCount > std::numeric_limits<std::size_t>::max() ||
                    !HasRemainingBytes(rf, heightBytes + tileCount))
                    return false;

                liquid = new WmoLiquid(uint32(hlq.xtiles), uint32(hlq.ytiles),
                    Vector3(hlq.pos_x, hlq.pos_y, hlq.pos_z), liquidType);
                if (!ReadExact(rf, liquid->GetHeightStorage(), std::size_t(heightBytes)) ||
                    !ReadExact(rf, liquid->GetFlagsStorage(), std::size_t(tileCount)))
                    return false;

                for (std::size_t i = 0; i < std::size_t(vertexCount); ++i)
                    if (!std::isfinite(liquid->GetHeightStorage()[i]))
                        return false;
            }
            else
            {
                if (blocksize != int(sizeof(uint32)))
                    return false;
                liquid = new WmoLiquid(0, 0, Vector3::zero(), liquidType);
                liquid->GetHeightStorage()[0] = bounds.high().z;
            }
        }

        return true;
    }

    GroupModel_Raw::~GroupModel_Raw()
    {
        delete liquid;
    }

    bool WorldModel_Raw::Read(char const* path)
    {
        FILE* rf = fopen(path, "rb");
        if (!rf)
        {
            printf("ERROR: Can't open raw model file: %s\n", path);
            return false;
        }

        char ident[9];
        ident[8] = '\0';
        bool succeed = ReadExact(rf, ident, 8) && memcmp(ident, RAW_VMAP_MAGIC, 8) == 0;

        // we have to read one int. This is needed during the export and we have to skip it here
        uint32 tempNVectors = 0;
        if (succeed)
            succeed = ReadExact(rf, &tempNVectors, sizeof(tempNVectors));

        uint32 groups = 0;
        if (succeed)
            succeed = ReadExact(rf, &groups, sizeof(uint32)) && ReadExact(rf, &RootWMOID, sizeof(uint32));

        uint64 remaining = 0;
        constexpr uint64 MinimumRawGroupSize = 72;
        if (succeed)
            succeed = GetRemainingBytes(rf, remaining) && groups <= groupsArray.max_size() &&
                uint64(groups) <= remaining / MinimumRawGroupSize;
        if (succeed)
            groupsArray.resize(groups);
        for (uint32 g = 0; g < groups && succeed; ++g)
            succeed = groupsArray[g].Read(rf);

        if (fclose(rf) != 0)
            succeed = false;
        if (!succeed)
            groupsArray.clear();
        return succeed;
    }
}
