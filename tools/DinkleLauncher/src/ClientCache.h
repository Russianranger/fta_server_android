#pragma once

#include <windows.h>
#include <tlhelp32.h>

#include <cwchar>
#include <string>
#include <vector>

namespace DinkleLauncher
{
// Refuse links and junctions at every level so deletion stays inside Cache.
inline DWORD DeleteCacheTree(std::wstring const& path)
{
    DWORD const attributes = GetFileAttributesW(path.c_str());
    if (attributes == INVALID_FILE_ATTRIBUTES)
        return GetLastError();
    if (attributes & FILE_ATTRIBUTE_REPARSE_POINT)
        return ERROR_ACCESS_DENIED;
    if (!(attributes & FILE_ATTRIBUTE_DIRECTORY))
        return DeleteFileW(path.c_str()) ? ERROR_SUCCESS : GetLastError();

    WIN32_FIND_DATAW entry{};
    HANDLE const search = FindFirstFileW((path + L"\\*").c_str(), &entry);
    if (search == INVALID_HANDLE_VALUE)
    {
        DWORD const error = GetLastError();
        if (error != ERROR_FILE_NOT_FOUND)
            return error;
    }
    else
    {
        DWORD error = ERROR_SUCCESS;
        do
        {
            if (std::wcscmp(entry.cFileName, L".") != 0 && std::wcscmp(entry.cFileName, L"..") != 0)
            {
                error = DeleteCacheTree(path + L"\\" + entry.cFileName);
                if (error != ERROR_SUCCESS)
                    break;
            }
        } while (FindNextFileW(search, &entry));
        if (error == ERROR_SUCCESS && GetLastError() != ERROR_NO_MORE_FILES)
            error = GetLastError();
        FindClose(search);
        if (error != ERROR_SUCCESS)
            return error;
    }
    return RemoveDirectoryW(path.c_str()) ? ERROR_SUCCESS : GetLastError();
}

inline DWORD CheckClientStopped(std::wstring const& executable)
{
    HANDLE const snapshot = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
    if (snapshot == INVALID_HANDLE_VALUE)
        return GetLastError();

    std::wstring const name = executable.substr(executable.find_last_of(L"\\/") + 1);
    PROCESSENTRY32W entry{};
    entry.dwSize = sizeof(entry);
    DWORD error = ERROR_SUCCESS;
    if (!Process32FirstW(snapshot, &entry))
        error = GetLastError();
    else
    {
        do
        {
            if (_wcsicmp(entry.szExeFile, name.c_str()) != 0)
                continue;
            HANDLE const process = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, entry.th32ProcessID);
            if (!process)
            {
                error = GetLastError();
                // A process that exited during the snapshot cannot hold Cache open.
                if (error == ERROR_INVALID_PARAMETER)
                {
                    error = ERROR_SUCCESS;
                    continue;
                }
                break;
            }
            std::vector<wchar_t> path(32768);
            DWORD length = static_cast<DWORD>(path.size());
            if (!QueryFullProcessImageNameW(process, 0, path.data(), &length))
                error = GetLastError();
            else if (_wcsicmp(path.data(), executable.c_str()) == 0)
                error = ERROR_BUSY;
            CloseHandle(process);
            if (error != ERROR_SUCCESS)
                break;
        } while (Process32NextW(snapshot, &entry));
        if (error == ERROR_SUCCESS && GetLastError() != ERROR_NO_MORE_FILES)
            error = GetLastError();
    }
    CloseHandle(snapshot);
    return error;
}

inline DWORD ClearClientCache(std::wstring const& clientRoot, std::wstring const& executable)
{
    if (clientRoot.empty() || executable.empty())
        return ERROR_INVALID_PARAMETER;
    std::vector<wchar_t> root(32768);
    DWORD const length = GetFullPathNameW(clientRoot.c_str(), static_cast<DWORD>(root.size()),
        root.data(), nullptr);
    if (!length)
        return GetLastError();
    if (length >= root.size())
        return ERROR_FILENAME_EXCED_RANGE;
    std::wstring path(root.data(), length);
    if (path.back() != L'\\')
        path += L'\\';
    // This fixed child is the only deletion target; no shell or wildcard deletion.
    path += L"Cache";
    DWORD const attributes = GetFileAttributesW(path.c_str());
    if (attributes == INVALID_FILE_ATTRIBUTES)
        return GetLastError();
    if (!(attributes & FILE_ATTRIBUTE_DIRECTORY) || (attributes & FILE_ATTRIBUTE_REPARSE_POINT))
        return ERROR_ACCESS_DENIED;
    DWORD const error = CheckClientStopped(executable);
    if (error != ERROR_SUCCESS)
        return error;
    return DeleteCacheTree(path);
}
}
