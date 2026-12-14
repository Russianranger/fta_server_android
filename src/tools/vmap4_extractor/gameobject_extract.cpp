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

#include "adtfile.h"
#include "dbcfile.h"
#include "model.h"
#include "vmapexport.h"
#include <cerrno>
#include <cstdio>

bool ExtractSingleModel(std::string& fname, bool* fatalIo)
{
    if (fatalIo)
        *fatalIo = false;

    if (fname.length() < 4)
        return false;

    std::string extension = fname.substr(fname.length() - 4, 4);
    if (extension == ".mdx" || extension == ".MDX" || extension == ".mdl" || extension == ".MDL")
    {
        // replace .mdx -> .m2
        fname.erase(fname.length() - 2, 2);
        fname.append("2");
    }
    // >= 3.1.0 ADT MMDX section store filename.m2 filenames for corresponded .m2 file
    // nothing do

    std::string originalName = fname;

    char* name = GetPlainName((char*)fname.c_str());
    fixnamen(name, strlen(name));
    fixname2(name, strlen(name));

    std::string output(szWorkDirWmo);
    output += "/";
    output += name;

    if (FileExists(output.c_str()))
        return true;

    Model mdl(originalName);
    if (!mdl.open())
        return false;

    bool const result = mdl.ConvertToVMAPModel(output.c_str());
    if (!result && fatalIo)
        *fatalIo = true;
    return result;
}

bool ExtractGameobjectModels()
{
    printf("Extracting GameObject models...");
    DBCFile dbc("DBFilesClient\\GameObjectDisplayInfo.dbc");
    if (!dbc.open())
    {
        printf("Fatal error: Invalid GameObjectDisplayInfo.dbc file format!\n");
        return false;
    }

    std::string basepath = szWorkDirWmo;
    basepath += "/";
    std::string path;

    std::string modelListPath = basepath + "temp_gameobject_models";
    FILE* model_list = fopen(modelListPath.c_str(), "wb");
    if (!model_list)
    {
        printf("Fatal error: Could not open file %s\n", modelListPath.c_str());
        return false;
    }

    bool success = fwrite(VMAP::RAW_VMAP_MAGIC, 1, 8, model_list) == 8;

    for (auto const& it : dbc)
    {
        if (!success)
            break;

        path = it.getString(1);

        if (path.length() < 4)
            continue;

        fixnamen((char*)path.c_str(), path.size());
        char* name = GetPlainName((char*)path.c_str());
        fixname2(name, strlen(name));

        char* ch_ext = GetExtension(name);
        if (!ch_ext)
            continue;

        strToLower(ch_ext);

        bool result = false;
        bool fatalIo = false;
        uint8 isWmo = 0;
        if (!strcmp(ch_ext, ".wmo"))
        {
            isWmo = 1;
            result = ExtractSingleWmo(path, &fatalIo);
        }
        else if (!strcmp(ch_ext, ".mdl"))
        {
            /// @todo: extract .mdl files, if needed
            continue;
        }
        else //if (!strcmp(ch_ext, ".mdx") || !strcmp(ch_ext, ".m2"))
        {
            result = ExtractSingleModel(path, &fatalIo);
        }

        if (fatalIo)
        {
            success = false;
            break;
        }

        if (result)
        {
            uint32 displayId = it.getUInt(0);
            uint32 path_length = strlen(name);
            success = fwrite(&displayId, sizeof(uint32), 1, model_list) == 1 &&
                fwrite(&isWmo, sizeof(uint8), 1, model_list) == 1 &&
                fwrite(&path_length, sizeof(uint32), 1, model_list) == 1 &&
                fwrite(name, sizeof(char), path_length, model_list) == path_length;
        }
    }

    if (fclose(model_list) != 0)
        success = false;

    if (!success)
    {
        if (remove(modelListPath.c_str()) != 0 && errno != ENOENT)
            printf("Fatal error: Could not remove incomplete file %s\n", modelListPath.c_str());
        printf("Fatal error: Could not completely write file %s\n", modelListPath.c_str());
        return false;
    }

    printf("Done!\n");
    return true;
}
