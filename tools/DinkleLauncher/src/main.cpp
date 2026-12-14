#include <windows.h>
#include <commctrl.h>
#include <shellapi.h>
#include <shlobj.h>
#include <tlhelp32.h>

#include "resource.h"
#include "ClientCache.h"
#include "DatabaseReady.h"

#include <algorithm>
#include <chrono>
#include <future>
#include <cwchar>
#include <string>
#include <vector>

namespace
{
constexpr wchar_t WINDOW_CLASS[] = L"DinklepackLauncherWindow";
constexpr UINT_PTR STATUS_TIMER = 1;
constexpr UINT STATUS_INTERVAL_MS = 500;

constexpr int ID_START_ALL = 1001;
constexpr int ID_STOP_ALL = 1002;
constexpr int ID_RESTART_WORLD = 1003;
constexpr int ID_OPEN_LOGS = 1004;
constexpr int ID_OPEN_CONFIGS = 1005;
constexpr int ID_SET_CLIENT_FOLDER = 1006;
constexpr int ID_LAUNCH_CLIENT = 1007;
constexpr int ID_DELETE_CLIENT_CACHE = 1037;
constexpr int ID_ORDER_PIZZA = 1008;
constexpr int ID_OPEN_PATREON = 1009;
constexpr int ID_AUTO_RESTART_WORLD = 1010;

enum class Operation
{
    Idle,
    StartingMySql,
    StartingAuth,
    StartingWorld,
    StoppingWorld,
    StoppingAuth,
    StoppingMySql,
    RestartStoppingWorld,
    RestartStartingWorld,
    AutoRestartWaiting
};

HINSTANCE g_instance = nullptr;
HWND g_window = nullptr;
HWND g_mysqlStatus = nullptr;
HWND g_authStatus = nullptr;
HWND g_worldStatus = nullptr;
HWND g_worldUptime = nullptr;
HWND g_autoRestartCheckbox = nullptr;
HWND g_message = nullptr;
HWND g_startButton = nullptr;
HWND g_stopButton = nullptr;
HWND g_restartButton = nullptr;
HWND g_clientPath = nullptr;
HWND g_launchClientButton = nullptr;
HWND g_deleteClientCacheButton = nullptr;
HFONT g_titleFont = nullptr;
HFONT g_normalFont = nullptr;
HFONT g_statusFont = nullptr;
HFONT g_pizzaFont = nullptr;
HBRUSH g_backgroundBrush = nullptr;
HICON g_appIcon = nullptr;
std::wstring g_root;
std::wstring g_clientRoot;
Operation g_operation = Operation::Idle;
ULONGLONG g_phaseStarted = 0;
std::future<DatabaseReady::Result> g_databaseProbe;
ULONGLONG g_nextDatabaseProbe = 0;
unsigned int g_databaseReadyChecks = 0;
DWORD g_databaseProbePid = 0;
DWORD g_lastObservedWorldPid = 0;
bool g_autoRestartWorld = false;
bool g_worldRestartSuppressed = false;

std::wstring JoinPath(std::wstring const& left, std::wstring const& right)
{
    if (left.empty())
        return right;
    if (left.back() == L'\\' || left.back() == L'/')
        return left + right;
    return left + L"\\" + right;
}

bool FileExists(std::wstring const& path)
{
    DWORD const attributes = GetFileAttributesW(path.c_str());
    return attributes != INVALID_FILE_ATTRIBUTES && !(attributes & FILE_ATTRIBUTE_DIRECTORY);
}

bool DirectoryExists(std::wstring const& path)
{
    DWORD const attributes = GetFileAttributesW(path.c_str());
    return attributes != INVALID_FILE_ATTRIBUTES && (attributes & FILE_ATTRIBUTE_DIRECTORY);
}

std::wstring GetExecutableDirectory()
{
    std::vector<wchar_t> buffer(32768);
    DWORD const length = GetModuleFileNameW(nullptr, buffer.data(), static_cast<DWORD>(buffer.size()));
    if (!length || length >= buffer.size())
        return L".";
    std::wstring path(buffer.data(), length);
    std::wstring::size_type const slash = path.find_last_of(L"\\/");
    return slash == std::wstring::npos ? L"." : path.substr(0, slash);
}

std::wstring FormatWindowsError(DWORD error)
{
    wchar_t* raw = nullptr;
    DWORD const size = FormatMessageW(FORMAT_MESSAGE_ALLOCATE_BUFFER | FORMAT_MESSAGE_FROM_SYSTEM |
        FORMAT_MESSAGE_IGNORE_INSERTS, nullptr, error, 0, reinterpret_cast<wchar_t*>(&raw), 0, nullptr);
    std::wstring result = size && raw ? std::wstring(raw, size) : L"Windows error " + std::to_wstring(error);
    if (raw)
        LocalFree(raw);
    while (!result.empty() && (result.back() == L'\r' || result.back() == L'\n' || result.back() == L' '))
        result.pop_back();
    return result;
}

std::string ToUtf8(std::wstring const& value)
{
    if (value.empty())
        return {};
    int const length = WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, value.data(),
        static_cast<int>(value.size()), nullptr, 0, nullptr, nullptr);
    if (length <= 0)
        return {};
    std::string result(static_cast<std::size_t>(length), '\0');
    WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, value.data(), static_cast<int>(value.size()),
        result.data(), length, nullptr, nullptr);
    return result;
}

std::wstring FromUtf8(std::string const& value)
{
    if (value.empty())
        return {};
    int const length = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, value.data(),
        static_cast<int>(value.size()), nullptr, 0);
    if (length <= 0)
        return {};
    std::wstring result(static_cast<std::size_t>(length), L'\0');
    MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, value.data(), static_cast<int>(value.size()),
        result.data(), length);
    return result;
}

std::wstring SettingsPath()
{
    return JoinPath(g_root, L"DinklepackLauncher.conf");
}

std::string ReadSettingsFile()
{
    HANDLE file = CreateFileW(SettingsPath().c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr,
        OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file == INVALID_HANDLE_VALUE)
        return {};

    LARGE_INTEGER size{};
    if (!GetFileSizeEx(file, &size) || size.QuadPart < 0 || size.QuadPart > 1024 * 1024)
    {
        CloseHandle(file);
        return {};
    }
    std::string contents(static_cast<std::size_t>(size.QuadPart), '\0');
    DWORD bytesRead = 0;
    BOOL const read = contents.empty() || ReadFile(file, contents.data(), static_cast<DWORD>(contents.size()),
        &bytesRead, nullptr);
    CloseHandle(file);
    if (!read)
        return {};
    contents.resize(bytesRead);
    return contents;
}

std::wstring ReadSetting(std::string const& key)
{
    std::string const contents = ReadSettingsFile();
    std::string const prefix = key + "=";
    std::size_t start = 0;
    while (start < contents.size())
    {
        std::size_t const end = contents.find('\n', start);
        std::string line = contents.substr(start,
            end == std::string::npos ? std::string::npos : end - start);
        if (!line.empty() && line.back() == '\r')
            line.pop_back();
        if (line.rfind(prefix, 0) == 0)
            return FromUtf8(line.substr(prefix.size()));
        if (end == std::string::npos)
            break;
        start = end + 1;
    }
    return {};
}

bool WriteSetting(std::string const& key, std::wstring value)
{
    value.erase(std::remove(value.begin(), value.end(), L'\r'), value.end());
    value.erase(std::remove(value.begin(), value.end(), L'\n'), value.end());
    std::string const replacement = key + "=" + ToUtf8(value);
    std::string const prefix = key + "=";
    std::string const contents = ReadSettingsFile();
    std::string updated;
    bool replaced = false;
    std::size_t start = 0;
    while (start < contents.size())
    {
        std::size_t const end = contents.find('\n', start);
        std::string line = contents.substr(start,
            end == std::string::npos ? std::string::npos : end - start);
        if (!line.empty() && line.back() == '\r')
            line.pop_back();
        if (line.rfind(prefix, 0) == 0)
        {
            line = replacement;
            replaced = true;
        }
        if (!line.empty())
            updated += line + "\n";
        if (end == std::string::npos)
            break;
        start = end + 1;
    }
    if (!replaced)
        updated += replacement + "\n";

    std::wstring const temporary = SettingsPath() + L".tmp";
    HANDLE file = CreateFileW(temporary.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS,
        FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file == INVALID_HANDLE_VALUE)
        return false;
    if (updated.size() > MAXDWORD)
    {
        CloseHandle(file);
        DeleteFileW(temporary.c_str());
        return false;
    }
    DWORD written = 0;
    BOOL const success = WriteFile(file, updated.data(), static_cast<DWORD>(updated.size()), &written, nullptr) &&
        written == static_cast<DWORD>(updated.size()) && FlushFileBuffers(file);
    CloseHandle(file);
    if (!success || !MoveFileExW(temporary.c_str(), SettingsPath().c_str(),
        MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH))
    {
        DeleteFileW(temporary.c_str());
        return false;
    }
    return true;
}

std::wstring ClientExecutable()
{
    if (g_clientRoot.empty())
        return {};
    wchar_t const* candidates[] = { L"Wow.exe", L"WoW.exe", L"Wow-64.exe" };
    for (wchar_t const* candidate : candidates)
    {
        std::wstring const path = JoinPath(g_clientRoot, candidate);
        if (FileExists(path))
            return path;
    }
    return {};
}

void SetMessage(std::wstring const& message)
{
    SetWindowTextW(g_message, message.c_str());
}

bool SamePath(std::wstring const& left, std::wstring const& right)
{
    return _wcsicmp(left.c_str(), right.c_str()) == 0;
}

DWORD FindPackProcess(std::wstring const& executableName, std::wstring const& relativePath)
{
    std::wstring const expectedPath = JoinPath(g_root, relativePath);
    HANDLE snapshot = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
    if (snapshot == INVALID_HANDLE_VALUE)
        return 0;

    PROCESSENTRY32W entry{};
    entry.dwSize = sizeof(entry);
    DWORD result = 0;
    if (Process32FirstW(snapshot, &entry))
    {
        do
        {
            if (_wcsicmp(entry.szExeFile, executableName.c_str()) != 0)
                continue;

            HANDLE process = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, entry.th32ProcessID);
            if (!process)
                continue;
            std::vector<wchar_t> path(32768);
            DWORD length = static_cast<DWORD>(path.size());
            if (QueryFullProcessImageNameW(process, 0, path.data(), &length) &&
                SamePath(std::wstring(path.data(), length), expectedPath))
            {
                result = entry.th32ProcessID;
                CloseHandle(process);
                break;
            }
            CloseHandle(process);
        } while (Process32NextW(snapshot, &entry));
    }
    CloseHandle(snapshot);
    return result;
}

DWORD MySqlPid()
{
    return FindPackProcess(L"mysqld.exe", L"mysql\\bin\\mysqld.exe");
}

DWORD AuthPid()
{
    return FindPackProcess(L"authserver.exe", L"authserver.exe");
}

DWORD WorldPid()
{
    return FindPackProcess(L"worldserver.exe", L"worldserver.exe");
}

std::wstring FormatUptime(ULONGLONG seconds)
{
    ULONGLONG const days = seconds / 86400;
    seconds %= 86400;
    ULONGLONG const hours = seconds / 3600;
    seconds %= 3600;
    ULONGLONG const minutes = seconds / 60;
    seconds %= 60;

    if (days)
        return std::to_wstring(days) + L"d " + std::to_wstring(hours) + L"h " + std::to_wstring(minutes) + L"m";
    if (hours)
        return std::to_wstring(hours) + L"h " + std::to_wstring(minutes) + L"m " + std::to_wstring(seconds) + L"s";
    return std::to_wstring(minutes) + L"m " + std::to_wstring(seconds) + L"s";
}

std::wstring WorldUptime(DWORD processId)
{
    if (!processId)
        return L"World uptime: --";

    HANDLE const process = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, processId);
    if (!process)
        return L"World uptime: unavailable";

    FILETIME creation{};
    FILETIME exitTime{};
    FILETIME kernel{};
    FILETIME user{};
    FILETIME now{};
    bool const receivedTimes = GetProcessTimes(process, &creation, &exitTime, &kernel, &user) != FALSE;
    CloseHandle(process);
    if (!receivedTimes)
        return L"World uptime: unavailable";

    GetSystemTimeAsFileTime(&now);
    ULARGE_INTEGER created{};
    created.LowPart = creation.dwLowDateTime;
    created.HighPart = creation.dwHighDateTime;
    ULARGE_INTEGER current{};
    current.LowPart = now.dwLowDateTime;
    current.HighPart = now.dwHighDateTime;
    if (current.QuadPart < created.QuadPart)
        return L"World uptime: unavailable";

    return L"World uptime: " + FormatUptime((current.QuadPart - created.QuadPart) / 10000000ULL);
}

bool StartPackProcess(std::wstring const& relativePath, std::wstring const& arguments, bool minimized)
{
    std::wstring const application = JoinPath(g_root, relativePath);
    if (!FileExists(application))
    {
        SetMessage(L"Missing required file: " + application);
        return false;
    }

    std::wstring command = L"\"" + application + L"\"";
    if (!arguments.empty())
        command += L" " + arguments;
    std::vector<wchar_t> mutableCommand(command.begin(), command.end());
    mutableCommand.push_back(L'\0');

    STARTUPINFOW startup{};
    startup.cb = sizeof(startup);
    if (minimized)
    {
        startup.dwFlags = STARTF_USESHOWWINDOW;
        startup.wShowWindow = SW_SHOWMINIMIZED;
    }
    PROCESS_INFORMATION process{};
    DWORD const flags = CREATE_NEW_CONSOLE | CREATE_NEW_PROCESS_GROUP;
    if (!CreateProcessW(application.c_str(), mutableCommand.data(), nullptr, nullptr, FALSE, flags,
        nullptr, g_root.c_str(), &startup, &process))
    {
        SetMessage(L"Could not start " + relativePath + L": " + FormatWindowsError(GetLastError()));
        return false;
    }

    CloseHandle(process.hThread);
    CloseHandle(process.hProcess);
    return true;
}

BOOL WINAPI IgnoreConsoleControl(DWORD)
{
    return TRUE;
}

bool RequestGracefulStop(DWORD processId)
{
    if (!processId)
        return true;

    // Attach to the target's console and generate a Ctrl+Break event. Processes
    // launched in a new process group ignore Ctrl+C by default, while
    // Ctrl+Break still reaches their normal console shutdown handlers. Never
    // call TerminateProcess here: an
    // abrupt worldserver or MySQL stop can corrupt state.
    if (!AttachConsole(processId))
        return false;
    SetConsoleCtrlHandler(IgnoreConsoleControl, TRUE);
    BOOL const sent = GenerateConsoleCtrlEvent(CTRL_BREAK_EVENT, 0);
    Sleep(75);
    FreeConsole();
    SetConsoleCtrlHandler(IgnoreConsoleControl, FALSE);
    return sent == TRUE;
}

bool SignalOrReport(DWORD processId, std::wstring const& processName)
{
    if (RequestGracefulStop(processId))
        return true;
    g_operation = Operation::Idle;
    SetMessage(L"Could not attach to " + processName +
        L" for graceful shutdown. It was left running; close its console manually.");
    return false;
}

void BeginPhase(Operation operation, std::wstring const& message)
{
    g_operation = operation;
    g_phaseStarted = GetTickCount64();
    SetMessage(message);
}

void BeginStartingAuth()
{
    if (!AuthPid() && !StartPackProcess(L"authserver.exe", L"", false))
    {
        g_operation = Operation::Idle;
        return;
    }
    BeginPhase(Operation::StartingAuth, L"Starting authentication server...");
}

void BeginStartingWorld()
{
    if (!WorldPid() && !StartPackProcess(L"worldserver.exe", L"", false))
    {
        g_operation = Operation::Idle;
        return;
    }
    BeginPhase(Operation::StartingWorld, L"Starting world server...");
}

void StartAll()
{
    if (g_operation != Operation::Idle)
        return;
    g_worldRestartSuppressed = false;
    if (!MySqlPid())
    {
        if (!StartPackProcess(L"mysql\\bin\\mysqld.exe", L"--standalone --console", true))
            return;
    }
    g_databaseReadyChecks = 0;
    g_databaseProbePid = 0;
    g_nextDatabaseProbe = 0;
    BeginPhase(Operation::StartingMySql, L"Waiting for MySQL and the server databases to finish loading...");
}

void BeginStoppingAuth()
{
    DWORD const pid = AuthPid();
    if (!pid)
    {
        DWORD const mysql = MySqlPid();
        if (!mysql)
        {
            BeginPhase(Operation::Idle, L"All Dinklepack server processes are stopped.");
            return;
        }
        if (!SignalOrReport(mysql, L"MySQL"))
            return;
        BeginPhase(Operation::StoppingMySql, L"Waiting for MySQL to shut down cleanly...");
        return;
    }
    if (!SignalOrReport(pid, L"the authentication server"))
        return;
    BeginPhase(Operation::StoppingAuth, L"Waiting for authentication server to stop...");
}

void StopAll()
{
    if (g_operation != Operation::Idle)
        return;
    g_worldRestartSuppressed = true;
    DWORD const world = WorldPid();
    if (!world)
    {
        BeginStoppingAuth();
        return;
    }
    if (!SignalOrReport(world, L"the world server"))
        return;
    BeginPhase(Operation::StoppingWorld, L"Waiting for world server to save and stop...");
}

void RestartWorld()
{
    if (g_operation != Operation::Idle)
        return;
    g_worldRestartSuppressed = true;
    DWORD const world = WorldPid();
    if (!world)
    {
        BeginStartingWorld();
        return;
    }
    if (!SignalOrReport(world, L"the world server"))
        return;
    BeginPhase(Operation::RestartStoppingWorld, L"Waiting for world server to save before restart...");
}

void FailTimedOperation(std::wstring const& processName)
{
    g_operation = Operation::Idle;
    SetMessage(processName + L" did not respond in time. Check or close its console manually.");
}

void MonitorWorldServer()
{
    DWORD const world = WorldPid();
    if (world)
    {
        g_lastObservedWorldPid = world;
        if (g_operation == Operation::Idle)
            g_worldRestartSuppressed = false;
        return;
    }

    if (!g_lastObservedWorldPid)
        return;

    g_lastObservedWorldPid = 0;
    if (!g_autoRestartWorld || g_worldRestartSuppressed || g_operation != Operation::Idle)
        return;

    if (!MySqlPid() || !AuthPid())
    {
        SetMessage(L"World server exited, but MySQL or authserver is not running. Automatic restart was skipped.");
        return;
    }

    BeginPhase(Operation::AutoRestartWaiting, L"World server exited unexpectedly. Restarting automatically in 3 seconds...");
}

void ToggleAutoRestart()
{
    bool const enabled = SendMessageW(g_autoRestartCheckbox, BM_GETCHECK, 0, 0) == BST_CHECKED;
    if (!WriteSetting("world_auto_restart", enabled ? L"1" : L"0"))
    {
        SendMessageW(g_autoRestartCheckbox, BM_SETCHECK, g_autoRestartWorld ? BST_CHECKED : BST_UNCHECKED, 0);
        SetMessage(L"Could not save the automatic restart setting.");
        return;
    }

    g_autoRestartWorld = enabled;
    SetMessage(enabled ?
        L"Automatic world-server restart is armed while this launcher is open." :
        L"Automatic world-server restart is disabled.");
}

void AdvanceOperation()
{
    ULONGLONG const elapsed = GetTickCount64() - g_phaseStarted;
    switch (g_operation)
    {
        case Operation::StartingMySql:
        {
            DWORD const pid = MySqlPid();
            if (elapsed >= 120000)
            {
                BeginPhase(Operation::Idle, L"MySQL databases did not become ready within 2 minutes. "
                    L"Authentication and world servers were not started. Check the MySQL log and server configs.");
                break;
            }
            if (!pid || pid != g_databaseProbePid)
                g_databaseReadyChecks = 0;
            if (g_databaseProbe.valid())
            {
                if (g_databaseProbe.wait_for(std::chrono::milliseconds(0)) != std::future_status::ready)
                    break;
                DatabaseReady::Result const result = g_databaseProbe.get();
                if (result == DatabaseReady::Result::ConfigurationError || result == DatabaseReady::Result::LibraryError)
                {
                    BeginPhase(Operation::Idle, result == DatabaseReady::Result::ConfigurationError ?
                        L"Cannot check MySQL readiness. Check database connections in configs/authserver.conf "
                        L"and configs/worldserver.conf." :
                        L"Cannot check MySQL readiness. Check the pack's libmysql.dll.");
                    break;
                }
                if (pid && pid == g_databaseProbePid && result == DatabaseReady::Result::Ready)
                    ++g_databaseReadyChecks;
                else
                    g_databaseReadyChecks = 0;
                g_nextDatabaseProbe = GetTickCount64() + 1000;
            }
            if (pid && g_databaseReadyChecks >= 2 && elapsed >= 5000)
            {
                BeginStartingAuth();
                break;
            }
            if (pid && GetTickCount64() >= g_nextDatabaseProbe)
            {
                std::string auth, world;
                if (!DatabaseReady::ReadConfig(JoinPath(g_root, L"configs\\authserver.conf"), auth) ||
                    !DatabaseReady::ReadConfig(JoinPath(g_root, L"configs\\worldserver.conf"), world))
                {
                    BeginPhase(Operation::Idle, L"Cannot read server configs to check MySQL readiness.");
                    break;
                }
                g_databaseProbePid = pid;
                std::wstring const library = JoinPath(g_root, L"libmysql.dll");
                g_databaseProbe = std::async(std::launch::async, [library, auth, world]
                {
                    return DatabaseReady::Probe(library, auth, world);
                });
            }
            break;
        }
        case Operation::StartingAuth:
            if (AuthPid() && elapsed >= 1500)
                BeginStartingWorld();
            else if (elapsed >= 15000)
                FailTimedOperation(L"Authentication server");
            break;
        case Operation::StartingWorld:
            if (WorldPid() && elapsed >= 1000)
            {
                g_worldRestartSuppressed = false;
                BeginPhase(Operation::Idle, L"Dinklepack server is running.");
            }
            else if (elapsed >= 15000)
                FailTimedOperation(L"World server");
            break;
        case Operation::StoppingWorld:
            if (!WorldPid())
                BeginStoppingAuth();
            else if (elapsed >= 30000)
                FailTimedOperation(L"World server");
            break;
        case Operation::StoppingAuth:
            if (!AuthPid())
            {
                DWORD const mysql = MySqlPid();
                if (!mysql)
                    BeginPhase(Operation::Idle, L"All Dinklepack server processes are stopped.");
                else
                {
                    if (!SignalOrReport(mysql, L"MySQL"))
                        break;
                    BeginPhase(Operation::StoppingMySql, L"Waiting for MySQL to shut down cleanly...");
                }
            }
            else if (elapsed >= 15000)
                FailTimedOperation(L"Authentication server");
            break;
        case Operation::StoppingMySql:
            if (!MySqlPid())
                BeginPhase(Operation::Idle, L"All Dinklepack server processes are stopped.");
            else if (elapsed >= 30000)
                FailTimedOperation(L"MySQL");
            break;
        case Operation::RestartStoppingWorld:
            if (!WorldPid())
            {
                if (StartPackProcess(L"worldserver.exe", L"", false))
                    BeginPhase(Operation::RestartStartingWorld, L"Restarting world server...");
                else
                    g_operation = Operation::Idle;
            }
            else if (elapsed >= 30000)
                FailTimedOperation(L"World server");
            break;
        case Operation::RestartStartingWorld:
            if (WorldPid() && elapsed >= 1000)
            {
                g_worldRestartSuppressed = false;
                BeginPhase(Operation::Idle, L"World server restarted.");
            }
            else if (elapsed >= 15000)
                FailTimedOperation(L"World server");
            break;
        case Operation::AutoRestartWaiting:
            if (WorldPid())
                BeginPhase(Operation::Idle, L"World server is running.");
            else if (elapsed >= 3000)
            {
                if (!MySqlPid() || !AuthPid())
                {
                    g_operation = Operation::Idle;
                    SetMessage(L"World server restart was skipped because MySQL or authserver is not running.");
                }
                else if (StartPackProcess(L"worldserver.exe", L"", false))
                    BeginPhase(Operation::RestartStartingWorld, L"Restarting world server automatically...");
                else
                    g_operation = Operation::Idle;
            }
            break;
        case Operation::Idle:
            break;
    }
}

void RefreshStatus()
{
    bool const mysql = MySqlPid() != 0;
    bool const auth = AuthPid() != 0;
    DWORD const worldPid = WorldPid();
    bool const world = worldPid != 0;
    SetWindowTextW(g_mysqlStatus, mysql ? L"\x25CF  RUNNING" : L"\x25CF  STOPPED");
    SetWindowTextW(g_authStatus, auth ? L"\x25CF  RUNNING" : L"\x25CF  STOPPED");
    SetWindowTextW(g_worldStatus, world ? L"\x25CF  RUNNING" : L"\x25CF  STOPPED");
    if (g_worldUptime)
        SetWindowTextW(g_worldUptime, WorldUptime(worldPid).c_str());

    BOOL const idle = g_operation == Operation::Idle;
    EnableWindow(g_startButton, idle && !(mysql && auth && world));
    EnableWindow(g_stopButton, idle && (mysql || auth || world));
    EnableWindow(g_restartButton, idle && world);
    if (g_clientPath)
        SetWindowTextW(g_clientPath, g_clientRoot.empty() ? L"No client folder selected" : g_clientRoot.c_str());
    if (g_launchClientButton)
        EnableWindow(g_launchClientButton, !ClientExecutable().empty());
    if (g_deleteClientCacheButton)
        EnableWindow(g_deleteClientCacheButton, !ClientExecutable().empty());
    InvalidateRect(g_window, nullptr, FALSE);
}

void OpenPackFolder(std::wstring const& relativePath)
{
    std::wstring const path = JoinPath(g_root, relativePath);
    if (!DirectoryExists(path))
    {
        SetMessage(L"Folder not found: " + path);
        return;
    }
    if (reinterpret_cast<INT_PTR>(ShellExecuteW(g_window, L"open", path.c_str(), nullptr, nullptr, SW_SHOWNORMAL)) <= 32)
        SetMessage(L"Windows could not open: " + path);
}

int CALLBACK BrowseFolderCallback(HWND dialog, UINT message, LPARAM, LPARAM data)
{
    if (message == BFFM_INITIALIZED && data)
        SendMessageW(dialog, BFFM_SETSELECTIONW, TRUE, data);
    return 0;
}

void SelectClientFolder()
{
    BROWSEINFOW browse{};
    browse.hwndOwner = g_window;
    browse.lpszTitle = L"Choose the folder containing Wow.exe";
    browse.ulFlags = BIF_RETURNONLYFSDIRS | BIF_NEWDIALOGSTYLE | BIF_EDITBOX;
    browse.lpfn = BrowseFolderCallback;
    browse.lParam = reinterpret_cast<LPARAM>(g_clientRoot.empty() ? g_root.c_str() : g_clientRoot.c_str());
    PIDLIST_ABSOLUTE selection = SHBrowseForFolderW(&browse);
    if (!selection)
        return;

    std::vector<wchar_t> path(32768);
    bool const resolved = SHGetPathFromIDListEx(selection, path.data(), static_cast<DWORD>(path.size()), 0) == TRUE;
    CoTaskMemFree(selection);
    if (!resolved || !DirectoryExists(path.data()))
    {
        SetMessage(L"Windows could not resolve the selected client folder.");
        return;
    }

    g_clientRoot = path.data();
    if (!WriteSetting("windows_client_directory", g_clientRoot))
    {
        SetMessage(L"The folder was selected, but DinklepackLauncher.conf could not be saved.");
        RefreshStatus();
        return;
    }
    if (ClientExecutable().empty())
        SetMessage(L"Client folder saved, but no Wow.exe was found there.");
    else
        SetMessage(L"Client folder saved. It will be reused on future launches.");
    RefreshStatus();
}

void DeleteClientCache()
{
    std::wstring const executable = ClientExecutable();
    if (executable.empty())
    {
        SetMessage(L"Select the folder containing Wow.exe first.");
        return;
    }
    DWORD const error = DinkleLauncher::ClearClientCache(g_clientRoot, executable);
    if (error == ERROR_SUCCESS)
        SetMessage(L"WoW Cache deleted. The client will recreate it on its next launch.");
    else if (error == ERROR_FILE_NOT_FOUND || error == ERROR_PATH_NOT_FOUND)
        SetMessage(L"This client's Cache folder is already absent.");
    else if (error == ERROR_BUSY)
        SetMessage(L"Close World of Warcraft before deleting its Cache folder.");
    else
        SetMessage(L"Could not fully delete WoW Cache: " + FormatWindowsError(error) +
            L" Close WoW and check for locked files, permissions, or folder links.");
}

void LaunchClient()
{
    std::wstring const executable = ClientExecutable();
    if (executable.empty())
    {
        SetMessage(L"Select the folder containing Wow.exe first.");
        return;
    }

    SHELLEXECUTEINFOW launch{};
    launch.cbSize = sizeof(launch);
    launch.fMask = SEE_MASK_NOCLOSEPROCESS | SEE_MASK_FLAG_NO_UI;
    launch.hwnd = g_window;
    launch.lpVerb = L"open";
    launch.lpFile = executable.c_str();
    launch.lpDirectory = g_clientRoot.c_str();
    launch.nShow = SW_SHOWNORMAL;
    if (!ShellExecuteExW(&launch))
    {
        SetMessage(L"Could not launch the client: " + FormatWindowsError(GetLastError()));
        return;
    }
    if (launch.hProcess)
        CloseHandle(launch.hProcess);
    SetMessage(L"World of Warcraft client launched.");
}

void OrderPizza()
{
    constexpr wchar_t PizzaHutUrl[] = L"https://www.pizzahut.com/";
    if (reinterpret_cast<INT_PTR>(ShellExecuteW(g_window, L"open", PizzaHutUrl, nullptr, nullptr,
        SW_SHOWNORMAL)) <= 32)
    {
        SetMessage(L"Windows could not open Pizza Hut.");
        return;
    }
    SetMessage(L"Pizza Hut opened. The raid has been supplied.");
}

void OpenPatreon()
{
    constexpr wchar_t PatreonUrl[] = L"https://www.patreon.com/Dinklepack5";
    if (reinterpret_cast<INT_PTR>(ShellExecuteW(g_window, L"open", PatreonUrl, nullptr, nullptr,
        SW_SHOWNORMAL)) <= 32)
    {
        SetMessage(L"Windows could not open the Dinklepack Patreon page.");
        return;
    }
    SetMessage(L"Patreon opened. Thanks for supporting Dinklepack.");
}

HWND AddControl(wchar_t const* className, wchar_t const* text, DWORD style,
    int x, int y, int width, int height, int id = 0)
{
    DWORD const extendedStyle = _wcsicmp(className, L"STATIC") == 0 ? WS_EX_TRANSPARENT : 0;
    HWND control = CreateWindowExW(extendedStyle, className, text, WS_CHILD | WS_VISIBLE | style,
        x, y, width, height, g_window, reinterpret_cast<HMENU>(static_cast<INT_PTR>(id)), g_instance, nullptr);
    SendMessageW(control, WM_SETFONT, reinterpret_cast<WPARAM>(g_normalFont), TRUE);
    return control;
}

void FillGradient(HDC dc, RECT const& area, COLORREF top, COLORREF bottom)
{
    TRIVERTEX vertices[2]{};
    vertices[0].x = area.left;
    vertices[0].y = area.top;
    vertices[0].Red = static_cast<COLOR16>(GetRValue(top) << 8);
    vertices[0].Green = static_cast<COLOR16>(GetGValue(top) << 8);
    vertices[0].Blue = static_cast<COLOR16>(GetBValue(top) << 8);
    vertices[0].Alpha = 0xFF00;
    vertices[1].x = area.right;
    vertices[1].y = area.bottom;
    vertices[1].Red = static_cast<COLOR16>(GetRValue(bottom) << 8);
    vertices[1].Green = static_cast<COLOR16>(GetGValue(bottom) << 8);
    vertices[1].Blue = static_cast<COLOR16>(GetBValue(bottom) << 8);
    vertices[1].Alpha = 0xFF00;
    GRADIENT_RECT gradient{ 0, 1 };
    GradientFill(dc, vertices, 2, &gradient, 1, GRADIENT_FILL_RECT_V);
}

void DrawRoundPanel(HDC dc, RECT const& area, COLORREF fill, COLORREF border, int radius)
{
    HBRUSH brush = CreateSolidBrush(fill);
    HPEN pen = CreatePen(PS_SOLID, 1, border);
    HGDIOBJ oldBrush = SelectObject(dc, brush);
    HGDIOBJ oldPen = SelectObject(dc, pen);
    RoundRect(dc, area.left, area.top, area.right, area.bottom, radius, radius);
    SelectObject(dc, oldPen);
    SelectObject(dc, oldBrush);
    DeleteObject(pen);
    DeleteObject(brush);
}

void DrawPizzaSlice(HDC dc, int centerX, int centerY, bool pointLeft)
{
    int const direction = pointLeft ? -1 : 1;
    POINT crust[] =
    {
        { centerX - direction * 4, centerY - 12 },
        { centerX + direction * 16, centerY },
        { centerX - direction * 4, centerY + 12 }
    };
    HBRUSH cheese = CreateSolidBrush(RGB(255, 205, 66));
    HPEN outline = CreatePen(PS_SOLID, 2, RGB(87, 42, 18));
    HGDIOBJ oldBrush = SelectObject(dc, cheese);
    HGDIOBJ oldPen = SelectObject(dc, outline);
    Polygon(dc, crust, 3);

    HBRUSH pepperoni = CreateSolidBrush(RGB(188, 49, 36));
    SelectObject(dc, pepperoni);
    Ellipse(dc, centerX + direction * 1 - 3, centerY - 8, centerX + direction * 1 + 4, centerY - 1);
    Ellipse(dc, centerX + direction * 7 - 3, centerY + 2, centerX + direction * 7 + 4, centerY + 9);
    HBRUSH crustBrush = CreateSolidBrush(RGB(208, 133, 52));
    SelectObject(dc, crustBrush);
    Rectangle(dc, centerX - direction * 7 - 2, centerY - 13, centerX - direction * 7 + 3, centerY + 13);

    SelectObject(dc, oldPen);
    SelectObject(dc, oldBrush);
    DeleteObject(crustBrush);
    DeleteObject(pepperoni);
    DeleteObject(cheese);
    DeleteObject(outline);
}

void DrawPatreonMark(HDC dc, RECT const& buttonArea, bool disabled)
{
    // The Patreon mark is deliberately drawn here rather than loaded from an
    // external file, so this portable launcher has no extra asset dependency.
    COLORREF const color = disabled ? RGB(112, 119, 127) : RGB(255, 66, 77);
    int const centerX = (buttonArea.left + buttonArea.right) / 2;
    int const centerY = (buttonArea.top + buttonArea.bottom) / 2;

    HBRUSH const markBrush = CreateSolidBrush(color);
    HGDIOBJ const oldBrush = SelectObject(dc, markBrush);
    HPEN const markPen = CreatePen(PS_SOLID, 1, color);
    HGDIOBJ const oldPen = SelectObject(dc, markPen);

    // A vertical stem and round counter keep the small button readable as the
    // Patreon mark even at the launcher's compact 40-pixel button height.
    RoundRect(dc, centerX - 13, centerY - 13, centerX - 6, centerY + 14, 3, 3);
    Ellipse(dc, centerX - 2, centerY - 11, centerX + 16, centerY + 7);

    SelectObject(dc, oldPen);
    SelectObject(dc, oldBrush);
    DeleteObject(markPen);
    DeleteObject(markBrush);
}

void DrawLauncherBackground(HWND window, HDC dc)
{
    RECT client{};
    GetClientRect(window, &client);
    FillGradient(dc, client, RGB(27, 34, 44), RGB(8, 12, 18));

    RECT header{ 0, 0, client.right, 112 };
    FillGradient(dc, header, RGB(34, 42, 53), RGB(20, 26, 34));
    RECT accent{ 0, 108, client.right, 112 };
    FillGradient(dc, accent, RGB(244, 139, 42), RGB(38, 177, 220));

    RECT statusPanel{ 24, 126, client.right - 24, 301 };
    DrawRoundPanel(dc, statusPanel, RGB(25, 32, 41), RGB(67, 82, 99), 12);
    HPEN divider = CreatePen(PS_SOLID, 1, RGB(48, 60, 73));
    HGDIOBJ oldPen = SelectObject(dc, divider);
    MoveToEx(dc, 44, 174, nullptr); LineTo(dc, client.right - 44, 174);
    MoveToEx(dc, 44, 218, nullptr); LineTo(dc, client.right - 44, 218);
    MoveToEx(dc, 44, 262, nullptr); LineTo(dc, client.right - 44, 262);
    SelectObject(dc, oldPen);
    DeleteObject(divider);

    RECT clientPanel{ 24, 456, client.right - 24, 589 };
    DrawRoundPanel(dc, clientPanel, RGB(25, 32, 41), RGB(67, 82, 99), 10);

    RECT messagePanel{ 24, 609, client.right - 24, 670 };
    DrawRoundPanel(dc, messagePanel, RGB(16, 25, 33), RGB(42, 121, 154), 10);
}

void DrawLauncherButton(DRAWITEMSTRUCT const& item)
{
    bool const disabled = (item.itemState & ODS_DISABLED) != 0;
    bool const pressed = (item.itemState & ODS_SELECTED) != 0;
    COLORREF fill = RGB(37, 49, 61);
    COLORREF border = RGB(75, 95, 113);
    COLORREF text = RGB(232, 237, 242);

    switch (item.CtlID)
    {
        case ID_START_ALL: fill = RGB(193, 91, 30); border = RGB(255, 156, 64); break;
        case ID_STOP_ALL: fill = RGB(112, 43, 48); border = RGB(194, 83, 83); break;
        case ID_RESTART_WORLD: fill = RGB(27, 105, 139); border = RGB(72, 188, 226); break;
        case ID_LAUNCH_CLIENT: fill = RGB(45, 112, 72); border = RGB(92, 220, 130); break;
        case ID_ORDER_PIZZA: fill = RGB(150, 55, 28); border = RGB(244, 139, 42); break;
        case ID_OPEN_PATREON: fill = RGB(106, 57, 137); border = RGB(217, 118, 255); break;
        default: break;
    }
    RECT buttonArea = item.rcItem;
    if (pressed)
    {
        fill = RGB(GetRValue(fill) * 3 / 4, GetGValue(fill) * 3 / 4, GetBValue(fill) * 3 / 4);
        OffsetRect(&buttonArea, 0, 1);
    }
    if (disabled)
    {
        fill = RGB(37, 41, 47);
        border = RGB(60, 65, 72);
        text = RGB(112, 119, 127);
    }

    DrawRoundPanel(item.hDC, buttonArea, fill, border, 10);
    if (item.CtlID == ID_ORDER_PIZZA && !disabled)
    {
        DrawPizzaSlice(item.hDC, buttonArea.left + 24, (buttonArea.top + buttonArea.bottom) / 2, false);
        DrawPizzaSlice(item.hDC, buttonArea.right - 24, (buttonArea.top + buttonArea.bottom) / 2, true);
    }
    if (item.CtlID == ID_OPEN_PATREON)
        DrawPatreonMark(item.hDC, buttonArea, disabled);
    else
    {
        wchar_t label[64]{};
        GetWindowTextW(item.hwndItem, label, 64);
        SetBkMode(item.hDC, TRANSPARENT);
        SetTextColor(item.hDC, item.CtlID == ID_ORDER_PIZZA && !disabled ? RGB(255, 239, 151) : text);
        HGDIOBJ oldFont = SelectObject(item.hDC, item.CtlID == ID_ORDER_PIZZA ? g_pizzaFont : g_statusFont);
        RECT labelArea = buttonArea;
        DrawTextW(item.hDC, label, -1, &labelArea, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
        SelectObject(item.hDC, oldFont);
    }
    if (item.itemState & ODS_FOCUS)
    {
        RECT focus = buttonArea;
        InflateRect(&focus, -5, -5);
        DrawFocusRect(item.hDC, &focus);
    }
}

void CreateInterface()
{
    HWND title = AddControl(L"STATIC", L"FROM THE ASHES", SS_LEFT, 28, 18, 500, 38);
    SendMessageW(title, WM_SETFONT, reinterpret_cast<WPARAM>(g_titleFont), TRUE);
    AddControl(L"STATIC", L"Dinklepack Server Control", SS_LEFT, 30, 57, 420, 24);

    std::wstring rootText = L"Location: " + g_root;
    AddControl(L"STATIC", rootText.c_str(), SS_LEFT | SS_PATHELLIPSIS, 30, 83, 608, 22);

    AddControl(L"STATIC", L"MySQL Database", SS_LEFT, 46, 141, 240, 26);
    g_mysqlStatus = AddControl(L"STATIC", L"\x25CF  STOPPED", SS_RIGHT, 430, 141, 190, 26);
    AddControl(L"STATIC", L"Authentication Server", SS_LEFT, 46, 185, 260, 26);
    g_authStatus = AddControl(L"STATIC", L"\x25CF  STOPPED", SS_RIGHT, 430, 185, 190, 26);
    AddControl(L"STATIC", L"World Server", SS_LEFT, 46, 229, 240, 26);
    g_worldStatus = AddControl(L"STATIC", L"\x25CF  STOPPED", SS_RIGHT, 430, 229, 190, 26);
    g_worldUptime = AddControl(L"STATIC", L"World uptime: --", SS_LEFT, 46, 265, 250, 24);
    g_autoRestartCheckbox = AddControl(L"BUTTON", L"Auto-restart World Server after a crash", BS_AUTOCHECKBOX,
        314, 261, 322, 28, ID_AUTO_RESTART_WORLD);
    SendMessageW(g_mysqlStatus, WM_SETFONT, reinterpret_cast<WPARAM>(g_statusFont), TRUE);
    SendMessageW(g_authStatus, WM_SETFONT, reinterpret_cast<WPARAM>(g_statusFont), TRUE);
    SendMessageW(g_worldStatus, WM_SETFONT, reinterpret_cast<WPARAM>(g_statusFont), TRUE);
    SendMessageW(g_worldUptime, WM_SETFONT, reinterpret_cast<WPARAM>(g_statusFont), TRUE);
    SendMessageW(g_autoRestartCheckbox, WM_SETFONT, reinterpret_cast<WPARAM>(g_normalFont), TRUE);
    SendMessageW(g_autoRestartCheckbox, BM_SETCHECK, g_autoRestartWorld ? BST_CHECKED : BST_UNCHECKED, 0);

    g_startButton = AddControl(L"BUTTON", L"START ALL", BS_OWNERDRAW, 24, 323, 200, 48, ID_START_ALL);
    g_stopButton = AddControl(L"BUTTON", L"STOP ALL", BS_OWNERDRAW, 240, 323, 200, 48, ID_STOP_ALL);
    g_restartButton = AddControl(L"BUTTON", L"RESTART WORLD", BS_OWNERDRAW, 456, 323, 200, 48, ID_RESTART_WORLD);
    AddControl(L"BUTTON", L"OPEN LOGS", BS_OWNERDRAW, 124, 391, 200, 42, ID_OPEN_LOGS);
    AddControl(L"BUTTON", L"OPEN CONFIGS", BS_OWNERDRAW, 356, 391, 200, 42, ID_OPEN_CONFIGS);

    HWND clientTitle = AddControl(L"STATIC", L"GAME CLIENT", SS_LEFT, 44, 468, 180, 23);
    SendMessageW(clientTitle, WM_SETFONT, reinterpret_cast<WPARAM>(g_statusFont), TRUE);
    g_clientPath = AddControl(L"STATIC", g_clientRoot.empty() ? L"No client folder selected" : g_clientRoot.c_str(),
        SS_LEFT | SS_PATHELLIPSIS, 44, 498, 592, 28);
    AddControl(L"BUTTON", L"SET FOLDER", BS_OWNERDRAW, 44, 533, 138, 40, ID_SET_CLIENT_FOLDER);
    g_launchClientButton = AddControl(L"BUTTON", L"LAUNCH CLIENT", BS_OWNERDRAW, 194, 533, 154, 40,
        ID_LAUNCH_CLIENT);
    AddControl(L"BUTTON", L"PIZZA TIME!!", BS_OWNERDRAW, 360, 533, 222, 40, ID_ORDER_PIZZA);
    AddControl(L"BUTTON", L"Open Dinklepack Patreon", BS_OWNERDRAW, 594, 533, 42, 40, ID_OPEN_PATREON);

    g_deleteClientCacheButton = AddControl(L"BUTTON", L"DELETE CACHE", BS_OWNERDRAW,
        44, 582, 154, 28, ID_DELETE_CLIENT_CACHE);

    g_message = AddControl(L"STATIC", L"Ready. Server processes are controlled gracefully.",
        SS_LEFT | SS_PATHELLIPSIS, 44, 627, 592, 28);
}

LRESULT CALLBACK WindowProcedure(HWND window, UINT message, WPARAM wParam, LPARAM lParam)
{
    switch (message)
    {
        case WM_COMMAND:
            switch (LOWORD(wParam))
            {
                case ID_START_ALL: StartAll(); break;
                case ID_STOP_ALL: StopAll(); break;
                case ID_RESTART_WORLD: RestartWorld(); break;
                case ID_OPEN_LOGS: OpenPackFolder(L"Logs"); break;
                case ID_OPEN_CONFIGS: OpenPackFolder(L"configs"); break;
                case ID_SET_CLIENT_FOLDER: SelectClientFolder(); break;
                case ID_LAUNCH_CLIENT: LaunchClient(); break;
                case ID_DELETE_CLIENT_CACHE: DeleteClientCache(); break;
                case ID_ORDER_PIZZA: OrderPizza(); break;
                case ID_OPEN_PATREON: OpenPatreon(); break;
                case ID_AUTO_RESTART_WORLD:
                    if (HIWORD(wParam) == BN_CLICKED)
                        ToggleAutoRestart();
                    break;
                default: break;
            }
            RefreshStatus();
            return 0;
        case WM_TIMER:
            if (wParam == STATUS_TIMER)
            {
                AdvanceOperation();
                MonitorWorldServer();
                RefreshStatus();
            }
            return 0;
        case WM_DRAWITEM:
            DrawLauncherButton(*reinterpret_cast<DRAWITEMSTRUCT const*>(lParam));
            return TRUE;
        case WM_PAINT:
        {
            PAINTSTRUCT paint{};
            HDC const dc = BeginPaint(window, &paint);
            DrawLauncherBackground(window, dc);
            EndPaint(window, &paint);
            return 0;
        }
        case WM_CTLCOLORSTATIC:
        {
            HDC const dc = reinterpret_cast<HDC>(wParam);
            HWND const control = reinterpret_cast<HWND>(lParam);
            SetBkMode(dc, TRANSPARENT);
            if (control == g_mysqlStatus || control == g_authStatus || control == g_worldStatus)
            {
                wchar_t text[32]{};
                GetWindowTextW(control, text, 32);
                SetTextColor(dc, wcsstr(text, L"RUNNING") ? RGB(92, 220, 130) : RGB(225, 105, 105));
            }
            else if (control == g_message)
                SetTextColor(dc, RGB(125, 187, 235));
            else
                SetTextColor(dc, RGB(226, 230, 235));
            return reinterpret_cast<LRESULT>(GetStockObject(HOLLOW_BRUSH));
        }
        case WM_CTLCOLORBTN:
        {
            HDC const dc = reinterpret_cast<HDC>(wParam);
            SetBkMode(dc, TRANSPARENT);
            SetTextColor(dc, RGB(226, 230, 235));
            return reinterpret_cast<LRESULT>(GetStockObject(HOLLOW_BRUSH));
        }
        case WM_ERASEBKGND:
        {
            return 1;
        }
        case WM_CLOSE:
            if (MySqlPid() || AuthPid() || WorldPid())
            {
                int const answer = MessageBoxW(window,
                    L"Server processes are still running. Closing the launcher will leave them running.\n\nClose the launcher?",
                    L"Dinklepack Server", MB_ICONINFORMATION | MB_YESNO | MB_DEFBUTTON2);
                if (answer != IDYES)
                    return 0;
            }
            DestroyWindow(window);
            return 0;
        case WM_DESTROY:
            KillTimer(window, STATUS_TIMER);
            PostQuitMessage(0);
            return 0;
        default:
            return DefWindowProcW(window, message, wParam, lParam);
    }
}
}

int APIENTRY wWinMain(HINSTANCE instance, HINSTANCE, wchar_t*, int showCommand)
{
    HRESULT const comResult = CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED | COINIT_DISABLE_OLE1DDE);
    g_instance = instance;
    g_root = GetExecutableDirectory();
    g_clientRoot = ReadSetting("windows_client_directory");
    g_autoRestartWorld = ReadSetting("world_auto_restart") == L"1";
    SetProcessDPIAware();

    INITCOMMONCONTROLSEX controls{ sizeof(controls), ICC_STANDARD_CLASSES };
    InitCommonControlsEx(&controls);
    g_backgroundBrush = CreateSolidBrush(RGB(12, 17, 23));
    g_appIcon = reinterpret_cast<HICON>(LoadImageW(instance, MAKEINTRESOURCEW(IDI_FROM_THE_ASHES),
        IMAGE_ICON, 0, 0, LR_DEFAULTCOLOR));
    if (!g_appIcon)
        g_appIcon = LoadIconW(nullptr, IDI_APPLICATION);
    g_titleFont = CreateFontW(-29, 0, 0, 0, FW_BOLD, FALSE, FALSE, FALSE, DEFAULT_CHARSET,
        OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY, DEFAULT_PITCH, L"Segoe UI");
    g_normalFont = CreateFontW(-18, 0, 0, 0, FW_NORMAL, FALSE, FALSE, FALSE, DEFAULT_CHARSET,
        OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY, DEFAULT_PITCH, L"Segoe UI");
    g_statusFont = CreateFontW(-18, 0, 0, 0, FW_BOLD, FALSE, FALSE, FALSE, DEFAULT_CHARSET,
        OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY, DEFAULT_PITCH, L"Segoe UI");
    g_pizzaFont = CreateFontW(-18, 0, 0, 0, FW_HEAVY, FALSE, FALSE, FALSE, DEFAULT_CHARSET,
        OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY, DEFAULT_PITCH, L"Comic Sans MS");

    WNDCLASSEXW windowClass{};
    windowClass.cbSize = sizeof(windowClass);
    windowClass.style = CS_HREDRAW | CS_VREDRAW;
    windowClass.lpfnWndProc = WindowProcedure;
    windowClass.hInstance = instance;
    windowClass.hIcon = g_appIcon;
    windowClass.hCursor = LoadCursorW(nullptr, IDC_ARROW);
    windowClass.hbrBackground = g_backgroundBrush;
    windowClass.lpszClassName = WINDOW_CLASS;
    windowClass.hIconSm = g_appIcon;
    if (!RegisterClassExW(&windowClass))
        return 1;

    int const width = 690;
    int const height = 730;
    int const x = (GetSystemMetrics(SM_CXSCREEN) - width) / 2;
    int const y = (GetSystemMetrics(SM_CYSCREEN) - height) / 2;
    g_window = CreateWindowExW(0, WINDOW_CLASS, L"From the Ashes - Dinklepack Launcher",
        WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX,
        x, y, width, height, nullptr, nullptr, instance, nullptr);
    if (!g_window)
        return 1;

    CreateInterface();
    SetTimer(g_window, STATUS_TIMER, STATUS_INTERVAL_MS, nullptr);
    RefreshStatus();
    ShowWindow(g_window, showCommand);
    UpdateWindow(g_window);

    MSG message{};
    while (GetMessageW(&message, nullptr, 0, 0) > 0)
    {
        TranslateMessage(&message);
        DispatchMessageW(&message);
    }

    DeleteObject(g_titleFont);
    DeleteObject(g_normalFont);
    DeleteObject(g_statusFont);
    DeleteObject(g_pizzaFont);
    DeleteObject(g_backgroundBrush);
    if (g_appIcon && g_appIcon != LoadIconW(nullptr, IDI_APPLICATION))
        DestroyIcon(g_appIcon);
    if (SUCCEEDED(comResult))
        CoUninitialize();
    return static_cast<int>(message.wParam);
}
