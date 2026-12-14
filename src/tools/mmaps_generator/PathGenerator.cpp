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

#include "Config.h"
#include "MapDefines.h"
#include "MapBuilder.h"
#include "PathCommon.h"
#include "Timer.h"
#include "Util.h"
#include <boost/filesystem.hpp>
#include <charconv>
#include <cstdlib>
#include <limits>
#include <string_view>

using namespace MMAP;

namespace
{
    bool ParseUnsigned(std::string_view value, unsigned int& result)
    {
        if (value.empty())
            return false;

        auto const parseResult = std::from_chars(value.data(), value.data() + value.size(), result);
        return parseResult.ec == std::errc{} && parseResult.ptr == value.data() + value.size();
    }
}

bool checkDirectories(std::string const& dataDirPath, bool debugOutput)
{
    std::vector<std::string> dirFiles;

    if (getDirContents(dirFiles, (std::filesystem::path(dataDirPath) / "maps").string()) == LISTFILE_DIRECTORY_NOT_FOUND || dirFiles.empty())
    {
        printf("'maps' directory is empty or does not exist\n");
        return false;
    }

    dirFiles.clear();
    if (getDirContents(dirFiles, (std::filesystem::path(dataDirPath) / "vmaps").string(), "*.vmtree") == LISTFILE_DIRECTORY_NOT_FOUND || dirFiles.empty())
    {
        printf("'vmaps' directory is empty or does not exist\n");
        return false;
    }

    dirFiles.clear();
    if (getDirContents(dirFiles, (std::filesystem::path(dataDirPath) / "mmaps").string()) == LISTFILE_DIRECTORY_NOT_FOUND)
    {
        return boost::filesystem::create_directory((std::filesystem::path(dataDirPath) / "mmaps").string());
    }

    dirFiles.clear();
    if (debugOutput && getDirContents(dirFiles, (std::filesystem::path(dataDirPath) / "meshes").string()) == LISTFILE_DIRECTORY_NOT_FOUND)
    {
        printf("'meshes' directory does not exist creating...\n");
        return boost::filesystem::create_directory((std::filesystem::path(dataDirPath) / "meshes").string());
    }

    return true;
}

bool handleArgs(int argc, char** argv,
                int& mapnum,
                int& tileX,
                int& tileY,
                std::string& configFilePath,
                bool& silent,
                bool& force,
                char*& file,
                unsigned int& threads)
{
    bool hasCustomConfigPath = false;
    for (int i = 1; i < argc; ++i)
    {
        if (strcmp(argv[i], "--config") == 0)
        {
            if (++i >= argc)
                return false;

            hasCustomConfigPath = true;
            configFilePath = argv[i];
        }
        else if (strcmp(argv[i], "--threads") == 0)
        {
            if (++i >= argc)
                return false;
            if (!ParseUnsigned(argv[i], threads))
                return false;
        }
        else if (strcmp(argv[i], "--file") == 0)
        {
            if (++i >= argc)
                return false;
            file = argv[i];
        }
        else if (strcmp(argv[i], "--tile") == 0)
        {
            if (++i >= argc)
                return false;

            std::string_view const tile(argv[i]);
            std::size_t const comma = tile.find(',');
            if (comma == std::string_view::npos || comma == 0 || comma + 1 == tile.size() ||
                tile.find(',', comma + 1) != std::string_view::npos)
                return false;

            unsigned int parsedTileX = 0;
            unsigned int parsedTileY = 0;
            if (!ParseUnsigned(tile.substr(0, comma), parsedTileX) ||
                !ParseUnsigned(tile.substr(comma + 1), parsedTileY) ||
                parsedTileX >= MAX_NUMBER_OF_GRIDS || parsedTileY >= MAX_NUMBER_OF_GRIDS)
            {
                printf("invalid tile coords.\n");
                return false;
            }

            tileX = static_cast<int>(parsedTileX);
            tileY = static_cast<int>(parsedTileY);
        }
        else if (strcmp(argv[i], "--silent") == 0)
        {
            silent = true;
        }
        else if (strcmp(argv[i], "--force") == 0)
        {
            force = true;
        }
        else
        {
            unsigned int map = 0;
            if (!ParseUnsigned(argv[i], map) || map > static_cast<unsigned int>(std::numeric_limits<int>::max()))
            {
                printf("invalid map id\n");
                return false;
            }

            mapnum = static_cast<int>(map);
        }
    }

    if (!hasCustomConfigPath)
    {
        FILE* f = fopen(configFilePath.c_str(), "r");
        if (!f)
        {
            auto execRelPath = std::filesystem::path(executableDirectoryPath())/configFilePath;
            f = fopen(execRelPath.string().c_str(), "r");
            if (!f)
            {
                printf("Failed to load configuration. Ensure that 'mmaps-config.yaml' exists in the current directory or specify its path using the --config option.'\n");
                return false;
            }
            configFilePath = execRelPath.string();
        }
        fclose(f);
    }

    return true;
}

int finish(char const* message, int returnValue)
{
    printf("%s", message);
    getchar(); // Wait for user input
    return returnValue;
}

int main(int argc, char** argv)
{
    unsigned int threads = std::thread::hardware_concurrency();
    int mapnum = -1;
    int tileX = -1, tileY = -1;
    bool silent = false;
    bool force = false;
    char* file = nullptr;
    std::string configFilePath = "mmaps-config.yaml";
    bool validParam = handleArgs(argc, argv, mapnum,
                                 tileX, tileY, configFilePath, silent, force, file, threads);

    if (!validParam)
        return silent ? -1 : finish("You have specified invalid parameters", -1);

    auto config = Config::FromFile(configFilePath);
    if (!config)
        return silent ? -1 : finish("Failed to load configuration. Ensure that 'mmaps-config.yaml' exists in the current directory or specify its path using the --config option.", -1);

    if (mapnum == -1 && config->IsDebugOutputEnabled())
    {
        if (silent)
            return -2;

        printf("You have specified debug output, but didn't specify a map to generate.\n");
        printf("This will generate debug output for ALL maps.\n");
        printf("Are you sure you want to continue? (y/n) ");
        if (getchar() != 'y')
            return 0;
    }

    if (!checkDirectories(config->DataDirPath(), config->IsDebugOutputEnabled()))
        return silent ? -3 : finish("Press ENTER to close...", -3);

    MapBuilder builder(&config.value(), mapnum, threads, force);

    uint32 start = getMSTime();
    bool buildSucceeded;
    if (file)
        buildSucceeded = builder.buildMeshFromFile(file);
    else if (tileX > -1 && tileY > -1 && mapnum >= 0)
        buildSucceeded = builder.buildSingleTile(mapnum, tileX, tileY);
    else if (mapnum >= 0)
        buildSucceeded = builder.buildMaps(uint32(mapnum));
    else
        buildSucceeded = builder.buildMaps({});

    if (!buildSucceeded)
        return silent ? EXIT_FAILURE : finish("MMAP generation failed; output is incomplete.\n", EXIT_FAILURE);

    if (!silent)
        printf("Finished. MMAPS were built in %s\n", secsToTimeString(GetMSTimeDiffToNow(start) / 1000).c_str());
    return 0;
}
