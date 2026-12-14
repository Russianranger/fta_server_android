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

#include "TerrainBuilder.h"
#include "MapBuilder.h"
#include "MapDefines.h"
#include "MapTree.h"
#include "ModelInstance.h"
#include "PathCommon.h"
#include "VMapMgr2.h"
#include <array>
#include <cerrno>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <limits>
#include <system_error>
#include <vector>
#include <map>

#include "StringFormat.h"

// ******************************************
// Map file format defines
// ******************************************
struct map_fileheader
{
    uint32 mapMagic;
    uint32 versionMagic;
    uint32 buildMagic;
    uint32 areaMapOffset;
    uint32 areaMapSize;
    uint32 heightMapOffset;
    uint32 heightMapSize;
    uint32 liquidMapOffset;
    uint32 liquidMapSize;
    uint32 holesOffset;
    uint32 holesSize;
};

#define MAP_HEIGHT_NO_HEIGHT  0x0001
#define MAP_HEIGHT_AS_INT16   0x0002
#define MAP_HEIGHT_AS_INT8    0x0004
#define MAP_HEIGHT_HAS_FLIGHT_BOUNDS 0x0008

struct map_heightHeader
{
    uint32 fourcc;
    uint32 flags;
    float  gridHeight;
    float  gridMaxHeight;
};

#define MAP_LIQUID_NO_TYPE    0x0001
#define MAP_LIQUID_NO_HEIGHT  0x0002

struct map_liquidHeader
{
    uint32 fourcc;
    uint8 flags;
    uint8 liquidFlags;
    uint16 liquidType;
    uint8  offsetX;
    uint8  offsetY;
    uint8  width;
    uint8  height;
    float  liquidLevel;
};

#define MAP_LIQUID_TYPE_NO_WATER    0x00
#define MAP_LIQUID_TYPE_WATER       0x01
#define MAP_LIQUID_TYPE_OCEAN       0x02
#define MAP_LIQUID_TYPE_MAGMA       0x04
#define MAP_LIQUID_TYPE_SLIME       0x08
#define MAP_LIQUID_TYPE_DARK_WATER  0x10

namespace MMAP
{
    static char const* const MAP_FILE_NAME_FORMAT  = "{}/{:03}{:02}{:02}.map";

    constexpr uint32 MakeFourCC(char a, char b, char c, char d)
    {
        return uint32(uint8(a)) | (uint32(uint8(b)) << 8) | (uint32(uint8(c)) << 16) | (uint32(uint8(d)) << 24);
    }

    uint32 const MAP_MAGIC = MakeFourCC('M', 'A', 'P', 'S');
    uint32 const MAP_VERSION_MAGIC = 9;
    uint32 const MAP_HEIGHT_MAGIC = MakeFourCC('M', 'H', 'G', 'T');
    uint32 const MAP_LIQUID_MAGIC = MakeFourCC('M', 'L', 'I', 'Q');

    TerrainBuilder::TerrainBuilder(std::string const& dataDirPath, bool skipLiquid) :
                m_skipLiquid (skipLiquid),
                m_mapsPath((std::filesystem::path(dataDirPath) / "maps").string()),
                m_vmapsPath((std::filesystem::path(dataDirPath) / "vmaps").string())
    {
    }

    TerrainBuilder::~TerrainBuilder() = default;

    /**************************************************************************/
    void TerrainBuilder::getLoopVars(Spot portion, int& loopStart, int& loopEnd, int& loopInc)
    {
        switch (portion)
        {
            case ENTIRE:
                loopStart = 0;
                loopEnd = V8_SIZE_SQ;
                loopInc = 1;
                break;
            case TOP:
                loopStart = 0;
                loopEnd = V8_SIZE;
                loopInc = 1;
                break;
            case LEFT:
                loopStart = 0;
                loopEnd = V8_SIZE_SQ - V8_SIZE + 1;
                loopInc = V8_SIZE;
                break;
            case RIGHT:
                loopStart = V8_SIZE - 1;
                loopEnd = V8_SIZE_SQ;
                loopInc = V8_SIZE;
                break;
            case BOTTOM:
                loopStart = V8_SIZE_SQ - V8_SIZE;
                loopEnd = V8_SIZE_SQ;
                loopInc = 1;
                break;
        }
    }

    /**************************************************************************/
    MeshDataLoadResult TerrainBuilder::loadMap(uint32 mapID, uint32 tileX, uint32 tileY, MeshData& meshData)
    {
        MeshDataLoadResult const result = loadMap(mapID, tileX, tileY, meshData, ENTIRE);
        if (result != MeshDataLoadResult::Loaded)
            return result;

        auto loadNeighbor = [&](uint32 neighborX, uint32 neighborY, Spot portion)
        {
            return loadMap(mapID, neighborX, neighborY, meshData, portion) != MeshDataLoadResult::Error;
        };

        if ((tileX < 63 && !loadNeighbor(tileX + 1, tileY, LEFT)) ||
            (tileX > 0 && !loadNeighbor(tileX - 1, tileY, RIGHT)) ||
            (tileY < 63 && !loadNeighbor(tileX, tileY + 1, TOP)) ||
            (tileY > 0 && !loadNeighbor(tileX, tileY - 1, BOTTOM)))
            return MeshDataLoadResult::Error;

        return MeshDataLoadResult::Loaded;
    }

    /**************************************************************************/
    MeshDataLoadResult TerrainBuilder::loadMap(uint32 mapID, uint32 tileX, uint32 tileY, MeshData& meshData, Spot portion)
    {
        const std::string mapFileName = Acore::StringFormat(
            MAP_FILE_NAME_FORMAT,
            m_mapsPath,
            mapID, tileY, tileX
        );

        errno = 0;
        FILE* mapFile = fopen(mapFileName.c_str(), "rb");
        if (!mapFile)
        {
            if (errno == ENOENT)
                return MeshDataLoadResult::NotFound;

            printf("TerrainBuilder::loadMap: Could not open %s: %s\n", mapFileName.c_str(), std::strerror(errno));
            return MeshDataLoadResult::Error;
        }

        auto fail = [&](char const* reason)
        {
            printf("TerrainBuilder::loadMap: %s: %s\n", mapFileName.c_str(), reason);
            if (mapFile && fclose(mapFile) != 0)
                printf("TerrainBuilder::loadMap: Failed to close %s after an error.\n", mapFileName.c_str());
            mapFile = nullptr;
            return MeshDataLoadResult::Error;
        };

        map_fileheader fheader{};
        if (fread(&fheader, sizeof(map_fileheader), 1, mapFile) != 1 ||
            fheader.mapMagic != MAP_MAGIC || fheader.versionMagic != MAP_VERSION_MAGIC)
            return fail("invalid or truncated map header; please extract new .map files");

        if (fseek(mapFile, 0, SEEK_END) != 0)
            return fail("could not seek to the end of the map file");

        long const fileSizeResult = ftell(mapFile);
        if (fileSizeResult < 0)
            return fail("could not determine the map file size");

        uint64 const fileSize = uint64(fileSizeResult);
        auto validChunkRange = [fileSize](uint32 offset, uint32 size)
        {
            uint64 const begin = offset;
            uint64 const end = begin + uint64(size);
            return begin >= sizeof(map_fileheader) && size != 0 && end >= begin && end <= fileSize;
        };

        if (!validChunkRange(fheader.areaMapOffset, fheader.areaMapSize))
            return fail("area chunk range is outside the map file");

        if (fheader.heightMapSize < sizeof(map_heightHeader) ||
            !validChunkRange(fheader.heightMapOffset, fheader.heightMapSize))
            return fail("MHGT chunk range is outside the map file");

        uint64 const expectedHeightOffset = uint64(fheader.areaMapOffset) + uint64(fheader.areaMapSize);
        if (fheader.heightMapOffset != expectedHeightOffset)
            return fail("MHGT chunk does not immediately follow the area chunk");

        if ((fheader.liquidMapOffset == 0) != (fheader.liquidMapSize == 0))
            return fail("MLIQ chunk offset and size disagree");

        if (fheader.liquidMapOffset && !validChunkRange(fheader.liquidMapOffset, fheader.liquidMapSize))
            return fail("MLIQ chunk range is outside the map file");

        uint64 const heightMapEnd = uint64(fheader.heightMapOffset) + uint64(fheader.heightMapSize);
        if (fheader.liquidMapOffset && fheader.liquidMapOffset != heightMapEnd)
            return fail("MLIQ chunk does not immediately follow the MHGT chunk");

        if ((fheader.holesOffset == 0) != (fheader.holesSize == 0))
            return fail("holes chunk offset and size disagree");

        if (fheader.holesSize &&
            (fheader.holesSize != sizeof(uint16[16][16]) || !validChunkRange(fheader.holesOffset, fheader.holesSize)))
            return fail("holes chunk range or size is invalid");

        uint64 const expectedHolesOffset = fheader.liquidMapOffset ?
            uint64(fheader.liquidMapOffset) + uint64(fheader.liquidMapSize) : heightMapEnd;
        if (fheader.holesSize && fheader.holesOffset != expectedHolesOffset)
            return fail("holes chunk does not immediately follow the preceding map chunk");

        map_heightHeader hheader{};
        if (fseek(mapFile, fheader.heightMapOffset, SEEK_SET) != 0 ||
            fread(&hheader, sizeof(map_heightHeader), 1, mapFile) != 1 ||
            hheader.fourcc != MAP_HEIGHT_MAGIC)
            return fail("invalid or truncated MHGT chunk");

        if ((hheader.flags & MAP_HEIGHT_AS_INT8) && (hheader.flags & MAP_HEIGHT_AS_INT16))
            return fail("MHGT chunk requests both 8-bit and 16-bit height storage");

        uint32 const knownHeightFlags = MAP_HEIGHT_NO_HEIGHT | MAP_HEIGHT_AS_INT16 |
            MAP_HEIGHT_AS_INT8 | MAP_HEIGHT_HAS_FLIGHT_BOUNDS;
        if (hheader.flags & ~knownHeightFlags)
            return fail("MHGT chunk contains unsupported flags");

        if ((hheader.flags & MAP_HEIGHT_NO_HEIGHT) &&
            (hheader.flags & (MAP_HEIGHT_AS_INT8 | MAP_HEIGHT_AS_INT16)))
            return fail("flat MHGT chunk also requests packed height storage");

        if (!std::isfinite(hheader.gridHeight) || !std::isfinite(hheader.gridMaxHeight))
            return fail("MHGT chunk contains a non-finite height");

        if (hheader.gridMaxHeight < hheader.gridHeight)
            return fail("MHGT maximum height is below its minimum height");

        uint64 expectedHeightMapSize = sizeof(map_heightHeader);
        if (!(hheader.flags & MAP_HEIGHT_NO_HEIGHT))
        {
            uint64 const heightSampleCount = uint64(V9_SIZE_SQ) + uint64(V8_SIZE_SQ);
            if (hheader.flags & MAP_HEIGHT_AS_INT8)
                expectedHeightMapSize += heightSampleCount * sizeof(uint8);
            else if (hheader.flags & MAP_HEIGHT_AS_INT16)
                expectedHeightMapSize += heightSampleCount * sizeof(uint16);
            else
                expectedHeightMapSize += heightSampleCount * sizeof(float);
        }

        if (hheader.flags & MAP_HEIGHT_HAS_FLIGHT_BOUNDS)
            expectedHeightMapSize += 2 * 3 * 3 * sizeof(int16);

        if (expectedHeightMapSize != fheader.heightMapSize)
            return fail("MHGT chunk size does not match its storage flags");

        bool const haveTerrain = true;
        bool const haveLiquid = fheader.liquidMapOffset && !m_skipLiquid;

        // data used later
        uint16 holes[16][16]{};
        uint16 liquid_entry[16][16]{};
        uint8 liquid_flags[16][16]{};
        G3D::Array<int> ltriangles;
        G3D::Array<int> ttriangles;
        size_t const initialSolidTriangleCount = meshData.solidTris.size();
        size_t const initialLiquidTriangleCount = meshData.liquidTris.size();

        // terrain data
        if (haveTerrain)
        {
            float heightMultiplier = 0.0f;
            std::array<float, V9_SIZE_SQ> V9{};
            std::array<float, V8_SIZE_SQ> V8{};

            if (hheader.flags & MAP_HEIGHT_NO_HEIGHT)
            {
                V9.fill(hheader.gridHeight);
                V8.fill(hheader.gridHeight);
            }
            else if (hheader.flags & MAP_HEIGHT_AS_INT8)
            {
                std::array<uint8, V9_SIZE_SQ> v9{};
                std::array<uint8, V8_SIZE_SQ> v8{};
                if (fread(v9.data(), sizeof(uint8), v9.size(), mapFile) != v9.size() ||
                    fread(v8.data(), sizeof(uint8), v8.size(), mapFile) != v8.size())
                    return fail("truncated 8-bit terrain height data");

                heightMultiplier = (hheader.gridMaxHeight - hheader.gridHeight) / 255;

                for (int i = 0; i < V9_SIZE_SQ; ++i)
                    V9[i] = float(v9[i]) * heightMultiplier + hheader.gridHeight;

                for (int i = 0; i < V8_SIZE_SQ; ++i)
                    V8[i] = float(v8[i]) * heightMultiplier + hheader.gridHeight;
            }
            else if (hheader.flags & MAP_HEIGHT_AS_INT16)
            {
                std::array<uint16, V9_SIZE_SQ> v9{};
                std::array<uint16, V8_SIZE_SQ> v8{};
                if (fread(v9.data(), sizeof(uint16), v9.size(), mapFile) != v9.size() ||
                    fread(v8.data(), sizeof(uint16), v8.size(), mapFile) != v8.size())
                    return fail("truncated 16-bit terrain height data");

                heightMultiplier = (hheader.gridMaxHeight - hheader.gridHeight) / 65535;

                for (int i = 0; i < V9_SIZE_SQ; ++i)
                    V9[i] = float(v9[i]) * heightMultiplier + hheader.gridHeight;

                for (int i = 0; i < V8_SIZE_SQ; ++i)
                    V8[i] = float(v8[i]) * heightMultiplier + hheader.gridHeight;
            }
            else
            {
                if (fread(V9.data(), sizeof(float), V9.size(), mapFile) != V9.size() ||
                    fread(V8.data(), sizeof(float), V8.size(), mapFile) != V8.size())
                    return fail("truncated floating-point terrain height data");
            }

            for (float height : V9)
                if (!std::isfinite(height))
                    return fail("terrain height data contains a non-finite value");
            for (float height : V8)
                if (!std::isfinite(height))
                    return fail("terrain height data contains a non-finite value");

            // hole data
            if (fheader.holesSize != 0)
            {
                if (fheader.holesSize != sizeof(holes))
                    return fail("invalid holes chunk size");
                if (fseek(mapFile, fheader.holesOffset, SEEK_SET) != 0 ||
                    fread(holes, sizeof(holes), 1, mapFile) != 1)
                    return fail("invalid or truncated holes chunk");
            }

            int count = meshData.solidVerts.size() / 3;
            float xoffset = (float(tileX) - 32) * GRID_SIZE;
            float yoffset = (float(tileY) - 32) * GRID_SIZE;

            float coord[3];

            for (int i = 0; i < V9_SIZE_SQ; ++i)
            {
                getHeightCoord(i, GRID_V9, xoffset, yoffset, coord, V9.data());
                meshData.solidVerts.append(coord[0]);
                meshData.solidVerts.append(coord[2]);
                meshData.solidVerts.append(coord[1]);
            }

            for (int i = 0; i < V8_SIZE_SQ; ++i)
            {
                getHeightCoord(i, GRID_V8, xoffset, yoffset, coord, V8.data());
                meshData.solidVerts.append(coord[0]);
                meshData.solidVerts.append(coord[2]);
                meshData.solidVerts.append(coord[1]);
            }

            int indices[] = { 0, 0, 0 };
            int loopStart = 0, loopEnd = 0, loopInc = 0;
            getLoopVars(portion, loopStart, loopEnd, loopInc);
            for (int i = loopStart; i < loopEnd; i += loopInc)
                for (int j = TOP; j <= BOTTOM; j += 1)
                {
                    getHeightTriangle(i, Spot(j), indices);
                    ttriangles.append(indices[2] + count);
                    ttriangles.append(indices[1] + count);
                    ttriangles.append(indices[0] + count);
                }
        }

        // liquid data
        if (haveLiquid)
        {
            map_liquidHeader lheader{};
            if (fseek(mapFile, fheader.liquidMapOffset, SEEK_SET) != 0 ||
                fread(&lheader, sizeof(map_liquidHeader), 1, mapFile) != 1 ||
                lheader.fourcc != MAP_LIQUID_MAGIC)
                return fail("invalid or truncated MLIQ chunk");

            if ((lheader.flags & ~(MAP_LIQUID_NO_TYPE | MAP_LIQUID_NO_HEIGHT)) != 0)
                return fail("MLIQ chunk contains unsupported flags");

            if (!(lheader.flags & MAP_LIQUID_NO_HEIGHT) &&
                (!lheader.width || !lheader.height ||
                    uint16(lheader.offsetX) + uint16(lheader.width) > V9_SIZE ||
                    uint16(lheader.offsetY) + uint16(lheader.height) > V9_SIZE))
                return fail("MLIQ height dimensions exceed the terrain grid");

            uint64 expectedLiquidMapSize = sizeof(map_liquidHeader);
            if (!(lheader.flags & MAP_LIQUID_NO_TYPE))
                expectedLiquidMapSize += sizeof(liquid_entry) + sizeof(liquid_flags);
            if (!(lheader.flags & MAP_LIQUID_NO_HEIGHT))
                expectedLiquidMapSize += uint64(lheader.width) * uint64(lheader.height) * sizeof(float);

            if (expectedLiquidMapSize != fheader.liquidMapSize)
                return fail("MLIQ chunk size does not match its storage flags");

            std::vector<float> liquidMap;

            if (!(lheader.flags & MAP_LIQUID_NO_TYPE))
            {
                if (fread(liquid_entry, sizeof(liquid_entry), 1, mapFile) != 1)
                    return fail("truncated liquid type data");
                if (fread(liquid_flags, sizeof(liquid_flags), 1, mapFile) != 1)
                    return fail("truncated liquid flag data");
            }
            else
            {
                std::fill_n(&liquid_entry[0][0], 16 * 16, lheader.liquidType);
                std::fill_n(&liquid_flags[0][0], 16 * 16, lheader.liquidFlags);
            }

            if (!(lheader.flags & MAP_LIQUID_NO_HEIGHT))
            {
                size_t const toRead = size_t(lheader.width) * size_t(lheader.height);
                liquidMap.resize(toRead);
                if (fread(liquidMap.data(), sizeof(float), toRead, mapFile) != toRead)
                    return fail("truncated liquid height data");

                for (float height : liquidMap)
                    if (!std::isfinite(height))
                        return fail("liquid height data contains a non-finite value");
            }
            else if (!std::isfinite(lheader.liquidLevel))
                return fail("MLIQ chunk contains a non-finite liquid level");

            int count = meshData.liquidVerts.size() / 3;
            float xoffset = (float(tileX)-32)*GRID_SIZE;
            float yoffset = (float(tileY)-32)*GRID_SIZE;

            float coord[3];
            int row, col;

            // generate coordinates
            if (!(lheader.flags & MAP_LIQUID_NO_HEIGHT))
            {
                int j = 0;
                for (int i = 0; i < V9_SIZE_SQ; ++i)
                {
                    row = i / V9_SIZE;
                    col = i % V9_SIZE;

                    if (row < lheader.offsetY || row >= lheader.offsetY + lheader.height ||
                        col < lheader.offsetX || col >= lheader.offsetX + lheader.width)
                    {
                        // dummy vert using invalid height
                        meshData.liquidVerts.append((xoffset+col*GRID_PART_SIZE)*-1, INVALID_MAP_LIQ_HEIGHT, (yoffset+row*GRID_PART_SIZE)*-1);
                        continue;
                    }

                    getLiquidCoord(i, j, xoffset, yoffset, coord, liquidMap.data());
                    meshData.liquidVerts.append(coord[0]);
                    meshData.liquidVerts.append(coord[2]);
                    meshData.liquidVerts.append(coord[1]);
                    j++;
                }
            }
            else
            {
                for (int i = 0; i < V9_SIZE_SQ; ++i)
                {
                    row = i / V9_SIZE;
                    col = i % V9_SIZE;
                    meshData.liquidVerts.append((xoffset+col*GRID_PART_SIZE)*-1, lheader.liquidLevel, (yoffset+row*GRID_PART_SIZE)*-1);
                }
            }

            int indices[] = { 0, 0, 0 };
            int loopStart = 0, loopEnd = 0, loopInc = 0, triInc = BOTTOM-TOP;
            getLoopVars(portion, loopStart, loopEnd, loopInc);

            // generate triangles
            for (int i = loopStart; i < loopEnd; i += loopInc)
            {
                for (int j = TOP; j <= BOTTOM; j += triInc)
                {
                    getHeightTriangle(i, Spot(j), indices, true);
                    ltriangles.append(indices[2] + count);
                    ltriangles.append(indices[1] + count);
                    ltriangles.append(indices[0] + count);
                }
            }
        }

        if (fclose(mapFile) != 0)
        {
            mapFile = nullptr;
            printf("TerrainBuilder::loadMap: Failed to close %s.\n", mapFileName.c_str());
            return MeshDataLoadResult::Error;
        }
        mapFile = nullptr;

        // now that we have gathered the data, we can figure out which parts to keep:
        // liquid above ground, ground above liquid
        int loopStart = 0, loopEnd = 0, loopInc = 0, tTriCount = 4;
        bool useTerrain, useLiquid;

        float* lverts = meshData.liquidVerts.getCArray();
        int* ltris = ltriangles.getCArray();

        float* tverts = meshData.solidVerts.getCArray();
        int* ttris = ttriangles.getCArray();

        if ((ltriangles.size() + ttriangles.size()) == 0)
            return MeshDataLoadResult::Empty;

        // make a copy of liquid vertices
        // used to pad right-bottom frame due to lost vertex data at extraction
        float* lverts_copy = nullptr;
        if (meshData.liquidVerts.size())
        {
            lverts_copy = new float[meshData.liquidVerts.size()];
            memcpy(lverts_copy, lverts, sizeof(float)*meshData.liquidVerts.size());
        }

        getLoopVars(portion, loopStart, loopEnd, loopInc);
        for (int i = loopStart; i < loopEnd; i += loopInc)
        {
            for (int j = 0; j < 2; ++j)
            {
                // default is true, will change to false if needed
                useTerrain = true;
                useLiquid = true;
                uint8 liquidType = MAP_LIQUID_TYPE_NO_WATER;
                // FIXME: "warning: the address of ‘liquid_type’ will always evaluate as ‘true’"

                // if there is no liquid, don't use liquid
                if (!meshData.liquidVerts.size() || !ltriangles.size())
                {
                    useLiquid = false;
                }
                else
                {
                    liquidType = getLiquidType(i, liquid_flags);
                    switch (liquidType)
                    {
                        default:
                            useLiquid = false;
                            break;
                        case MAP_LIQUID_TYPE_WATER:
                        case MAP_LIQUID_TYPE_OCEAN:
                            // merge different types of water
                            liquidType = NAV_WATER;
                            break;
                        case MAP_LIQUID_TYPE_MAGMA:
                            liquidType = NAV_MAGMA;
                            break;
                        case MAP_LIQUID_TYPE_SLIME:
                            liquidType = NAV_SLIME;
                            break;
                        case MAP_LIQUID_TYPE_DARK_WATER:
                            // players should not be here, so logically neither should creatures
                            useTerrain = false;
                            useLiquid = false;
                            break;
                    }
                }

                // if there is no terrain, don't use terrain
                if (!ttriangles.size())
                    useTerrain = false;

                // while extracting ADT data we are losing right-bottom vertices
                // this code adds fair approximation of lost data
                if (useLiquid)
                {
                    float quadHeight = 0;
                    uint32 validCount = 0;
                    for (uint32 idx = 0; idx < 3; idx++)
                    {
                        float h = lverts_copy[ltris[idx] * 3 + 1];
                        if (h != INVALID_MAP_LIQ_HEIGHT && h < INVALID_MAP_LIQ_HEIGHT_MAX)
                        {
                            quadHeight += h;
                            validCount++;
                        }
                    }

                    // update vertex height data
                    if (validCount > 0 && validCount < 3)
                    {
                        quadHeight /= validCount;
                        for (uint32 idx = 0; idx < 3; idx++)
                        {
                            float h = lverts[ltris[idx] * 3 + 1];
                            if (h == INVALID_MAP_LIQ_HEIGHT || h > INVALID_MAP_LIQ_HEIGHT_MAX)
                                lverts[ltris[idx] * 3 + 1] = quadHeight;
                        }
                    }

                    // no valid vertexes - don't use this poly at all
                    if (validCount == 0)
                        useLiquid = false;
                }

                // if there is a hole here, don't use the terrain
                if (useTerrain && fheader.holesSize != 0)
                    useTerrain = !isHole(i, holes);

                // we use only one terrain kind per quad - pick higher one
                if (useTerrain && useLiquid)
                {
                    float minLLevel = INVALID_MAP_LIQ_HEIGHT_MAX;
                    float maxLLevel = INVALID_MAP_LIQ_HEIGHT;
                    for (uint32 x = 0; x < 3; x++)
                    {
                        float h = lverts[ltris[x] * 3 + 1];
                        if (minLLevel > h)
                            minLLevel = h;

                        if (maxLLevel < h)
                            maxLLevel = h;
                    }

                    float maxTLevel = INVALID_MAP_LIQ_HEIGHT;
                    float minTLevel = INVALID_MAP_LIQ_HEIGHT_MAX;
                    for (uint32 x = 0; x < 6; x++)
                    {
                        float h = tverts[ttris[x] * 3 + 1];
                        if (maxTLevel < h)
                            maxTLevel = h;

                        if (minTLevel > h)
                            minTLevel = h;
                    }

                    // terrain under the liquid?
                    if (minLLevel > maxTLevel)
                        useTerrain = false;

                    //liquid under the terrain?
                    if (minTLevel > maxLLevel)
                        useLiquid = false;
                }

                // store the result
                if (useLiquid)
                {
                    meshData.liquidType.append(liquidType);
                    for (int k = 0; k < 3; ++k)
                        meshData.liquidTris.append(ltris[k]);
                }

                if (useTerrain)
                    for (int k = 0; k < 3 * tTriCount / 2; ++k)
                        meshData.solidTris.append(ttris[k]);

                // advance to next set of triangles
                if (ltris)
                    ltris += 3;
                if (ttris)
                    ttris += 3 * tTriCount / 2;
            }
        }

        if (lverts_copy)
            delete [] lverts_copy;

        if (meshData.solidTris.size() > initialSolidTriangleCount ||
            meshData.liquidTris.size() > initialLiquidTriangleCount)
            return MeshDataLoadResult::Loaded;

        return MeshDataLoadResult::Empty;
    }

    /**************************************************************************/
    void TerrainBuilder::getHeightCoord(int index, Grid grid, float xOffset, float yOffset, float* coord, float* v)
    {
        // wow coords: x, y, height
        // coord is mirroed about the horizontal axes
        switch (grid)
        {
            case GRID_V9:
                coord[0] = (xOffset + index % (V9_SIZE) * GRID_PART_SIZE) * -1.f;
                coord[1] = (yOffset + (int)(index / (V9_SIZE)) * GRID_PART_SIZE) * -1.f;
                coord[2] = v[index];
                break;
            case GRID_V8:
                coord[0] = (xOffset + index % (V8_SIZE) * GRID_PART_SIZE + GRID_PART_SIZE / 2.f) * -1.f;
                coord[1] = (yOffset + (int)(index / (V8_SIZE)) * GRID_PART_SIZE + GRID_PART_SIZE / 2.f) * -1.f;
                coord[2] = v[index];
                break;
        }
    }

    /**************************************************************************/
    void TerrainBuilder::getHeightTriangle(int square, Spot triangle, int* indices, bool liquid/* = false*/)
    {
        int rowOffset = square / V8_SIZE;
        if (!liquid)
            switch (triangle)
            {
                case TOP:
                    indices[0] = square + rowOffset;                //           0-----1 .... 128
                    indices[1] = square + 1 + rowOffset;            //           |\ T /|
                    indices[2] = (V9_SIZE_SQ) + square;             //           | \ / |
                    break;                                          //           |L 0 R| .. 127
                case LEFT:                                          //           | / \ |
                    indices[0] = square + rowOffset;                //           |/ B \|
                    indices[1] = (V9_SIZE_SQ) + square;             //          129---130 ... 386
                    indices[2] = square + V9_SIZE + rowOffset;      //           |\   /|
                    break;                                          //           | \ / |
                case RIGHT:                                         //           | 128 | .. 255
                    indices[0] = square + 1 + rowOffset;            //           | / \ |
                    indices[1] = square + V9_SIZE + 1 + rowOffset;  //           |/   \|
                    indices[2] = (V9_SIZE_SQ) + square;             //          258---259 ... 515
                    break;
                case BOTTOM:
                    indices[0] = (V9_SIZE_SQ) + square;
                    indices[1] = square + V9_SIZE + 1 + rowOffset;
                    indices[2] = square + V9_SIZE + rowOffset;
                    break;
                default:
                    break;
            }
        else
            switch (triangle)
            {
                case TOP:
                    indices[0] = square + rowOffset;
                    indices[1] = square + 1 + rowOffset;
                    indices[2] = square + V9_SIZE + 1 + rowOffset;
                    break;
                case BOTTOM:
                    indices[0] = square + rowOffset;
                    indices[1] = square + V9_SIZE + 1 + rowOffset;
                    indices[2] = square + V9_SIZE + rowOffset;
                    break;
                default:
                    break;
            }

        /*
            0-----1 .... 128
            |\    |
            | \ T |
            |  \  |
            | B \ |
            |    \|
            129---130 ... 386
            |\    |
            | \   |
            |  \  |
            |   \ |
            |    \|
            258---259 ... 515
        */
    }

    /**************************************************************************/
    void TerrainBuilder::getLiquidCoord(int index, int index2, float xOffset, float yOffset, float* coord, float* v)
    {
        // wow coords: x, y, height
        // coord is mirroed about the horizontal axes
        coord[0] = (xOffset + index % (V9_SIZE) * GRID_PART_SIZE) * -1.f;
        coord[1] = (yOffset + (int)(index / (V9_SIZE)) * GRID_PART_SIZE) * -1.f;
        coord[2] = v[index2];
    }

    static uint16 holetab_h[4] = {0x1111, 0x2222, 0x4444, 0x8888};
    static uint16 holetab_v[4] = {0x000F, 0x00F0, 0x0F00, 0xF000};

    /**************************************************************************/
    bool TerrainBuilder::isHole(int square, const uint16 holes[16][16])
    {
        int row = square / 128;
        int col = square % 128;
        int cellRow = row / 8;     // 8 squares per cell
        int cellCol = col / 8;
        int holeRow = row % 8 / 2;
        int holeCol = (square - (row * 128 + cellCol * 8)) / 2;

        uint16 hole = holes[cellRow][cellCol];

        return (hole & holetab_h[holeCol] & holetab_v[holeRow]) != 0;
    }

    /**************************************************************************/
    uint8 TerrainBuilder::getLiquidType(int square, const uint8 liquid_type[16][16])
    {
        int row = square / 128;
        int col = square % 128;
        int cellRow = row / 8;     // 8 squares per cell
        int cellCol = col / 8;

        return liquid_type[cellRow][cellCol];
    }

    /**************************************************************************/
    MeshDataLoadResult TerrainBuilder::loadVMap(uint32 mapID, uint32 tileX, uint32 tileY, MeshData& meshData)
    {
        std::string const mapFileName = VMapMgr2::getMapFileName(mapID);
        std::filesystem::path const mapPath = std::filesystem::path(m_vmapsPath) / mapFileName;

        auto inspectSource = [](std::filesystem::path const& path)
        {
            std::error_code ec;
            std::filesystem::file_status const status = std::filesystem::status(path, ec);
            if (ec)
            {
                if (ec == std::errc::no_such_file_or_directory)
                    return MeshDataLoadResult::NotFound;

                printf("TerrainBuilder::loadVMap: Could not inspect %s: %s\n", path.string().c_str(), ec.message().c_str());
                return MeshDataLoadResult::Error;
            }

            if (!std::filesystem::exists(status))
                return MeshDataLoadResult::NotFound;

            if (!std::filesystem::is_regular_file(status))
            {
                printf("TerrainBuilder::loadVMap: %s is not a regular file.\n", path.string().c_str());
                return MeshDataLoadResult::Error;
            }

            return MeshDataLoadResult::Loaded;
        };

        MeshDataLoadResult const mapStatus = inspectSource(mapPath);
        if (mapStatus != MeshDataLoadResult::Loaded)
            return mapStatus;

        std::unique_ptr<StaticMapTree> staticTree = std::make_unique<StaticMapTree>(mapID, m_vmapsPath);
        if (!staticTree->InitMap(mapFileName))
        {
            printf("TerrainBuilder::loadVMap: Could not initialize %s.\n", mapPath.string().c_str());
            return MeshDataLoadResult::Error;
        }

        bool tileFileExists = false;
        if (!staticTree->LoadMapTile(tileX, tileY, &tileFileExists))
        {
            printf("TerrainBuilder::loadVMap: Could not load map %03u tile [%02u,%02u].\n", mapID, tileX, tileY);
            return MeshDataLoadResult::Error;
        }

        if (!tileFileExists)
            return MeshDataLoadResult::NotFound;

        size_t const initialSolidTriangleCount = meshData.solidTris.size();
        size_t const initialLiquidTriangleCount = meshData.liquidTris.size();

        do
        {
            ModelInstance* models = nullptr;
            uint32 count = 0;
            staticTree->GetModelInstances(models, count);

            if (!models)
                break;

            for (uint32 i = 0; i < count; ++i)
            {
                ModelInstance instance = models[i];

                // model instances exist in tree even though there are instances of that model in this tile
                WorldModel* worldModel = instance.getWorldModel();
                if (!worldModel)
                    continue;

                auto isFiniteVector = [](G3D::Vector3 const& value)
                {
                    return std::isfinite(value.x) && std::isfinite(value.y) && std::isfinite(value.z);
                };

                if (!isFiniteVector(instance.iPos) || !isFiniteVector(instance.iRot) ||
                    !std::isfinite(instance.iScale) || instance.iScale <= 0.0f)
                {
                    printf("TerrainBuilder::loadVMap: Model %s has an invalid transform.\n", instance.name.c_str());
                    return MeshDataLoadResult::Error;
                }

                std::vector<GroupModel> groupModels;
                worldModel->GetGroupModels(groupModels);

                // all M2s need to have triangle indices reversed
                bool isM2 = instance.name.find(".m2") != std::string::npos || instance.name.find(".M2") != std::string::npos;

                // transform data
                float scale = instance.iScale;
                G3D::Matrix3 rotation = G3D::Matrix3::fromEulerAnglesXYZ(G3D::pi() * instance.iRot.z / -180.f, G3D::pi() * instance.iRot.x / -180.f, G3D::pi() * instance.iRot.y / -180.f);
                G3D::Vector3 position = instance.iPos;
                position.x -= 32 * GRID_SIZE;
                position.y -= 32 * GRID_SIZE;

                for (auto & groupModel : groupModels)
                {
                    std::vector<G3D::Vector3> tempVertices;
                    std::vector<G3D::Vector3> transformedVertices;
                    std::vector<MeshTriangle> tempTriangles;
                    WmoLiquid* liquid = nullptr;

                    groupModel.GetMeshData(tempVertices, tempTriangles, liquid);

                    if (tempVertices.size() > size_t(std::numeric_limits<int>::max()))
                    {
                        printf("TerrainBuilder::loadVMap: Model %s has too many vertices.\n", instance.name.c_str());
                        return MeshDataLoadResult::Error;
                    }

                    for (G3D::Vector3 const& vertex : tempVertices)
                    {
                        if (!isFiniteVector(vertex))
                        {
                            printf("TerrainBuilder::loadVMap: Model %s contains a non-finite vertex.\n", instance.name.c_str());
                            return MeshDataLoadResult::Error;
                        }
                    }

                    for (MeshTriangle const& triangle : tempTriangles)
                    {
                        if (triangle.idx0 >= tempVertices.size() || triangle.idx1 >= tempVertices.size() ||
                            triangle.idx2 >= tempVertices.size())
                        {
                            printf("TerrainBuilder::loadVMap: Model %s contains an out-of-range triangle.\n", instance.name.c_str());
                            return MeshDataLoadResult::Error;
                        }
                    }

                    // first handle collision mesh
                    transform(tempVertices, transformedVertices, scale, rotation, position);
                    for (G3D::Vector3 const& vertex : transformedVertices)
                    {
                        if (!isFiniteVector(vertex))
                        {
                            printf("TerrainBuilder::loadVMap: Model %s produces a non-finite transformed vertex.\n", instance.name.c_str());
                            return MeshDataLoadResult::Error;
                        }
                    }

                    int offset = meshData.solidVerts.size() / 3;

                    copyVertices(transformedVertices, meshData.solidVerts);
                    copyIndices(tempTriangles, meshData.solidTris, offset, isM2);

                    // now handle liquid data
                    if (liquid && liquid->GetFlagsStorage())
                    {
                        std::vector<G3D::Vector3> liqVerts;
                        std::vector<int> liqTris;
                        uint32 tilesX, tilesY, vertsX, vertsY;
                        G3D::Vector3 corner;
                        liquid->GetPosInfo(tilesX, tilesY, corner);
                        uint64 const liquidVertexCount = (uint64(tilesX) + 1) * (uint64(tilesY) + 1);
                        uint64 const liquidTileCount = uint64(tilesX) * uint64(tilesY);
                        if (!tilesX || !tilesY || !isFiniteVector(corner) ||
                            liquidVertexCount > uint64(std::numeric_limits<int>::max()) ||
                            liquidTileCount > uint64(std::numeric_limits<int>::max()))
                        {
                            printf("TerrainBuilder::loadVMap: Model %s has invalid liquid dimensions.\n", instance.name.c_str());
                            return MeshDataLoadResult::Error;
                        }
                        vertsX = tilesX + 1;
                        vertsY = tilesY + 1;
                        uint8* flags = liquid->GetFlagsStorage();
                        float* data = liquid->GetHeightStorage();
                        if (!data)
                        {
                            printf("TerrainBuilder::loadVMap: Model %s has liquid flags without height data.\n", instance.name.c_str());
                            return MeshDataLoadResult::Error;
                        }
                        for (uint64 liquidVertex = 0; liquidVertex < liquidVertexCount; ++liquidVertex)
                        {
                            if (!std::isfinite(data[liquidVertex]))
                            {
                                printf("TerrainBuilder::loadVMap: Model %s contains a non-finite liquid height.\n", instance.name.c_str());
                                return MeshDataLoadResult::Error;
                            }
                        }
                        uint8 type = NAV_EMPTY;

                        switch (liquid->GetType() & 3)
                        {
                            case 0:
                            case 1:
                                type = NAV_WATER;
                                break;
                            case 2:
                                type = NAV_MAGMA;
                                break;
                            case 3:
                                type = NAV_SLIME;
                                break;
                        }

                        // indexing is weird...
                        // after a lot of trial and error, this is what works:
                        // vertex = y*vertsX+x
                        // tile   = x*tilesY+y
                        // flag   = y*tilesY+x

                        G3D::Vector3 vert;
                        for (uint32 x = 0; x < vertsX; ++x)
                        {
                            for (uint32 y = 0; y < vertsY; ++y)
                            {
                                vert = G3D::Vector3(corner.x + x * GRID_PART_SIZE, corner.y + y * GRID_PART_SIZE, data[y * vertsX + x]);
                                vert = vert * rotation * scale + position;
                                vert.x *= -1.f;
                                vert.y *= -1.f;
                                if (!isFiniteVector(vert))
                                {
                                    printf("TerrainBuilder::loadVMap: Model %s produces a non-finite liquid vertex.\n", instance.name.c_str());
                                    return MeshDataLoadResult::Error;
                                }
                                liqVerts.push_back(vert);
                            }
                        }

                        int idx1, idx2, idx3, idx4;
                        uint32 square;
                        for (uint32 x = 0; x < tilesX; ++x)
                        {
                            for (uint32 y = 0; y < tilesY; ++y)
                            {
                                if ((flags[x + y * tilesX] & 0x0f) != 0x0f)
                                {
                                    square = x * tilesY + y;
                                    idx1 = square + x;
                                    idx2 = square + 1 + x;
                                    idx3 = square + tilesY + 1 + 1 + x;
                                    idx4 = square + tilesY + 1 + x;

                                    // top triangle
                                    liqTris.push_back(idx3);
                                    liqTris.push_back(idx2);
                                    liqTris.push_back(idx1);
                                    // bottom triangle
                                    liqTris.push_back(idx4);
                                    liqTris.push_back(idx3);
                                    liqTris.push_back(idx1);
                                }
                            }
                        }

                        uint32 liqOffset = meshData.liquidVerts.size() / 3;
                        for (auto & liqVert : liqVerts)
                        {
                            meshData.liquidVerts.append(liqVert.y, liqVert.z, liqVert.x);
                        }

                        for (uint32 j = 0; j < liqTris.size() / 3; ++j)
                        {
                            meshData.liquidTris.append(liqTris[j * 3 + 1] + liqOffset, liqTris[j * 3 + 2] + liqOffset, liqTris[j * 3] + liqOffset);
                            meshData.liquidType.append(type);
                        }
                    }
                }
            }
        } while (false);

        if (meshData.solidTris.size() > initialSolidTriangleCount ||
            meshData.liquidTris.size() > initialLiquidTriangleCount)
            return MeshDataLoadResult::Loaded;

        return MeshDataLoadResult::Empty;
    }

    /**************************************************************************/
    void TerrainBuilder::transform(std::vector<G3D::Vector3>& source, std::vector<G3D::Vector3>& transformedVertices, float scale, G3D::Matrix3& rotation, G3D::Vector3& position)
    {
        for (auto & it : source)
        {
            // apply tranform, then mirror along the horizontal axes
            G3D::Vector3 v(it * rotation * scale + position);
            v.x *= -1.f;
            v.y *= -1.f;
            transformedVertices.push_back(v);
        }
    }

    /**************************************************************************/
    void TerrainBuilder::copyVertices(std::vector<G3D::Vector3>& source, G3D::Array<float>& dest)
    {
        for (auto & it : source)
        {
            dest.push_back(it.y);
            dest.push_back(it.z);
            dest.push_back(it.x);
        }
    }

    /**************************************************************************/
    void TerrainBuilder::copyIndices(std::vector<MeshTriangle>& source, G3D::Array<int>& dest, int offset, bool flip)
    {
        if (flip)
        {
            for (auto & it : source)
            {
                dest.push_back(it.idx2 + offset);
                dest.push_back(it.idx1 + offset);
                dest.push_back(it.idx0 + offset);
            }
        }
        else
        {
            for (auto & it : source)
            {
                dest.push_back(it.idx0 + offset);
                dest.push_back(it.idx1 + offset);
                dest.push_back(it.idx2 + offset);
            }
        }
    }

    /**************************************************************************/
    void TerrainBuilder::copyIndices(G3D::Array<int>& source, G3D::Array<int>& dest, int offset)
    {
        int* src = source.getCArray();
        for (int32 i = 0; i < source.size(); ++i)
            dest.append(src[i] + offset);
    }

    /**************************************************************************/
    void TerrainBuilder::cleanVertices(G3D::Array<float>& verts, G3D::Array<int>& tris)
    {
        std::map<int, int> vertMap;

        int* t = tris.getCArray();
        float* v = verts.getCArray();

        G3D::Array<float> cleanVerts;
        int index, count = 0;
        // collect all the vertex indices from triangle
        for (int i = 0; i < tris.size(); ++i)
        {
            if (vertMap.find(t[i]) != vertMap.end())
                continue;
            std::pair<int, int> val;
            val.first = t[i];

            index = val.first;
            val.second = count;

            vertMap.insert(val);
            cleanVerts.append(v[index * 3], v[index * 3 + 1], v[index * 3 + 2]);
            count++;
        }

        verts.fastClear();
        verts.append(cleanVerts);
        cleanVerts.clear();

        // update triangles to use new indices
        for (int i = 0; i < tris.size(); ++i)
        {
            std::map<int, int>::iterator it;
            if ((it = vertMap.find(t[i])) == vertMap.end())
                continue;

            t[i] = (*it).second;
        }

        vertMap.clear();
    }

    /**************************************************************************/
    void TerrainBuilder::loadOffMeshConnections(uint32 mapID, uint32 tileX, uint32 tileY,
                                                MeshData& meshData,
                                                std::vector<std::string> const& offMeshLines)
    {
        if (offMeshLines.empty())
            return;

        for (std::string const& line : offMeshLines)
        {
            float p0[3], p1[3];
            uint32 mid, tx, ty;
            float size;

            if (sscanf(line.c_str(),
                       "%u %u,%u (%f %f %f) (%f %f %f) %f",
                       &mid, &tx, &ty,
                       &p0[0], &p0[1], &p0[2],
                       &p1[0], &p1[1], &p1[2],
                       &size) != 10)
            {
                printf("Skipped off-mesh connection '%s': invalid format\n", line.c_str());
                continue;
            }

            if (mapID == mid && tileX == tx && tileY == ty)
            {
                meshData.offMeshConnections.append(p0[1]);
                meshData.offMeshConnections.append(p0[2]);
                meshData.offMeshConnections.append(p0[0]);

                meshData.offMeshConnections.append(p1[1]);
                meshData.offMeshConnections.append(p1[2]);
                meshData.offMeshConnections.append(p1[0]);

                meshData.offMeshConnectionDirs.append(1);      // 1 - both direction, 0 - one sided
                meshData.offMeshConnectionRads.append(size);   // agent radius equivalent
                meshData.offMeshConnectionsAreas.append((unsigned char)0xFF);
                meshData.offMeshConnectionsFlags.append((unsigned short)0xFF);
            }
        }
    }
}
