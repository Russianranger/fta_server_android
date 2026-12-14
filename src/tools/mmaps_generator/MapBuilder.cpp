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

#include "MapBuilder.h"
#include <DetourCommon.h>
#include <DetourNavMesh.h>
#include <DetourNavMeshBuilder.h>
#include "IntermediateValues.h"
#include "MapDefines.h"
#include "MapTree.h"
#include "MMapMgr.h"
#include "ModelInstance.h"
#include "PathCommon.h"
#include "StringFormat.h"
#include "VMapMgr2.h"
#include <algorithm>
#include <cerrno>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <initializer_list>
#include <iostream>
#include <memory>
#include <new>

#ifdef _WIN32
#include <Windows.h>
#else
#include <unistd.h>
#endif

namespace
{
    struct FileChunk
    {
        void const* data;
        std::size_t size;
    };

    std::atomic<std::uint64_t> temporaryFileSequence{0};

    std::uint64_t GetProcessIdForTemporaryFile()
    {
#ifdef _WIN32
        return static_cast<std::uint64_t>(GetCurrentProcessId());
#else
        return static_cast<std::uint64_t>(getpid());
#endif
    }

    std::filesystem::path MakeTemporaryPath(std::filesystem::path const& finalPath)
    {
        std::filesystem::path temporaryPath = finalPath;
        temporaryPath += ".tmp." + std::to_string(GetProcessIdForTemporaryFile()) + "." +
            std::to_string(temporaryFileSequence.fetch_add(1));
        return temporaryPath;
    }

    void RemoveTemporaryFile(std::filesystem::path const& path)
    {
        std::error_code error;
        std::filesystem::remove(path, error);
    }

    bool ReplaceFileAtomically(std::filesystem::path const& temporaryPath, std::filesystem::path const& finalPath)
    {
#ifdef _WIN32
        if (MoveFileExW(temporaryPath.c_str(), finalPath.c_str(),
                MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH) != 0)
            return true;

        std::cerr << "Failed replacing " << finalPath.string() << " (Windows error " << GetLastError() << ")\n";
        return false;
#else
        std::error_code error;
        std::filesystem::rename(temporaryPath, finalPath, error);
        if (!error)
            return true;

        std::cerr << "Failed replacing " << finalPath.string() << ": " << error.message() << '\n';
        return false;
#endif
    }

    bool WriteFileAtomically(std::filesystem::path const& finalPath, std::initializer_list<FileChunk> chunks)
    {
        std::filesystem::path const temporaryPath = MakeTemporaryPath(finalPath);
#ifdef _WIN32
        FILE* file = _wfopen(temporaryPath.c_str(), L"wb");
#else
        FILE* file = std::fopen(temporaryPath.c_str(), "wb");
#endif
        if (!file)
        {
            std::cerr << "Failed opening temporary output " << temporaryPath.string() << ": " <<
                std::strerror(errno) << '\n';
            return false;
        }

        bool writeSucceeded = true;
        for (FileChunk const& chunk : chunks)
        {
            if (chunk.size && std::fwrite(chunk.data, 1, chunk.size, file) != chunk.size)
            {
                writeSucceeded = false;
                break;
            }
        }

        if (writeSucceeded && std::fflush(file) != 0)
            writeSucceeded = false;

        if (std::fclose(file) != 0)
            writeSucceeded = false;

        if (!writeSucceeded)
        {
            std::cerr << "Failed writing temporary output " << temporaryPath.string() << '\n';
            RemoveTemporaryFile(temporaryPath);
            return false;
        }

        if (ReplaceFileAtomically(temporaryPath, finalPath))
            return true;

        RemoveTemporaryFile(temporaryPath);
        return false;
    }

    bool RemoveOutputFile(std::filesystem::path const& path)
    {
        std::error_code error;
        std::filesystem::remove(path, error);
        if (!error)
            return true;

        std::cerr << "Failed removing stale output " << path.string() << ": " << error.message() << '\n';
        return false;
    }
}

namespace MMAP
{
    TileBuilder::TileBuilder(MapBuilder* mapBuilder, bool skipLiquid, bool debugOutput, bool startWorker) :
            m_debugOutput(debugOutput),
            m_mapBuilder(mapBuilder),
            m_terrainBuilder(nullptr),
            m_workerThread(),
            m_rcContext(nullptr)
    {
        m_terrainBuilder = new TerrainBuilder(m_mapBuilder->getConfig().DataDirPath(), skipLiquid);
        m_rcContext = new rcContext(false);

        if (startWorker)
            m_workerThread = std::thread(&TileBuilder::WorkerThread, this);
    }

    TileBuilder::~TileBuilder()
    {
        WaitCompletion();

        delete m_terrainBuilder;
        delete m_rcContext;
    }

    void TileBuilder::WaitCompletion()
    {
        if (m_workerThread.joinable())
            m_workerThread.join();
    }

    MapBuilder::MapBuilder(Config* config, int mapid, unsigned int threads, bool force) :
        m_config             (config),
        m_debugOutput        (config->IsDebugOutputEnabled()),
        m_threads            (threads),
        m_skipContinents     (config->ShouldSkipContinents()),
        m_skipJunkMaps       (config->ShouldSkipJunkMaps()),
        m_skipBattlegrounds  (config->ShouldSkipBattlegrounds()),
        m_skipLiquid         (config->ShouldSkipLiquid()),
        m_force              (force),
        m_mapid              (mapid),
        m_totalTiles         (0u),
        m_totalTilesProcessed(0u),
        m_buildFailed        (false),
        m_discoveryFailed    (false),

        _cancelationToken    (false)
    {
        m_terrainBuilder = new TerrainBuilder(config->DataDirPath(), config->ShouldSkipLiquid());

        m_rcContext = new rcContext(false);

        // At least 1 thread is needed
        m_threads = std::max(1u, m_threads);

        discoverTiles();
    }

    /**************************************************************************/
    MapBuilder::~MapBuilder()
    {
        for (auto & m_tile : m_tiles)
        {
            m_tile.m_tiles->clear();
            delete m_tile.m_tiles;
        }

        delete m_terrainBuilder;
        delete m_rcContext;
    }

    /**************************************************************************/
    void MapBuilder::discoverTiles()
    {
        std::vector<std::string> files;
        uint32 mapID, tileX, tileY, tileID, count = 0, fsize = 0;

        printf("Discovering maps... ");
        getDirContents(files, m_config->MapsPath());
        for (auto & file : files)
        {
            mapID = uint32(atoi(file.substr(0, file.size() - 8).c_str()));
            if (std::find(m_tiles.begin(), m_tiles.end(), mapID) == m_tiles.end())
            {
                m_tiles.emplace_back(mapID, new std::set<uint32>);
                count++;
            }
        }

        files.clear();
        getDirContents(files, m_config->VMapsPath(), "*.vmtree");
        for (auto & file : files)
        {
            mapID = uint32(atoi(file.substr(0, file.size() - 7).c_str()));
            if (std::find(m_tiles.begin(), m_tiles.end(), mapID) == m_tiles.end())
            {
                m_tiles.emplace_back(mapID, new std::set<uint32>);
                count++;
            }
        }
        printf("found %u.\n", count);

        count = 0;
        printf("Discovering tiles... ");
        for (auto & m_tile : m_tiles)
        {
            std::set<uint32>* tiles = m_tile.m_tiles;
            mapID = m_tile.m_mapId;

            std::string const vmapFilter = Acore::StringFormat("{:03}*.vmtile", mapID);
            files.clear();
            getDirContents(files, m_config->VMapsPath(), vmapFilter);
            for (auto & file : files)
            {
                fsize = file.size();

                tileY = uint32(atoi(file.substr(fsize - 12, 2).c_str()));
                tileX = uint32(atoi(file.substr(fsize - 9, 2).c_str()));
                tileID = StaticMapTree::packTileID(tileY, tileX);

                tiles->insert(tileID);
                count++;
            }

            std::string const mapFilter = Acore::StringFormat("{:03}*", mapID);
            files.clear();
            getDirContents(files, m_config->MapsPath(), mapFilter);
            for (auto & file : files)
            {
                fsize = file.size();

                tileY = uint32(atoi(file.substr(fsize - 8, 2).c_str()));
                tileX = uint32(atoi(file.substr(fsize - 6, 2).c_str()));
                tileID = StaticMapTree::packTileID(tileX, tileY);

                if (tiles->insert(tileID).second)
                    count++;
            }

            // make sure we process maps which don't have tiles
            if (tiles->empty())
            {
                // convert coord bounds to grid bounds
                uint32 minX, minY, maxX, maxY;
                if (getGridBounds(mapID, minX, minY, maxX, maxY) == MeshDataLoadResult::Error)
                {
                    bool const isRequestedMap = m_mapid >= 0 && uint32(m_mapid) == mapID;
                    bool const isRelevantMap = m_mapid >= 0 ? isRequestedMap : !shouldSkipMap(mapID);
                    if (isRelevantMap)
                    {
                        printf("[Map %03u] Failed to inspect vmap bounds; generation will be blocked.\n", mapID);
                        m_discoveryFailed = true;
                    }
                    else
                        printf("[Map %03u] Failed to inspect vmap bounds, but this map is not part of the requested build.\n", mapID);
                    continue;
                }

                // add all tiles within bounds to tile list.
                for (uint32 i = minX; i <= maxX; ++i)
                    for (uint32 j = minY; j <= maxY; ++j)
                        if (tiles->insert(StaticMapTree::packTileID(i, j)).second)
                            count++;
            }
        }
        printf("found %u.\n\n", count);

        // Calculate tiles to process in total
        for (auto & m_tile : m_tiles)
        {
            if (!shouldSkipMap(m_tile.m_mapId))
                m_totalTiles += m_tile.m_tiles->size();
        }
    }

    /**************************************************************************/
    std::set<uint32>* MapBuilder::getTileList(uint32 mapID)
    {
        TileList::iterator itr = std::find(m_tiles.begin(), m_tiles.end(), mapID);
        if (itr != m_tiles.end())
            return (*itr).m_tiles;

        std::set<uint32>* tiles = new std::set<uint32>();
        m_tiles.emplace_back(mapID, tiles);
        return tiles;
    }

    /**************************************************************************/
    bool MapBuilder::buildMaps(Optional<uint32> mapID)
    {
        printf("Using %u threads to generate mmaps\n", m_threads);

        if (_cancelationToken)
        {
            printf("This MapBuilder has already completed a build and cannot be reused.\n");
            return false;
        }

        m_totalTiles = 0;
        m_totalTilesProcessed = 0;
        m_buildFailed = false;

        if (m_discoveryFailed)
        {
            printf("Map discovery encountered corrupt or unreadable vmap data; no mmaps were generated.\n");
            return false;
        }

        if (mapID)
            m_totalTiles = getTileList(*mapID)->size();
        else
        {
            for (MapTiles const& mapTiles : m_tiles)
                if (!shouldSkipMap(mapTiles.m_mapId))
                    m_totalTiles += mapTiles.m_tiles->size();
        }

        if (!m_totalTiles)
        {
            if (mapID)
                printf("[Map %03u] No source tiles were discovered; nothing can be generated.\n", *mapID);
            else
                printf("No eligible source tiles were discovered; nothing can be generated.\n");
            return false;
        }

        for (unsigned int i = 0; i < m_threads; ++i)
        {
            m_tileBuilders.push_back(new TileBuilder(this, m_skipLiquid, m_debugOutput, true));
        }

        if (mapID)
        {
            buildMap(*mapID);
        }
        else
        {
            // Build all maps if no map id has been specified
            for (TileList::iterator it = m_tiles.begin(); it != m_tiles.end(); ++it)
            {
                if (!shouldSkipMap(it->m_mapId))
                    buildMap(it->m_mapId);
            }
        }

        while (m_totalTilesProcessed.load() < m_totalTiles.load())
        {
            std::this_thread::sleep_for(std::chrono::milliseconds(100));
        }

        _cancelationToken = true;

        _queue.Cancel();

        for (auto& builder : m_tileBuilders)
            delete builder;

        m_tileBuilders.clear();
        return !m_buildFailed;
    }

    /**************************************************************************/
    MeshDataLoadResult MapBuilder::getGridBounds(uint32 mapID, uint32& minX, uint32& minY, uint32& maxX, uint32& maxY) const
    {
        // min and max are initialized to invalid values so the caller iterating the [min, max] range
        // will never enter the loop unless valid min/max values are found
        maxX = 0;
        maxY = 0;
        minX = std::numeric_limits<uint32>::max();
        minY = std::numeric_limits<uint32>::max();

        float bmin[3] = { 0, 0, 0 };
        float bmax[3] = { 0, 0, 0 };
        float lmin[3] = { 0, 0, 0 };
        float lmax[3] = { 0, 0, 0 };
        MeshData meshData;

        // make sure we process maps which don't have tiles
        // initialize the static tree, which loads WDT models
        MeshDataLoadResult const loadResult = m_terrainBuilder->loadVMap(mapID, 64, 64, meshData);
        if (loadResult != MeshDataLoadResult::Loaded)
            return loadResult;

        // get the coord bounds of the model data
        if (meshData.solidVerts.size() + meshData.liquidVerts.size() == 0)
            return MeshDataLoadResult::Empty;

        // get the coord bounds of the model data
        if (meshData.solidVerts.size() && meshData.liquidVerts.size())
        {
            rcCalcBounds(meshData.solidVerts.getCArray(), meshData.solidVerts.size() / 3, bmin, bmax);
            rcCalcBounds(meshData.liquidVerts.getCArray(), meshData.liquidVerts.size() / 3, lmin, lmax);
            rcVmin(bmin, lmin);
            rcVmax(bmax, lmax);
        }
        else if (meshData.solidVerts.size())
            rcCalcBounds(meshData.solidVerts.getCArray(), meshData.solidVerts.size() / 3, bmin, bmax);
        else
            rcCalcBounds(meshData.liquidVerts.getCArray(), meshData.liquidVerts.size() / 3, bmin, bmax);

        // convert coord bounds to grid bounds without allowing corrupt/out-of-world
        // model coordinates to wrap into enormous unsigned tile ranges
        float const rawMaxX = 32.0f - bmin[0] / GRID_SIZE;
        float const rawMaxY = 32.0f - bmin[2] / GRID_SIZE;
        float const rawMinX = 32.0f - bmax[0] / GRID_SIZE;
        float const rawMinY = 32.0f - bmax[2] / GRID_SIZE;
        auto convertGridCoordinate = [](float value, uint32& result)
        {
            if (!std::isfinite(value) || value < -1.0f || value > 65.0f)
                return false;

            result = uint32(std::clamp(value, 0.0f, 63.0f));
            return true;
        };

        if (!convertGridCoordinate(rawMinX, minX) || !convertGridCoordinate(rawMinY, minY) ||
            !convertGridCoordinate(rawMaxX, maxX) || !convertGridCoordinate(rawMaxY, maxY) ||
            minX > maxX || minY > maxY)
        {
            printf("[Map %03u] Global vmap bounds are outside the valid 0..63 tile range.\n", mapID);
            return MeshDataLoadResult::Error;
        }

        return MeshDataLoadResult::Loaded;
    }

    bool MapBuilder::buildMeshFromFile(char* name)
    {
        FILE* file = fopen(name, "rb");
        if (!file)
            return false;

        printf("Building mesh from file\n");
        int tileX, tileY, mapId;
        if (fread(&mapId, sizeof(int), 1, file) != 1)
        {
            fclose(file);
            return false;
        }
        if (fread(&tileX, sizeof(int), 1, file) != 1)
        {
            fclose(file);
            return false;
        }
        if (fread(&tileY, sizeof(int), 1, file) != 1)
        {
            fclose(file);
            return false;
        }

        uint32 verticesCount, indicesCount;
        if (fread(&verticesCount, sizeof(uint32), 1, file) != 1)
        {
            fclose(file);
            return false;
        }

        if (fread(&indicesCount, sizeof(uint32), 1, file) != 1)
        {
            fclose(file);
            return false;
        }

        if (verticesCount % 3 || indicesCount % 3)
        {
            fclose(file);
            return false;
        }

        std::unique_ptr<float[]> verts(new (std::nothrow) float[verticesCount]);
        std::unique_ptr<int[]> inds(new (std::nothrow) int[indicesCount]);
        if (!verts || !inds)
        {
            fclose(file);
            return false;
        }

        if (fread(verts.get(), sizeof(float), verticesCount, file) != verticesCount)
        {
            fclose(file);
            return false;
        }

        if (fread(inds.get(), sizeof(int), indicesCount, file) != indicesCount)
        {
            fclose(file);
            return false;
        }

        if (fclose(file) != 0)
            return false;

        MeshData data;

        for (uint32 i = 0; i < verticesCount; ++i)
            data.solidVerts.append(verts[i]);

        for (uint32 i = 0; i < indicesCount; ++i)
            data.solidTris.append(inds[i]);

        TerrainBuilder::cleanVertices(data.solidVerts, data.solidTris);
        // get bounds of current tile
        float bmin[3], bmax[3];
        getTileBounds(tileX, tileY, data.solidVerts.getCArray(), data.solidVerts.size() / 3, bmin, bmax);

        dtNavMesh* navMesh = nullptr;
        if (!buildNavMesh(mapId, navMesh))
        {
            printf("Failed creating navmesh!              \n");
            return false;
        }

        // build navmesh tile
        TileBuilder tileBuilder = TileBuilder(this, m_skipLiquid, m_debugOutput, false);
        bool const buildSucceeded = tileBuilder.buildMoveMapTile(mapId, tileX, tileY, data, bmin, bmax, navMesh);
        dtFreeNavMesh(navMesh);
        return buildSucceeded;
    }

    /**************************************************************************/
    bool MapBuilder::buildSingleTile(uint32 mapID, uint32 tileX, uint32 tileY)
    {
        dtNavMesh* navMesh = nullptr;
        if (!buildNavMesh(mapID, navMesh))
        {
            printf("Failed creating navmesh!              \n");
            return false;
        }

        /// @todo: delete the old tile as the user clearly wants to rebuild it

        TileBuilder tileBuilder = TileBuilder(this, m_skipLiquid, m_debugOutput, false);
        bool const buildSucceeded = tileBuilder.buildTile(mapID, tileX, tileY, navMesh);
        dtFreeNavMesh(navMesh);
        return buildSucceeded;
    }

    void TileBuilder::WorkerThread()
    {
        while (true)
        {
            TileInfo tileInfo;

            m_mapBuilder->_queue.WaitAndPop(tileInfo);

            if (m_mapBuilder->_cancelationToken)
                return;

            dtNavMesh* navMesh = dtAllocNavMesh();
            if (!navMesh || !dtStatusSucceed(navMesh->init(&tileInfo.m_navMeshParams)))
            {
                printf("[Map %04i] Failed creating navmesh for tile %i,%i !\n", tileInfo.m_mapId, tileInfo.m_tileX, tileInfo.m_tileY);
                dtFreeNavMesh(navMesh);
                m_mapBuilder->m_buildFailed = true;
                ++m_mapBuilder->m_totalTilesProcessed;
                continue;
            }

            if (!buildTile(tileInfo.m_mapId, tileInfo.m_tileX, tileInfo.m_tileY, navMesh))
                m_mapBuilder->m_buildFailed = true;

            dtFreeNavMesh(navMesh);
        }
    }

    /**************************************************************************/
    void MapBuilder::buildMap(uint32 mapID)
    {
        std::set<uint32>* tiles = getTileList(mapID);

        if (!tiles->empty())
        {
            // build navMesh
            dtNavMesh* navMesh = nullptr;
            if (!buildNavMesh(mapID, navMesh))
            {
                printf("[Map %03i] Failed creating navmesh!\n", mapID);
                m_buildFailed = true;
                m_totalTilesProcessed += tiles->size();
                return;
            }

            // now start building mmtiles for each tile
            printf("[Map %03i] We have %u tiles.                          \n", mapID, (unsigned int)tiles->size());
            for (unsigned int tile : *tiles)
            {
                uint32 tileX, tileY;

                // unpack tile coords
                StaticMapTree::unpackTileID(tile, tileX, tileY);

                TileInfo tileInfo;
                tileInfo.m_mapId = mapID;
                tileInfo.m_tileX = tileX;
                tileInfo.m_tileY = tileY;
                memcpy(&tileInfo.m_navMeshParams, navMesh->getParams(), sizeof(dtNavMeshParams));
                _queue.Push(tileInfo);
            }

            dtFreeNavMesh(navMesh);
        }
    }

    /**************************************************************************/
    bool TileBuilder::buildTile(uint32 mapID, uint32 tileX, uint32 tileY, dtNavMesh* navMesh)
    {
        if (shouldSkipTile(mapID, tileX, tileY, navMesh))
        {
            ++m_mapBuilder->m_totalTilesProcessed;
            return true;
        }

        printf("%u%% [Map %04i] Building tile [%02u,%02u]\n", m_mapBuilder->currentPercentageDone(), mapID, tileX, tileY);

        MeshData meshData;

        // get heightmap data
        MeshDataLoadResult const mapResult = m_terrainBuilder->loadMap(mapID, tileX, tileY, meshData);
        if (mapResult == MeshDataLoadResult::Error)
        {
            printf("[Map %04u] Terrain source [%02u,%02u] is corrupt or unreadable; preserving existing mmap output.\n", mapID, tileX, tileY);
            ++m_mapBuilder->m_totalTilesProcessed;
            return false;
        }

        // get model data
        MeshDataLoadResult const vmapResult = m_terrainBuilder->loadVMap(mapID, tileY, tileX, meshData);
        if (vmapResult == MeshDataLoadResult::Error)
        {
            printf("[Map %04u] Vmap source [%02u,%02u] is corrupt or unreadable; preserving existing mmap output.\n", mapID, tileX, tileY);
            ++m_mapBuilder->m_totalTilesProcessed;
            return false;
        }

        if (mapResult == MeshDataLoadResult::NotFound && vmapResult == MeshDataLoadResult::NotFound)
        {
            printf("[Map %04u] No source exists for tile [%02u,%02u]; preserving existing mmap output.\n", mapID, tileX, tileY);
            ++m_mapBuilder->m_totalTilesProcessed;
            return false;
        }

        // if there is no data, give up now
        if (!meshData.solidVerts.size() && !meshData.liquidVerts.size())
        {
            std::filesystem::path const fileName = Acore::StringFormat(
                TILE_FILE_NAME_FORMAT, m_mapBuilder->getConfig().DataDirPath(), mapID, tileY, tileX);
            ++m_mapBuilder->m_totalTilesProcessed;
            return RemoveOutputFile(fileName);
        }

        // remove unused vertices
        TerrainBuilder::cleanVertices(meshData.solidVerts, meshData.solidTris);
        TerrainBuilder::cleanVertices(meshData.liquidVerts, meshData.liquidTris);

        // gather all mesh data for final data check, and bounds calculation
        G3D::Array<float> allVerts;
        allVerts.append(meshData.liquidVerts);
        allVerts.append(meshData.solidVerts);

        if (!allVerts.size())
        {
            std::filesystem::path const fileName = Acore::StringFormat(
                TILE_FILE_NAME_FORMAT, m_mapBuilder->getConfig().DataDirPath(), mapID, tileY, tileX);
            ++m_mapBuilder->m_totalTilesProcessed;
            return RemoveOutputFile(fileName);
        }

        // get bounds of current tile
        float bmin[3], bmax[3];
        m_mapBuilder->getTileBounds(tileX, tileY, allVerts.getCArray(), allVerts.size() / 3, bmin, bmax);
        m_terrainBuilder->loadOffMeshConnections(mapID, tileX, tileY, meshData, m_mapBuilder->getConfig().OffMeshConnections());

        // build navmesh tile
        bool const buildSucceeded = buildMoveMapTile(mapID, tileX, tileY, meshData, bmin, bmax, navMesh);

        ++m_mapBuilder->m_totalTilesProcessed;
        return buildSucceeded;
    }

    /**************************************************************************/
    bool MapBuilder::buildNavMesh(uint32 mapID, dtNavMesh*& navMesh)
    {
        navMesh = nullptr;
        std::set<uint32>* tiles = getTileList(mapID);
        if (tiles->empty())
        {
            printf("[Map %03i] No tiles were discovered for this map.\n", mapID);
            return false;
        }

        // old code for non-statically assigned bitmask sizes:
        ///*** calculate number of bits needed to store tiles & polys ***/
        //int tileBits = dtIlog2(dtNextPow2(tiles->size()));
        //if (tileBits < 1) tileBits = 1;                                     // need at least one bit!
        //int polyBits = sizeof(dtPolyRef)*8 - SALT_MIN_BITS - tileBits;

        int polyBits = DT_POLY_BITS;

        int maxTiles = tiles->size();
        int maxPolysPerTile = 1 << polyBits;

        /***          calculate bounds of map         ***/

        uint32 tileXMin = 64, tileYMin = 64, tileXMax = 0, tileYMax = 0, tileX, tileY;
        for (unsigned int tile : *tiles)
        {
            StaticMapTree::unpackTileID(tile, tileX, tileY);

            if (tileX > tileXMax)
                tileXMax = tileX;
            else if (tileX < tileXMin)
                tileXMin = tileX;

            if (tileY > tileYMax)
                tileYMax = tileY;
            else if (tileY < tileYMin)
                tileYMin = tileY;
        }

        // use Max because '32 - tileX' is negative for values over 32
        float bmin[3], bmax[3];
        getTileBounds(tileXMax, tileYMax, nullptr, 0, bmin, bmax);

        /***       now create the navmesh       ***/

        // navmesh creation params
        dtNavMeshParams navMeshParams;
        memset(&navMeshParams, 0, sizeof(dtNavMeshParams));
        navMeshParams.tileWidth = GRID_SIZE;
        navMeshParams.tileHeight = GRID_SIZE;
        rcVcopy(navMeshParams.orig, bmin);
        navMeshParams.maxTiles = maxTiles;
        navMeshParams.maxPolys = maxPolysPerTile;

        dtNavMesh* candidate = dtAllocNavMesh();
        printf("[Map %03i] Creating navMesh...\n", mapID);
        if (!candidate || !dtStatusSucceed(candidate->init(&navMeshParams)))
        {
            printf("[Map %03i] Failed creating navmesh!                \n", mapID);
            dtFreeNavMesh(candidate);
            return false;
        }

        std::filesystem::path const fileName = Acore::StringFormat(
            MAP_FILE_NAME_FORMAT, m_config->DataDirPath(), mapID);
        if (!WriteFileAtomically(fileName, {{&navMeshParams, sizeof(navMeshParams)}}))
        {
            dtFreeNavMesh(candidate);
            return false;
        }

        navMesh = candidate;
        return true;
    }

    /**************************************************************************/
    bool TileBuilder::buildMoveMapTile(uint32 mapID, uint32 tileX, uint32 tileY,
                                      MeshData& meshData, float bmin[3], float bmax[3],
                                      dtNavMesh* navMesh)
    {
        // console output
        std::string const tileString = Acore::StringFormat("[Map {:03}] [{:02},{:02}]: ", mapID, tileX, tileY);
        printf("%s Building movemap tiles...\n", tileString.c_str());

        std::filesystem::path const fileName = Acore::StringFormat(
            TILE_FILE_NAME_FORMAT, m_mapBuilder->getConfig().DataDirPath(), mapID, tileY, tileX);

        IntermediateValues iv;

        float* tVerts = meshData.solidVerts.getCArray();
        int tVertCount = meshData.solidVerts.size() / 3;
        int* tTris = meshData.solidTris.getCArray();
        int tTriCount = meshData.solidTris.size() / 3;

        float* lVerts = meshData.liquidVerts.getCArray();
        int lVertCount = meshData.liquidVerts.size() / 3;
        int* lTris = meshData.liquidTris.getCArray();
        int lTriCount = meshData.liquidTris.size() / 3;
        uint8* lTriFlags = meshData.liquidType.getCArray();

        ResolvedMeshConfig cfg = m_mapBuilder->getConfig().GetConfigForTile(mapID, tileX, tileY);
        int tilesPerMap = cfg.tilesPerMapEdge;
        float baseUnitDim = cfg.baseUnitDim;

        rcConfig config = m_mapBuilder->getRecastConfig(cfg, bmin, bmax);

        // this sets the dimensions of the heightfield - should maybe happen before border padding
        rcCalcGridSize(config.bmin, config.bmax, config.cs, &config.width, &config.height);

        std::size_t const tileCount = static_cast<std::size_t>(tilesPerMap) * tilesPerMap;
        std::unique_ptr<Tile[]> tiles(new (std::nothrow) Tile[tileCount]);
        std::unique_ptr<rcPolyMesh*[]> pmmerge(new (std::nothrow) rcPolyMesh*[tileCount] {});
        std::unique_ptr<rcPolyMeshDetail*[]> dmmerge(new (std::nothrow) rcPolyMeshDetail*[tileCount] {});
        if (!tiles || !pmmerge || !dmmerge)
        {
            printf("%s Failed allocating tile merge storage!\n", tileString.c_str());
            return false;
        }

        // Initialize per tile config.
        rcConfig tileCfg = config;
        tileCfg.width = config.tileSize + config.borderSize * 2;
        tileCfg.height = config.tileSize + config.borderSize * 2;

        int nmerge = 0;
        bool internalFailure = false;

        // build all tiles
        for (int y = 0; y < tilesPerMap && !internalFailure; ++y)
        {
            for (int x = 0; x < tilesPerMap; ++x)
            {
                Tile& tile = tiles[x + y * tilesPerMap];

                // Calculate the per tile bounding box.
                tileCfg.bmin[0] = config.bmin[0] + x * float(config.tileSize * config.cs);
                tileCfg.bmin[2] = config.bmin[2] + y * float(config.tileSize * config.cs);
                tileCfg.bmax[0] = config.bmin[0] + (x + 1) * float(config.tileSize * config.cs);
                tileCfg.bmax[2] = config.bmin[2] + (y + 1) * float(config.tileSize * config.cs);

                tileCfg.bmin[0] -= tileCfg.borderSize * tileCfg.cs;
                tileCfg.bmin[2] -= tileCfg.borderSize * tileCfg.cs;
                tileCfg.bmax[0] += tileCfg.borderSize * tileCfg.cs;
                tileCfg.bmax[2] += tileCfg.borderSize * tileCfg.cs;

                // build heightfield
                tile.solid = rcAllocHeightfield();
                if (!tile.solid || !rcCreateHeightfield(m_rcContext, *tile.solid, tileCfg.width, tileCfg.height, tileCfg.bmin, tileCfg.bmax, tileCfg.cs, tileCfg.ch))
                {
                    printf("%s Failed building heightfield!            \n", tileString.c_str());
                    internalFailure = true;
                    break;
                }

                // mark all walkable tiles, both liquids and solids
                if (tTriCount)
                {
                    std::unique_ptr<unsigned char[]> triFlags(new (std::nothrow) unsigned char[tTriCount]);
                    if (!triFlags)
                    {
                        printf("%s Failed allocating triangle flags!\n", tileString.c_str());
                        internalFailure = true;
                        break;
                    }

                    memset(triFlags.get(), NAV_GROUND, tTriCount * sizeof(unsigned char));
                    rcClearUnwalkableTriangles(m_rcContext, tileCfg.walkableSlopeAngle, tVerts, tVertCount,
                        tTris, tTriCount, triFlags.get());
                    if (!rcRasterizeTriangles(m_rcContext, tVerts, tVertCount, tTris, triFlags.get(), tTriCount,
                            *tile.solid, config.walkableClimb))
                    {
                        printf("%s Failed rasterizing terrain triangles!\n", tileString.c_str());
                        internalFailure = true;
                        break;
                    }
                }

                rcFilterLowHangingWalkableObstacles(m_rcContext, config.walkableClimb, *tile.solid);
                rcFilterLedgeSpans(m_rcContext, tileCfg.walkableHeight, tileCfg.walkableClimb, *tile.solid);
                rcFilterWalkableLowHeightSpans(m_rcContext, tileCfg.walkableHeight, *tile.solid);

                // add liquid triangles
                if (lTriCount && !rcRasterizeTriangles(m_rcContext, lVerts, lVertCount, lTris, lTriFlags,
                        lTriCount, *tile.solid, config.walkableClimb))
                {
                    printf("%s Failed rasterizing liquid triangles!\n", tileString.c_str());
                    internalFailure = true;
                    break;
                }

                // compact heightfield spans
                tile.chf = rcAllocCompactHeightfield();
                if (!tile.chf || !rcBuildCompactHeightfield(m_rcContext, tileCfg.walkableHeight, tileCfg.walkableClimb, *tile.solid, *tile.chf))
                {
                    printf("%s Failed compacting heightfield!            \n", tileString.c_str());
                    internalFailure = true;
                    break;
                }

                // build polymesh intermediates
                if (!rcErodeWalkableArea(m_rcContext, config.walkableRadius, *tile.chf))
                {
                    printf("%s Failed eroding area!                    \n", tileString.c_str());
                    internalFailure = true;
                    break;
                }

                if (!rcBuildDistanceField(m_rcContext, *tile.chf))
                {
                    printf("%s Failed building distance field!         \n", tileString.c_str());
                    internalFailure = true;
                    break;
                }

                if (!rcBuildRegions(m_rcContext, *tile.chf, tileCfg.borderSize, tileCfg.minRegionArea, tileCfg.mergeRegionArea))
                {
                    printf("%s Failed building regions!                \n", tileString.c_str());
                    internalFailure = true;
                    break;
                }

                tile.cset = rcAllocContourSet();
                if (!tile.cset || !rcBuildContours(m_rcContext, *tile.chf, tileCfg.maxSimplificationError, tileCfg.maxEdgeLen, *tile.cset))
                {
                    printf("%s Failed building contours!               \n", tileString.c_str());
                    internalFailure = true;
                    break;
                }

                // build polymesh
                tile.pmesh = rcAllocPolyMesh();
                if (!tile.pmesh || !rcBuildPolyMesh(m_rcContext, *tile.cset, tileCfg.maxVertsPerPoly, *tile.pmesh))
                {
                    printf("%s Failed building polymesh!               \n", tileString.c_str());
                    internalFailure = true;
                    break;
                }

                tile.dmesh = rcAllocPolyMeshDetail();
                if (!tile.dmesh || !rcBuildPolyMeshDetail(m_rcContext, *tile.pmesh, *tile.chf, tileCfg.detailSampleDist, tileCfg.detailSampleMaxError, *tile.dmesh))
                {
                    printf("%s Failed building polymesh detail!        \n", tileString.c_str());
                    internalFailure = true;
                    break;
                }

                // free those up
                // we may want to keep them in the future for debug
                // but right now, we don't have the code to merge them
                rcFreeHeightField(tile.solid);
                tile.solid = nullptr;
                rcFreeCompactHeightfield(tile.chf);
                tile.chf = nullptr;
                rcFreeContourSet(tile.cset);
                tile.cset = nullptr;

                pmmerge[nmerge] = tile.pmesh;
                dmmerge[nmerge] = tile.dmesh;
                nmerge++;
            }
        }

        if (internalFailure)
            return false;

        if (!nmerge)
            return RemoveOutputFile(fileName);

        iv.polyMesh = rcAllocPolyMesh();
        if (!iv.polyMesh)
        {
            printf("%s alloc iv.polyMesh FAILED!\n", tileString.c_str());
            return false;
        }
        if (!rcMergePolyMeshes(m_rcContext, pmmerge.get(), nmerge, *iv.polyMesh))
        {
            printf("%s Failed merging polymeshes!\n", tileString.c_str());
            return false;
        }

        iv.polyMeshDetail = rcAllocPolyMeshDetail();
        if (!iv.polyMeshDetail)
        {
            printf("%s alloc m_dmesh FAILED!\n", tileString.c_str());
            return false;
        }
        if (!rcMergePolyMeshDetails(m_rcContext, dmmerge.get(), nmerge, *iv.polyMeshDetail))
        {
            printf("%s Failed merging polymesh details!\n", tileString.c_str());
            return false;
        }

        // set polygons as walkable
        /// @todo: special flags for DYNAMIC polygons, ie surfaces that can be turned on and off
        for (int i = 0; i < iv.polyMesh->npolys; ++i)
            if (iv.polyMesh->areas[i] & RC_WALKABLE_AREA)
                iv.polyMesh->flags[i] = iv.polyMesh->areas[i];

        // setup mesh parameters
        dtNavMeshCreateParams params;
        memset(&params, 0, sizeof(params));
        params.verts = iv.polyMesh->verts;
        params.vertCount = iv.polyMesh->nverts;
        params.polys = iv.polyMesh->polys;
        params.polyAreas = iv.polyMesh->areas;
        params.polyFlags = iv.polyMesh->flags;
        params.polyCount = iv.polyMesh->npolys;
        params.nvp = iv.polyMesh->nvp;
        params.detailMeshes = iv.polyMeshDetail->meshes;
        params.detailVerts = iv.polyMeshDetail->verts;
        params.detailVertsCount = iv.polyMeshDetail->nverts;
        params.detailTris = iv.polyMeshDetail->tris;
        params.detailTriCount = iv.polyMeshDetail->ntris;

        params.offMeshConVerts = meshData.offMeshConnections.getCArray();
        params.offMeshConCount = meshData.offMeshConnections.size() / 6;
        params.offMeshConRad = meshData.offMeshConnectionRads.getCArray();
        params.offMeshConDir = meshData.offMeshConnectionDirs.getCArray();
        params.offMeshConAreas = meshData.offMeshConnectionsAreas.getCArray();
        params.offMeshConFlags = meshData.offMeshConnectionsFlags.getCArray();

        params.walkableHeight = baseUnitDim * config.walkableHeight;  // agent height
        params.walkableRadius = baseUnitDim * config.walkableRadius;  // agent radius
        params.walkableClimb = baseUnitDim * config.walkableClimb;    // keep less that walkableHeight (aka agent height)!
        params.tileX = (((bmin[0] + bmax[0]) / 2) - navMesh->getParams()->orig[0]) / GRID_SIZE;
        params.tileY = (((bmin[2] + bmax[2]) / 2) - navMesh->getParams()->orig[2]) / GRID_SIZE;
        rcVcopy(params.bmin, bmin);
        rcVcopy(params.bmax, bmax);
        params.cs = config.cs;
        params.ch = config.ch;
        params.tileLayer = 0;
        params.buildBvTree = true;

        // will hold final navmesh
        unsigned char* navData = nullptr;
        int navDataSize = 0;
        bool buildSucceeded = false;
        bool emptyOutput = false;

        do
        {
            // these values are checked within dtCreateNavMeshData - handle them here
            // so we have a clear error message
            if (params.nvp > DT_VERTS_PER_POLYGON)
            {
                printf("%s Invalid verts-per-polygon value!        \n", tileString.c_str());
                break;
            }
            if (params.vertCount >= 0xffff)
            {
                printf("%s Too many vertices! %d out of %d!        \n", tileString.c_str(), params.vertCount, 0xffff);
                break;
            }
            if (!params.vertCount || !params.verts)
            {
                // occurs mostly when adjacent tiles have models
                // loaded but those models don't span into this tile

                // message is an annoyance
                printf("%sNo vertices to build tile!              \n", tileString.c_str());
                emptyOutput = true;
                break;
            }
            if (!params.polyCount || !params.polys)
            {
                // we have flat tiles with no actual geometry - don't build those, its useless
                // keep in mind that we do output those into debug info
                printf("%s No polygons to build on tile!              \n", tileString.c_str());
                emptyOutput = true;
                break;
            }
            if (!params.detailMeshes || !params.detailVerts || !params.detailTris)
            {
                printf("%s No detail mesh to build tile!           \n", tileString.c_str());
                break;
            }

            printf("%s Building navmesh tile...\n", tileString.c_str());
            if (!dtCreateNavMeshData(&params, &navData, &navDataSize))
            {
                printf("%s Failed building navmesh tile!           \n", tileString.c_str());
                break;
            }

            dtTileRef tileRef = 0;
            printf("%s Adding tile to navmesh...\n", tileString.c_str());
            // DT_TILE_FREE_DATA tells detour to unallocate memory when the tile
            // is removed via removeTile()
            dtStatus const dtResult = navMesh->addTile(navData, navDataSize, DT_TILE_FREE_DATA, 0, &tileRef);
            if (!dtStatusSucceed(dtResult))
            {
                printf("%s Failed adding tile to navmesh!           \n", tileString.c_str());
                dtFree(navData);
                break;
            }
            if (!tileRef)
            {
                printf("%s Navmesh accepted tile without returning a reference!\n", tileString.c_str());
                break;
            }

            printf("%s Writing to file...\n", tileString.c_str());

            MmapTileHeader header;
            header.usesLiquids = m_terrainBuilder->usesLiquids();
            header.size = uint32(navDataSize);
            header.recastConfig = cfg.toMMAPTileRecastConfig();
            buildSucceeded = WriteFileAtomically(fileName,
                {{&header, sizeof(header)}, {navData, static_cast<std::size_t>(navDataSize)}});

            if (!dtStatusSucceed(navMesh->removeTile(tileRef, nullptr, nullptr)))
            {
                printf("%s Warning: failed removing completed tile from temporary navmesh; "
                       "the written tile remains valid.\n", tileString.c_str());
            }
        } while (false);

        if (m_debugOutput)
        {
            // restore padding so that the debug visualization is correct
            for (int i = 0; i < iv.polyMesh->nverts; ++i)
            {
                unsigned short* v = &iv.polyMesh->verts[i * 3];
                v[0] += (unsigned short)config.borderSize;
                v[2] += (unsigned short)config.borderSize;
            }

            iv.generateObjFile(m_mapBuilder->getConfig().DataDirPath(), mapID, tileX, tileY, meshData);
            iv.writeIV(m_mapBuilder->getConfig().DataDirPath(), mapID, tileX, tileY);
        }

        if (emptyOutput)
            return RemoveOutputFile(fileName);

        return buildSucceeded;
    }

    /**************************************************************************/
    void MapBuilder::getTileBounds(uint32 tileX, uint32 tileY, float* verts, int vertCount, float* bmin, float* bmax) const
    {
        // this is for elevation
        if (verts && vertCount)
            rcCalcBounds(verts, vertCount, bmin, bmax);
        else
        {
            bmin[1] = FLT_MIN;
            bmax[1] = FLT_MAX;
        }

        // this is for width and depth
        bmax[0] = (32 - int(tileX)) * GRID_SIZE;
        bmax[2] = (32 - int(tileY)) * GRID_SIZE;
        bmin[0] = bmax[0] - GRID_SIZE;
        bmin[2] = bmax[2] - GRID_SIZE;
    }

    /**************************************************************************/
    bool MapBuilder::shouldSkipMap(uint32 mapID) const
    {
        if (m_mapid >= 0)
            return static_cast<uint32>(m_mapid) != mapID;

        if (m_skipContinents)
            if (isContinentMap(mapID))
                return true;

        if (m_skipJunkMaps)
            switch (mapID)
            {
                case 13:    // test.wdt
                case 25:    // ScottTest.wdt
                case 29:    // Test.wdt
                case 42:    // Colin.wdt
                case 451:   // development.wdt
                case 573:   // ExteriorTest.wdt
                case 597:   // CraigTest.wdt
                case 605:   // development_nonweighted.wdt
                case 606:   // QA_DVD.wdt
                    return true;
                default:
                    if (isTransportMap(mapID))
                        return true;
                    break;
            }

        if (m_skipBattlegrounds)
            switch (mapID)
            {
                case 30:    // AV
                case 37:    // ?
                case 489:   // WSG
                case 529:   // AB
                case 566:   // EotS
                case 607:   // SotA
                case 628:   // IoC
                    return true;
                default:
                    break;
            }

        return false;
    }

    /**************************************************************************/
    bool MapBuilder::isTransportMap(uint32 mapID) const
    {
        switch (mapID)
        {
            // transport maps
            case 582:
            case 584:
            case 586:
            case 587:
            case 588:
            case 589:
            case 590:
            case 591:
            case 592:
            case 593:
            case 594:
            case 596:
            case 610:
            case 612:
            case 613:
            case 614:
            case 620:
            case 621:
            case 622:
            case 623:
            case 641:
            case 642:
            case 647:
            case 672:
            case 673:
            case 712:
            case 713:
            case 718:
                return true;
            default:
                return false;
        }
    }

    bool MapBuilder::isContinentMap(uint32 mapID) const
    {
        switch (mapID)
        {
            case 0:
            case 1:
            case 530:
            case 571:
                return true;
            default:
                return false;
        }
    }

    /**************************************************************************/
    bool TileBuilder::shouldSkipTile(uint32 mapID, uint32 tileX, uint32 tileY, dtNavMesh const* navMesh) const
    {
        if (m_mapBuilder->m_force)
            return false;

        const std::string fileName = Acore::StringFormat(
            TILE_FILE_NAME_FORMAT,
            m_mapBuilder->getConfig().DataDirPath(),
            mapID, tileY, tileX
        );

        FILE* file = fopen(fileName.c_str(), "rb");
        if (!file)
            return false;

        MmapTileHeader header;
        int count = fread(&header, sizeof(MmapTileHeader), 1, file);
        dtMeshHeader detourHeader{};
        int detourHeaderCount = 0;
        if (count == 1 && header.size >= sizeof(dtMeshHeader))
            detourHeaderCount = fread(&detourHeader, sizeof(dtMeshHeader), 1, file);
        bool const closeSucceeded = fclose(file) == 0;
        if (count != 1 || detourHeaderCount != 1 || !closeSucceeded)
            return false;

        if (header.mmapMagic != MMAP_MAGIC || header.dtVersion != uint32(DT_NAVMESH_VERSION))
            return false;

        if (header.mmapVersion != MMAP_VERSION)
            return false;

        if (!navMesh || detourHeader.magic != DT_NAVMESH_MAGIC ||
            detourHeader.version != DT_NAVMESH_VERSION || detourHeader.polyCount <= 0)
            return false;

        float bmin[3];
        float bmax[3];
        m_mapBuilder->getTileBounds(tileX, tileY, nullptr, 0, bmin, bmax);
        int const expectedTileX = static_cast<int>((((bmin[0] + bmax[0]) / 2.0f) - navMesh->getParams()->orig[0]) / GRID_SIZE);
        int const expectedTileY = static_cast<int>((((bmin[2] + bmax[2]) / 2.0f) - navMesh->getParams()->orig[2]) / GRID_SIZE);
        if (detourHeader.x != expectedTileX || detourHeader.y != expectedTileY)
            return false;

        std::error_code fileSizeError;
        std::uintmax_t const fileSize = std::filesystem::file_size(fileName, fileSizeError);
        if (fileSizeError || fileSize < sizeof(MmapTileHeader) || !header.size ||
            header.size != fileSize - sizeof(MmapTileHeader))
            return false;

        if (header.usesLiquids != static_cast<char>(m_terrainBuilder->usesLiquids()))
            return false;

        const auto desiredRecastConfig = m_mapBuilder->getConfig().GetConfigForTile(mapID, tileX, tileY).toMMAPTileRecastConfig();
        return header.recastConfig == desiredRecastConfig;
    }

    rcConfig MapBuilder::getRecastConfig(ResolvedMeshConfig const& cfg, float bmin[3], float bmax[3]) const
    {
        rcConfig config;
        memset(&config, 0, sizeof(rcConfig));

        rcVcopy(config.bmin, bmin);
        rcVcopy(config.bmax, bmax);

        config.maxVertsPerPoly = DT_VERTS_PER_POLYGON;
        config.cs = cfg.cellSizeHorizontal;
        config.ch = cfg.cellSizeVertical;
        config.walkableSlopeAngle = cfg.walkableSlopeAngle;
        config.tileSize = cfg.vertexPerTileEdge;
        config.walkableRadius = cfg.walkableRadius;
        config.borderSize = cfg.walkableRadius + 3;
        config.maxEdgeLen = cfg.vertexPerTileEdge + 1;              // anything bigger than tileSize
        config.walkableHeight = cfg.walkableHeight;
        config.walkableClimb = cfg.walkableClimb;
        config.minRegionArea = rcSqr(60);
        config.mergeRegionArea = rcSqr(50);
        config.maxSimplificationError = cfg.maxSimplificationError; // eliminates most jagged edges (tiny polygons)
        config.detailSampleDist = config.cs * 16;
        config.detailSampleMaxError = config.ch * 1;
        return config;
    }

    /**************************************************************************/
    uint32 MapBuilder::percentageDone(uint32 totalTiles, uint32 totalTilesBuilt) const
    {
        if (totalTiles)
            return totalTilesBuilt * 100 / totalTiles;

        return 0;
    }

    uint32 MapBuilder::currentPercentageDone() const
    {
        return percentageDone(m_totalTiles, m_totalTilesProcessed);
    }
}
