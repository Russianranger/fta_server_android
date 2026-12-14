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

#include "wmo.h"
#include "adtfile.h"
#include "vec3d.h"
#include "vmapexport.h"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <map>
#undef min
#undef max
#include "mpq_libmpq04.h"

namespace
{
    bool WriteData(FILE* file, void const* data, std::size_t elementSize, std::size_t count)
    {
        return !count || fwrite(data, elementSize, count, file) == count;
    }
}

WMORoot::WMORoot(std::string const& filename)
    : filename(filename), color(0), nTextures(0), nGroups(0), nPortals(0), nLights(0),
      nDoodadNames(0), nDoodadDefs(0), nDoodadSets(0), RootWMOID(0), flags(0)
{
    memset(bbcorn1, 0, sizeof(bbcorn1));
    memset(bbcorn2, 0, sizeof(bbcorn2));
}

bool WMORoot::open(bool* fatalIo)
{
    if (fatalIo)
        *fatalIo = false;

    MPQFile f(filename.c_str());
    if (f.isEof ())
    {
        printf("No such file.\n");
        return false;
    }

    uint32 size;
    char fourcc[5];

    while (!f.isEof())
    {
        f.read(fourcc, 4);
        f.read(&size, 4);

        flipcc(fourcc);
        fourcc[4] = 0;

        std::size_t nextpos = f.getPos() + size;

        if (!strcmp(fourcc, "MOHD")) // header
        {
            f.read(&nTextures, 4);
            f.read(&nGroups, 4);
            f.read(&nPortals, 4);
            f.read(&nLights, 4);
            f.read(&nDoodadNames, 4);
            f.read(&nDoodadDefs, 4);
            f.read(&nDoodadSets, 4);
            f.read(&color, 4);
            f.read(&RootWMOID, 4);
            f.read(bbcorn1, 12);
            f.read(bbcorn2, 12);
            f.read(&flags, 4);
        }
        else if (!strcmp(fourcc, "MODS"))
        {
            DoodadData.Sets.resize(size / sizeof(WMO::MODS));
            f.read(DoodadData.Sets.data(), size);
        }
        else if (!strcmp(fourcc,"MODN"))
        {
            char* ptr = f.getPointer();
            char* end = ptr + size;
            DoodadData.Paths = std::make_unique<char[]>(size);
            memcpy(DoodadData.Paths.get(), ptr, size);
            while (ptr < end)
            {
                std::string path = ptr;

                char* s = GetPlainName(ptr);
                fixnamen(s, strlen(s));
                fixname2(s, strlen(s));

                uint32 doodadNameIndex = ptr - f.getPointer();
                ptr += path.length() + 1;

                bool modelFatalIo = false;
                if (ExtractSingleModel(path, &modelFatalIo))
                    ValidDoodadNames.insert(doodadNameIndex);
                else if (modelFatalIo)
                {
                    if (fatalIo)
                        *fatalIo = true;
                    f.close();
                    return false;
                }
            }
        }
        else if (!strcmp(fourcc,"MODD"))
        {
            DoodadData.Spawns.resize(size / sizeof(WMO::MODD));
            f.read(DoodadData.Spawns.data(), size);
        }
        else if (!strcmp(fourcc, "MOGN"))
        {
            GroupNames.resize(size);
            f.read(GroupNames.data(), size);
        }
        /*
        else if (!strcmp(fourcc,"MOTX"))
        {
        }
        else if (!strcmp(fourcc,"MOMT"))
        {
        }
        else if (!strcmp(fourcc,"MOGN"))
        {
        }
        else if (!strcmp(fourcc,"MOGI"))
        {
        }
        else if (!strcmp(fourcc,"MOLT"))
        {
        }
        else if (!strcmp(fourcc,"MOSB"))
        {
        }
        else if (!strcmp(fourcc,"MOPV"))
        {
        }
        else if (!strcmp(fourcc,"MOPT"))
        {
        }
        else if (!strcmp(fourcc,"MOPR"))
        {
        }
        else if (!strcmp(fourcc,"MFOG"))
        {
        }
        */
        f.seek((int)nextpos);
    }
    f.close ();
    return true;
}

bool WMORoot::ConvertToVMAPRootWmo(FILE* pOutfile)
{
    //printf("Convert RootWmo...\n");

    unsigned int nVectors = 0;
    return WriteData(pOutfile, VMAP::RAW_VMAP_MAGIC, 1, 8) &&
        WriteData(pOutfile, &nVectors, sizeof(nVectors), 1) && // will be filled later
        WriteData(pOutfile, &nGroups, sizeof(nGroups), 1) &&
        WriteData(pOutfile, &RootWMOID, sizeof(RootWMOID), 1);
}

WMOGroup::WMOGroup(std::string const& filename) :
    filename(std::move(filename)), MOPY(nullptr), MOVI(nullptr), MoviEx(nullptr), MOVT(nullptr), MOBA(nullptr), MobaEx(nullptr),
    hlq(nullptr), LiquEx(nullptr), LiquBytes(nullptr), groupName(0), descGroupName(0), mogpFlags(0),
    moprIdx(0), moprNItems(0), nBatchA(0), nBatchB(0), nBatchC(0), fogIdx(0),
    groupLiquid(0), groupWMOID(0), mopy_size(0), moba_size(0), LiquEx_size(0),
    nVertices(0), nTriangles(0), liquflags(0)
{
    memset(bbcorn1, 0, sizeof(bbcorn1));
    memset(bbcorn2, 0, sizeof(bbcorn2));
}

bool WMOGroup::open(WMORoot* rootWMO)
{
    MPQFile f(filename.c_str());
    if (f.isEof ())
    {
        printf("No such file.\n");
        return false;
    }
    uint32 size;
    char fourcc[5];
    while (!f.isEof())
    {
        f.read(fourcc, 4);
        f.read(&size, 4);
        flipcc(fourcc);
        if (!strcmp(fourcc, "MOGP")) //Fix sizeoff = Data size.
        {
            size = 68;
        }
        fourcc[4] = 0;
        std::size_t nextpos = f.getPos() + size;
        LiquEx_size = 0;
        liquflags = 0;

        if (!strcmp(fourcc, "MOGP")) //header
        {
            f.read(&groupName, 4);
            f.read(&descGroupName, 4);
            f.read(&mogpFlags, 4);
            f.read(bbcorn1, 12);
            f.read(bbcorn2, 12);
            f.read(&moprIdx, 2);
            f.read(&moprNItems, 2);
            f.read(&nBatchA, 2);
            f.read(&nBatchB, 2);
            f.read(&nBatchC, 4);
            f.read(&fogIdx, 4);
            f.read(&groupLiquid, 4);
            f.read(&groupWMOID, 4);

            // according to WoW.Dev Wiki:
            if (rootWMO->flags & 4)
                groupLiquid = GetLiquidTypeId(groupLiquid);
            else if (groupLiquid == 15)
                groupLiquid = 0;
            else
                groupLiquid = GetLiquidTypeId(groupLiquid + 1);

            if (groupLiquid)
                liquflags |= 2;
        }
        else if (!strcmp(fourcc, "MOPY"))
        {
            MOPY = new char[size];
            mopy_size = size;
            nTriangles = (int)size / 2;
            f.read(MOPY, size);
        }
        else if (!strcmp(fourcc, "MOVI"))
        {
            MOVI = new uint16[size / 2];
            f.read(MOVI, size);
        }
        else if (!strcmp(fourcc, "MOVT"))
        {
            MOVT = new float[size / 4];
            f.read(MOVT, size);
            nVertices = (int)size / 12;
        }
        else if (!strcmp(fourcc, "MONR"))
        {
        }
        else if (!strcmp(fourcc, "MOTV"))
        {
        }
        else if (!strcmp(fourcc, "MOBA"))
        {
            MOBA = new uint16[size / 2];
            moba_size = size / 2;
            f.read(MOBA, size);
        }
        else if (!strcmp(fourcc,"MODR"))
        {
            DoodadReferences.resize(size / sizeof(uint16));
            f.read(DoodadReferences.data(), size);
        }
        else if (!strcmp(fourcc,"MLIQ"))
        {
            liquflags |= 1;
            hlq = new WMOLiquidHeader();
            f.read(hlq, sizeof(WMOLiquidHeader));
            LiquEx_size = sizeof(WMOLiquidVert) * hlq->xverts * hlq->yverts;
            LiquEx = new WMOLiquidVert[hlq->xverts * hlq->yverts];
            f.read(LiquEx, LiquEx_size);
            int nLiquBytes = hlq->xtiles * hlq->ytiles;
            LiquBytes = new char[nLiquBytes];
            f.read(LiquBytes, nLiquBytes);

            // Determine legacy liquid type
            if (!groupLiquid)
            {
                for (int i = 0; i < hlq->xtiles * hlq->ytiles; ++i)
                {
                    if ((LiquBytes[i] & 0xF) != 15)
                    {
                        groupLiquid = GetLiquidTypeId((LiquBytes[i] & 0xF) + 1);
                        break;
                    }
                }
            }

            /* std::ofstream llog("Buildings/liquid.log", ios_base::out | ios_base::app);
            llog << filename;
            llog << "\nbbox: " << bbcorn1[0] << ", " << bbcorn1[1] << ", " << bbcorn1[2] << " | " << bbcorn2[0] << ", " << bbcorn2[1] << ", " << bbcorn2[2];
            llog << "\nlpos: " << hlq->pos_x << ", " << hlq->pos_y << ", " << hlq->pos_z;
            llog << "\nx-/yvert: " << hlq->xverts << "/" << hlq->yverts << " size: " << size << " expected size: " << 30 + hlq->xverts*hlq->yverts*8 + hlq->xtiles*hlq->ytiles << std::endl;
            llog.close(); */
        }
        f.seek((int)nextpos);
    }
    f.close();
    return true;
}

bool WMOGroup::ConvertToVMAPGroupWmo(FILE* output, bool preciseVectorData, int& triangleCount)
{
    triangleCount = 0;
    if (!WriteData(output, &mogpFlags, sizeof(mogpFlags), 1) ||
        !WriteData(output, &groupWMOID, sizeof(groupWMOID), 1) ||
        !WriteData(output, bbcorn1, sizeof(float), 3) ||
        !WriteData(output, bbcorn2, sizeof(float), 3) ||
        !WriteData(output, &liquflags, sizeof(liquflags), 1))
        return false;

    int nColTriangles = 0;
    if (preciseVectorData)
    {
        char GRP[] = "GRP ";

        int k = 0;
        int moba_batch = moba_size / 12;
        MobaEx = new int[moba_batch * 4];
        for (int i = 8; i < moba_size; i += 12)
        {
            MobaEx[k++] = MOBA[i];
        }
        int moba_size_grp = moba_batch * 4 + 4;
        bool success = WriteData(output, GRP, 1, 4) &&
            WriteData(output, &moba_size_grp, sizeof(moba_size_grp), 1) &&
            WriteData(output, &moba_batch, sizeof(moba_batch), 1) &&
            WriteData(output, MobaEx, sizeof(int), k);
        delete [] MobaEx;
        MobaEx = nullptr;
        if (!success)
            return false;

        uint32 nIdexes = nTriangles * 3;
        int wsize = sizeof(uint32) + sizeof(unsigned short) * nIdexes;
        if (!WriteData(output, "INDX", 4, 1) ||
            !WriteData(output, &wsize, sizeof(wsize), 1) ||
            !WriteData(output, &nIdexes, sizeof(nIdexes), 1) ||
            !WriteData(output, MOVI, sizeof(unsigned short), nIdexes))
            return false;

        wsize = sizeof(int) + sizeof(float) * 3 * nVertices;
        if (!WriteData(output, "VERT", 4, 1) ||
            !WriteData(output, &wsize, sizeof(wsize), 1) ||
            !WriteData(output, &nVertices, sizeof(nVertices), 1) ||
            !WriteData(output, MOVT, sizeof(float) * 3, nVertices))
            return false;

        nColTriangles = nTriangles;
    }
    else
    {
        char GRP[] = "GRP ";
        int k = 0;
        int moba_batch = moba_size / 12;
        MobaEx = new int[moba_batch * 4];
        for (int i = 8; i < moba_size; i += 12)
        {
            MobaEx[k++] = MOBA[i];
        }

        int moba_size_grp = moba_batch * 4 + 4;
        bool success = WriteData(output, GRP, 1, 4) &&
            WriteData(output, &moba_size_grp, sizeof(moba_size_grp), 1) &&
            WriteData(output, &moba_batch, sizeof(moba_batch), 1) &&
            WriteData(output, MobaEx, sizeof(int), k);
        delete [] MobaEx;
        MobaEx = nullptr;
        if (!success)
            return false;

        //-------INDX------------------------------------
        //-------MOPY--------
        MoviEx = new uint16[nTriangles * 3]; // "worst case" size...
        int* IndexRenum = new int[nVertices];
        memset(IndexRenum, 0xFF, nVertices * sizeof(int));
        for (int i = 0; i < nTriangles; ++i)
        {
            // Skip no collision triangles
            // TODO: Update to use MOBR in the future to catch any possibly missed edge cases
            bool isRenderFace = (MOPY[2 * i] & WMO_MATERIAL_RENDER) && !(MOPY[2 * i] & WMO_MATERIAL_DETAIL);
            bool isCollisionOnlyFace = static_cast<unsigned char>(MOPY[(2 * i) + 1]) == 0xFF; // 255 is a collision-only material id
            bool isCollision = MOPY[2 * i] & WMO_MATERIAL_COLLISION || isRenderFace || isCollisionOnlyFace;
            if (!isCollision)
                continue;
            // Use this triangle
            for (int j = 0; j < 3; ++j)
            {
                IndexRenum[MOVI[3 * i + j]] = 1;
                MoviEx[3 * nColTriangles + j] = MOVI[3 * i + j];
            }
            ++nColTriangles;
        }

        // assign new vertex index numbers
        int nColVertices = 0;
        for (uint32 i = 0; i < nVertices; ++i)
        {
            if (IndexRenum[i] == 1)
            {
                IndexRenum[i] = nColVertices;
                ++nColVertices;
            }
        }

        // translate triangle indices to new numbers
        for (int i = 0; i < 3 * nColTriangles; ++i)
        {
            assert(MoviEx[i] < nVertices);
            MoviEx[i] = IndexRenum[MoviEx[i]];
        }

        // write triangle indices
        int INDX[] = {0x58444E49, nColTriangles * 6 + 4, nColTriangles * 3};
        success = WriteData(output, INDX, sizeof(int), 3) &&
            WriteData(output, MoviEx, sizeof(uint16), nColTriangles * 3);

        // write vertices
        int VERT[] = {0x54524556, nColVertices * 3 * static_cast<int>(sizeof(float)) + 4, nColVertices}; // "VERT"
        success = success && WriteData(output, VERT, sizeof(int), 3);
        for (uint32 i = 0; success && i < nVertices; ++i)
            if (IndexRenum[i] >= 0)
                success = WriteData(output, MOVT + 3 * i, sizeof(float), 3);

        delete [] MoviEx;
        MoviEx = nullptr;
        delete [] IndexRenum;
        if (!success)
            return false;
    }

    //------LIQU------------------------
    if (liquflags & 3)
    {
        int LIQU_totalSize = sizeof(uint32);
        if (liquflags & 1)
        {
            LIQU_totalSize += sizeof(WMOLiquidHeader);
            LIQU_totalSize += LiquEx_size / sizeof(WMOLiquidVert) * sizeof(float);
            LIQU_totalSize += hlq->xtiles * hlq->ytiles;
        }

        int LIQU_h[] = { 0x5551494C, LIQU_totalSize };// "LIQU"
        bool success = WriteData(output, LIQU_h, sizeof(int), 2);

        /* std::ofstream llog("Buildings/liquid.log", ios_base::out | ios_base::app);
        llog << filename;
        llog << ":\nliquidEntry: " << liquidEntry << " type: " << hlq->type << " (root:" << rootWMO->liquidType << " group:" << liquidType << ")\n";
        llog.close(); */

        success = success && WriteData(output, &groupLiquid, sizeof(groupLiquid), 1);
        if (liquflags & 1)
        {
            success = success && WriteData(output, hlq, sizeof(WMOLiquidHeader), 1);
            // only need height values, the other values are unknown anyway
            for (uint32 i = 0; success && i < LiquEx_size / sizeof(WMOLiquidVert); ++i)
                success = WriteData(output, &LiquEx[i].height, sizeof(float), 1);
            /// @todo: compress to bit field
            success = success && WriteData(output, LiquBytes, 1, hlq->xtiles * hlq->ytiles);
        }

        if (!success)
            return false;
    }

    triangleCount = nColTriangles;
    return true;
}

uint32 WMOGroup::GetLiquidTypeId(uint32 liquidTypeId)
{
    if (liquidTypeId < 21 && liquidTypeId)
    {
        switch (((static_cast<uint8>(liquidTypeId) - 1) & 3))
        {
            case 0: return ((mogpFlags & 0x80000) != 0) + 13;
            case 1: return 14;
            case 2: return 19;
            case 3: return 20;
            default: break;
        }
    }
    return liquidTypeId;
}

bool WMOGroup::ShouldSkip(WMORoot const* root) const
{
        // skip unreachable
        if (mogpFlags & 0x80)
                return true;

        // skip antiportals
        if (mogpFlags & 0x4000000)
                return true;

       if (groupName < int32(root->GroupNames.size()) && !strcmp(&root->GroupNames[groupName], "antiportal"))
                return true;

        return false;
}

WMOGroup::~WMOGroup()
{
    delete [] MOPY;
    delete [] MOVI;
    delete [] MOVT;
    delete [] MOBA;
    delete hlq;
    delete [] LiquEx;
    delete [] LiquBytes;
}

bool MapObject::Extract(ADT::MODF const& mapObjDef, char const* WmoInstName, uint32 mapID, uint32 tileX, uint32 tileY, FILE* pDirfile)
{
    // destructible wmo, do not dump. we can handle the vmap for these
    // in dynamic tree (gameobject vmaps)
    if ((mapObjDef.Flags & 0x1) != 0)
        return true;

    //-----------add_in _dir_file----------------

    std::string const inputPath = std::string(szWorkDirWmo) + "/" + WmoInstName;
    FILE* input = fopen(inputPath.c_str(), "rb");

    if (!input)
    {
        printf("WMOInstance::WMOInstance: couldn't open %s\n", inputPath.c_str());
        return false;
    }

    int nVertices;
    bool const readSucceeded = fseek(input, 8, SEEK_SET) == 0 &&
        fread(&nVertices, sizeof(int), 1, input) == 1;
    bool const closeSucceeded = fclose(input) == 0;

    if (!readSucceeded || !closeSucceeded)
        return false;
    if (nVertices == 0)
        return true;

    Vec3D position = fixMapObjectPosition(mapObjDef.Position);
    AaBox3D bounds;
    bounds.min = fixCoords(mapObjDef.Bounds.min);
    bounds.max = fixCoords(mapObjDef.Bounds.max);

    float scale = 1.0f;
    uint32 uniqueId = GenerateUniqueObjectId(mapObjDef.UniqueId, 0);
    uint32 flags = MOD_HAS_BOUND;
    if (tileX == 65 && tileY == 65) flags |= MOD_WORLDSPAWN;
    //write mapID, tileX, tileY, Flags, NameSet, UniqueId, Pos, Rot, Scale, Bound_lo, Bound_hi, name
    uint32 nlen = strlen(WmoInstName);
    return WriteData(pDirfile, &mapID, sizeof(mapID), 1) &&
        WriteData(pDirfile, &tileX, sizeof(tileX), 1) &&
        WriteData(pDirfile, &tileY, sizeof(tileY), 1) &&
        WriteData(pDirfile, &flags, sizeof(flags), 1) &&
        WriteData(pDirfile, &mapObjDef.NameSet, sizeof(mapObjDef.NameSet), 1) &&
        WriteData(pDirfile, &uniqueId, sizeof(uniqueId), 1) &&
        WriteData(pDirfile, &position, sizeof(position), 1) &&
        WriteData(pDirfile, &mapObjDef.Rotation, sizeof(mapObjDef.Rotation), 1) &&
        WriteData(pDirfile, &scale, sizeof(scale), 1) &&
        WriteData(pDirfile, &bounds, sizeof(bounds), 1) &&
        WriteData(pDirfile, &nlen, sizeof(nlen), 1) &&
        WriteData(pDirfile, WmoInstName, sizeof(char), nlen);
}
