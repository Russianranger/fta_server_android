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

#include "model.h"
#include "adtfile.h"
#include "mpq_libmpq04.h"
#include "vmapexport.h"
#include "wmo.h"
#include <G3D/Quat.h>
#include <cassert>
#include <cerrno>
#include <cmath>
#include <cstdio>
#include <limits>

namespace
{
    bool WriteData(FILE* file, void const* data, std::size_t elementSize, std::size_t count)
    {
        return !count || fwrite(data, elementSize, count, file) == count;
    }
}

Model::Model(std::string& filename) : filename(filename), header(), vertices(nullptr), indices(nullptr)
{
}

bool Model::open()
{
    MPQFile f(filename.c_str());

    if (f.isEof())
    {
        f.close();
        // Do not show this error on console to avoid confusion, the extractor can continue working even if some models fail to load
        //printf("Error loading model %s\n", filename.c_str());
        return false;
    }

    _unload();

    memcpy(&header, f.getBuffer(), sizeof(ModelHeader));
    if (header.nBoundingTriangles > 0)
    {
        f.seek(0);
        f.seekRelative(header.ofsBoundingVertices);
        vertices = new Vec3D[header.nBoundingVertices];
        f.read(vertices, header.nBoundingVertices * 12);
        for (uint32 i = 0; i < header.nBoundingVertices; i++)
            vertices[i] = fixCoordSystem(vertices[i]);
        f.seek(0);
        f.seekRelative(header.ofsBoundingTriangles);
        indices = new uint16[header.nBoundingTriangles];
        f.read(indices, header.nBoundingTriangles * 2);
        f.close();
    }
    else
    {
        //printf("not included %s\n", filename.c_str());
        f.close();
        return false;
    }
    return true;
}

bool Model::ConvertToVMAPModel(char const* outfilename)
{
    int N[12] = {0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0};
    FILE* output = fopen(outfilename, "wb");
    if (!output)
    {
        printf("Can't create the output file '%s'\n", outfilename);
        return false;
    }
    uint32 nVertices = header.nBoundingVertices;
    uint32 nofgroups = 1;
    uint32 branches = 1;
    int wsize;
    wsize = sizeof(branches) + sizeof(uint32) * branches;
    uint32 nIndexes = header.nBoundingTriangles;
    bool success = WriteData(output, VMAP::RAW_VMAP_MAGIC, 8, 1) &&
        WriteData(output, &nVertices, sizeof(nVertices), 1) &&
        WriteData(output, &nofgroups, sizeof(nofgroups), 1) &&
        WriteData(output, N, sizeof(uint32), 3) && // rootwmoid, flags, groupid
        WriteData(output, N, sizeof(float), 6) && // bbox, only needed for WMO currently
        WriteData(output, N, sizeof(uint32), 1) && // liquidflags
        WriteData(output, "GRP ", 4, 1) &&
        WriteData(output, &wsize, sizeof(wsize), 1) &&
        WriteData(output, &branches, sizeof(branches), 1) &&
        WriteData(output, &nIndexes, sizeof(nIndexes), 1) &&
        WriteData(output, "INDX", 4, 1);
    wsize = sizeof(uint32) + sizeof(unsigned short) * nIndexes;
    success = success && WriteData(output, &wsize, sizeof(wsize), 1) &&
        WriteData(output, &nIndexes, sizeof(nIndexes), 1);
    if (nIndexes > 0)
    {
        for (uint32 i = 0; i < nIndexes; ++i)
        {
            if ((i % 3) - 1 == 0 && i + 1 < nIndexes)
            {
                uint16 tmp = indices[i];
                indices[i] = indices[i + 1];
                indices[i + 1] = tmp;
            }
        }
        success = success && WriteData(output, indices, sizeof(unsigned short), nIndexes);
    }
    success = success && WriteData(output, "VERT", 4, 1);
    wsize = sizeof(int) + sizeof(float) * 3 * nVertices;
    success = success && WriteData(output, &wsize, sizeof(wsize), 1) &&
        WriteData(output, &nVertices, sizeof(nVertices), 1);
    if (nVertices > 0)
    {
        for (uint32 vpos = 0; vpos < nVertices; ++vpos)
        {
            float tmp = vertices[vpos].y;
            vertices[vpos].y = -vertices[vpos].z;
            vertices[vpos].z = tmp;
        }

        success = success && WriteData(output, vertices, sizeof(float) * 3, nVertices);
    }

    if (fclose(output) != 0)
        success = false;

    if (!success)
    {
        if (remove(outfilename) != 0 && errno != ENOENT)
            printf("Could not remove incomplete model output '%s'\n", outfilename);
        printf("Failed completely writing model output '%s'\n", outfilename);
    }

    return success;
}

Vec3D fixCoordSystem(Vec3D const& v)
{
    return Vec3D(v.x, v.z, -v.y);
}

bool Doodad::Extract(ADT::MDDF const& doodadDef, char const* ModelInstName, uint32 mapID, uint32 tileX, uint32 tileY, FILE* pDirfile)
{
    if (!doodadDef.Scale)
    {
        printf("Skipping zero-scale doodad spawn %u ('%s') on map %u tile %u,%u.\n",
            doodadDef.UniqueId, ModelInstName, mapID, tileX, tileY);
        return true;
    }

    std::string const inputPath = std::string(szWorkDirWmo) + "/" + ModelInstName;
    FILE* input = fopen(inputPath.c_str(), "rb");

    if (!input)
        return errno == ENOENT;

    int nVertices;
    bool const readSucceeded = fseek(input, 8, SEEK_SET) == 0 &&
        fread(&nVertices, sizeof(int), 1, input) == 1;
    bool const closeSucceeded = fclose(input) == 0;

    if (!readSucceeded || !closeSucceeded)
        return false;
    if (nVertices == 0)
        return true;

    // scale factor - divide by 1024. blizzard devs must be on crack, why not just use a float?
    float sc = doodadDef.Scale / 1024.0f;

    Vec3D position = fixCoords(doodadDef.Position);

    uint16 nameSet = 0;// not used for models
    uint32 uniqueId = GenerateUniqueObjectId(doodadDef.UniqueId, 0);
    uint32 tcflags = MOD_M2;
    if (tileX == 65 && tileY == 65)
        tcflags |= MOD_WORLDSPAWN;

    //write mapID, tileX, tileY, Flags, NameSet, UniqueId, Pos, Rot, Scale, name
    uint32 nlen = strlen(ModelInstName);
    return WriteData(pDirfile, &mapID, sizeof(mapID), 1) &&
        WriteData(pDirfile, &tileX, sizeof(tileX), 1) &&
        WriteData(pDirfile, &tileY, sizeof(tileY), 1) &&
        WriteData(pDirfile, &tcflags, sizeof(tcflags), 1) &&
        WriteData(pDirfile, &nameSet, sizeof(nameSet), 1) &&
        WriteData(pDirfile, &uniqueId, sizeof(uniqueId), 1) &&
        WriteData(pDirfile, &position, sizeof(position), 1) &&
        WriteData(pDirfile, &doodadDef.Rotation, sizeof(doodadDef.Rotation), 1) &&
        WriteData(pDirfile, &sc, sizeof(sc), 1) &&
        WriteData(pDirfile, &nlen, sizeof(nlen), 1) &&
        WriteData(pDirfile, ModelInstName, sizeof(char), nlen);
}

bool Doodad::ExtractSet(WMODoodadData const& doodadData, ADT::MODF const& wmo, uint32 mapID, uint32 tileX, uint32 tileY, FILE* pDirfile)
{
    if (wmo.DoodadSet >= doodadData.Sets.size())
        return true;

    Vec3D const mapObjectPosition = fixMapObjectPosition(wmo.Position);
    G3D::Vector3 wmoPosition(mapObjectPosition.x, mapObjectPosition.y, mapObjectPosition.z);
    G3D::Matrix3 wmoRotation = G3D::Matrix3::fromEulerAnglesZYX(G3D::toRadians(wmo.Rotation.y), G3D::toRadians(wmo.Rotation.x), G3D::toRadians(wmo.Rotation.z));

    uint16 doodadId = 0;
    WMO::MODS const& doodadSetData = doodadData.Sets[wmo.DoodadSet];
    for (uint16 doodadIndex : doodadData.References)
    {
        if (doodadIndex < doodadSetData.StartIndex ||
            doodadIndex >= doodadSetData.StartIndex + doodadSetData.Count ||
            doodadIndex >= doodadData.Spawns.size())
            continue;

        WMO::MODD const& doodad = doodadData.Spawns[doodadIndex];

        if (!std::isfinite(doodad.Scale) || doodad.Scale <= 0.0f)
        {
            printf("Skipping invalid-scale WMO doodad %u on map %u tile %u,%u.\n",
                doodadIndex, mapID, tileX, tileY);
            continue;
        }

        std::string modelInstName = GetPlainName(&doodadData.Paths[doodad.NameIndex]);
        uint32 nlen = static_cast<uint32>(modelInstName.size());
        fixnamen(modelInstName.data(), nlen);
        fixname2(modelInstName.data(), nlen);
        if (nlen > 3)
        {
            char const* extension = &modelInstName[nlen - 4];
            if (!strcmp(extension, ".mdx") || !strcmp(extension, ".mdl"))
            {
                modelInstName[nlen - 2] = '2';
                modelInstName.resize(--nlen);
            }
        }

        std::string const inputPath = std::string(szWorkDirWmo) + "/" + modelInstName;
        FILE* input = fopen(inputPath.c_str(), "rb");
        if (!input)
        {
            if (errno == ENOENT)
                continue;
            return false;
        }

        int nVertices;
        bool const readSucceeded = fseek(input, 8, SEEK_SET) == 0 &&
            fread(&nVertices, sizeof(int), 1, input) == 1;
        bool const closeSucceeded = fclose(input) == 0;

        if (!readSucceeded || !closeSucceeded)
            return false;
        if (nVertices == 0)
            continue;

        assert(doodadId < std::numeric_limits<uint16>::max());
        ++doodadId;

        G3D::Vector3 position = wmoPosition + (wmoRotation * G3D::Vector3(doodad.Position.x, doodad.Position.y, doodad.Position.z));

        Vec3D rotation;
        (G3D::Quat(doodad.Rotation.X, doodad.Rotation.Y, doodad.Rotation.Z, doodad.Rotation.W)
            .toRotationMatrix() * wmoRotation)
            .toEulerAnglesXYZ(rotation.z, rotation.x, rotation.y);

        rotation.z = G3D::toDegrees(rotation.z);
        rotation.x = G3D::toDegrees(rotation.x);
        rotation.y = G3D::toDegrees(rotation.y);

        uint16 nameSet = 0;     // not used for models
        uint32 uniqueId = GenerateUniqueObjectId(wmo.UniqueId, doodadId);
        uint32 tcflags = MOD_M2;
        if (tileX == 65 && tileY == 65)
            tcflags |= MOD_WORLDSPAWN;

        //write mapID, tileX, tileY, Flags, NameSet, UniqueId, Pos, Rot, Scale, name
        if (!WriteData(pDirfile, &mapID, sizeof(mapID), 1) ||
            !WriteData(pDirfile, &tileX, sizeof(tileX), 1) ||
            !WriteData(pDirfile, &tileY, sizeof(tileY), 1) ||
            !WriteData(pDirfile, &tcflags, sizeof(tcflags), 1) ||
            !WriteData(pDirfile, &nameSet, sizeof(nameSet), 1) ||
            !WriteData(pDirfile, &uniqueId, sizeof(uniqueId), 1) ||
            !WriteData(pDirfile, &position, sizeof(position), 1) ||
            !WriteData(pDirfile, &rotation, sizeof(rotation), 1) ||
            !WriteData(pDirfile, &doodad.Scale, sizeof(doodad.Scale), 1) ||
            !WriteData(pDirfile, &nlen, sizeof(nlen), 1) ||
            !WriteData(pDirfile, modelInstName.data(), sizeof(char), nlen))
            return false;
    }

    return true;
}
