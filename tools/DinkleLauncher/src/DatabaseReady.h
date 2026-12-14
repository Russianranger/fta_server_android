#pragma once

#include <windows.h>
#include <array>
#include <string>
#include <vector>

namespace DatabaseReady
{
enum class Result { Ready, Retry, ConfigurationError, LibraryError };

inline bool ReadConfig(std::wstring const& path, std::string& text)
{
    HANDLE const file = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE,
        nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file == INVALID_HANDLE_VALUE)
        return false;
    LARGE_INTEGER size{};
    bool success = GetFileSizeEx(file, &size) && size.QuadPart >= 0 && size.QuadPart <= 1024 * 1024;
    if (success)
    {
        text.resize(static_cast<std::size_t>(size.QuadPart));
        DWORD read = 0;
        success = text.empty() || (ReadFile(file, text.data(), static_cast<DWORD>(text.size()), &read, nullptr)
            && read == text.size());
    }
    CloseHandle(file);
    return success;
}

inline std::string Value(std::string const& text, std::string const& key)
{
    std::size_t start = 0;
    while (start < text.size())
    {
        auto const end = text.find('\n', start);
        auto const line = text.substr(start, end == std::string::npos ? end : end - start);
        auto const first = line.find_first_not_of(" \t\r");
        if (first != std::string::npos && line.compare(first, key.size(), key) == 0)
        {
            auto const equals = line.find_first_not_of(" \t", first + key.size());
            if (equals != std::string::npos && line[equals] == '=')
            {
                auto const value = line.find_first_not_of(" \t", equals + 1);
                if (value != std::string::npos && line[value] == '"')
                {
                    auto const quote = line.find('"', value + 1);
                    if (quote != std::string::npos)
                        return line.substr(value + 1, quote - value - 1);
                }
                else if (value != std::string::npos)
                    return line.substr(value, line.find_first_of(" \t\r#", value) - value);
            }
        }
        if (end == std::string::npos)
            break;
        start = end + 1;
    }
    return {};
}

inline std::vector<std::string> Connection(std::string const& config, std::string const& key)
{
    auto const value = Value(config, key);
    std::vector<std::string> parts;
    std::size_t start = 0;
    for (;;)
    {
        auto const end = value.find(';', start);
        parts.push_back(value.substr(start, end == std::string::npos ? end : end - start));
        if (end == std::string::npos)
            break;
        start = end + 1;
    }
    return parts;
}

// Run on a worker. A process or listening port does not prove that InnoDB tables are ready.
// Credentials stay in memory; no shell commands, writes, passwords or server errors are logged.
inline Result Probe(std::wstring const& library, std::string const& auth, std::string const& world)
{
    std::array<std::vector<std::string>, 3> const connections = {
        Connection(auth, "LoginDatabaseInfo"), Connection(world, "CharacterDatabaseInfo"),
        Connection(world, "WorldDatabaseInfo")
    };
    std::array<unsigned int, 3> ports{};
    for (std::size_t i = 0; i < connections.size(); ++i)
    {
        auto const& parts = connections[i];
        if (parts.size() != 5 || parts[0].empty() || parts[4].empty() || parts[1].empty() ||
            parts[1].size() > 5 || parts[1].find_first_not_of("0123456789") != std::string::npos)
            return Result::ConfigurationError;
        ports[i] = static_cast<unsigned int>(std::stoul(parts[1]));
        if (!ports[i] || ports[i] > 65535)
            return Result::ConfigurationError;
    }
    HMODULE dll = LoadLibraryExW(library.c_str(), nullptr, LOAD_WITH_ALTERED_SEARCH_PATH);
    if (!dll)
        return Result::LibraryError;
    auto init = reinterpret_cast<void* (__cdecl*)(void*)>(GetProcAddress(dll, "mysql_init"));
    auto options = reinterpret_cast<int (__cdecl*)(void*, int, void const*)>(GetProcAddress(dll, "mysql_options"));
    auto connect = reinterpret_cast<void* (__cdecl*)(void*, char const*, char const*, char const*,
        char const*, unsigned int, char const*, unsigned long)>(GetProcAddress(dll, "mysql_real_connect"));
    auto query = reinterpret_cast<int (__cdecl*)(void*, char const*)>(GetProcAddress(dll, "mysql_query"));
    auto result = reinterpret_cast<void* (__cdecl*)(void*)>(GetProcAddress(dll, "mysql_store_result"));
    auto freeResult = reinterpret_cast<void (__cdecl*)(void*)>(GetProcAddress(dll, "mysql_free_result"));
    auto close = reinterpret_cast<void (__cdecl*)(void*)>(GetProcAddress(dll, "mysql_close"));
    auto threadEnd = reinterpret_cast<void (__cdecl*)()>(GetProcAddress(dll, "mysql_thread_end"));
    Result status = Result::LibraryError;
    if (init && options && connect && query && result && freeResult && close)
    {
        status = Result::Ready;
        std::array<char const*, 3> const queries = {
            "SELECT id FROM realmlist LIMIT 1", "SELECT guid FROM characters LIMIT 1",
            "SELECT entry FROM creature_template LIMIT 1"
        };
        for (std::size_t i = 0; i < connections.size(); ++i)
        {
            auto const& parts = connections[i];
            void* db = init(nullptr);
            status = Result::Retry;
            if (!db)
                break;
            unsigned int const timeout = 2;
            options(db, 0, &timeout); // MYSQL_OPT_CONNECT_TIMEOUT
            options(db, 11, &timeout); // MYSQL_OPT_READ_TIMEOUT
            options(db, 12, &timeout); // MYSQL_OPT_WRITE_TIMEOUT
            if (connect(db, parts[0].c_str(), parts[2].c_str(), parts[3].c_str(),
                parts[4].c_str(), ports[i], nullptr, 0) && query(db, queries[i]) == 0)
            {
                if (void* rows = result(db))
                {
                    freeResult(rows); // Empty characters tables are valid, too.
                    status = Result::Ready;
                }
            }
            close(db);
            if (status != Result::Ready)
                break;
        }
    }
    if (threadEnd)
        threadEnd();
    FreeLibrary(dll);
    return status;
}
}
