#include <gtk/gtk.h>

#include <algorithm>
#include <cerrno>
#include <chrono>
#include <csignal>
#include <cctype>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <fcntl.h>
#include <string>
#include <system_error>
#include <optional>
#include <sstream>
#include <vector>

#include <sys/types.h>
#include <unistd.h>

namespace
{
namespace fs = std::filesystem;
using Clock = std::chrono::steady_clock;
using ProcessId = pid_t;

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

enum class Service
{
    MySql,
    Auth,
    World
};

struct Launcher
{
    fs::path root;
    GtkWidget* window = nullptr;
    GtkWidget* mysqlStatus = nullptr;
    GtkWidget* authStatus = nullptr;
    GtkWidget* worldStatus = nullptr;
    GtkWidget* worldUptime = nullptr;
    GtkWidget* autoRestartCheck = nullptr;
    GtkWidget* message = nullptr;
    GtkWidget* startButton = nullptr;
    GtkWidget* stopButton = nullptr;
    GtkWidget* restartButton = nullptr;
    GtkWidget* clientPath = nullptr;
    GtkWidget* launchClientButton = nullptr;
    fs::path clientRoot;
    Operation operation = Operation::Idle;
    Clock::time_point phaseStarted = Clock::now();
    ProcessId lastObservedWorldProcess = 0;
    bool autoRestartWorld = false;
    bool worldRestartSuppressed = false;
    gulong autoRestartHandler = 0;
};

char const* Css = R"CSS(
window {
    background-image: linear-gradient(to bottom, #1b222c, #080c12);
    color: #e2e6eb;
}
#header {
    background-image: linear-gradient(to bottom, #222a35, #141a22);
    border-bottom: 4px solid #df7f29;
    padding: 16px 24px 13px 24px;
}
#title {
    color: #f39a43;
    font-size: 25px;
    font-weight: 800;
    letter-spacing: 1px;
}
#subtitle {
    color: #e2e6eb;
    font-size: 16px;
    font-weight: 600;
}
#location {
    color: #9ba9b7;
    font-size: 12px;
}
#status-panel {
    background-color: #192029;
    border: 1px solid #435263;
    border-radius: 10px;
    padding: 10px 20px;
}
.service-name {
    color: #e2e6eb;
    font-size: 16px;
    font-weight: 600;
    padding: 8px;
}
.running {
    color: #5cdc82;
    font-size: 15px;
    font-weight: 700;
    padding: 8px;
}
.stopped {
    color: #e16969;
    font-size: 15px;
    font-weight: 700;
    padding: 8px;
}
button {
    min-height: 38px;
    border-radius: 8px;
    border: 1px solid #4b5f71;
    background-image: none;
    background-color: #25313d;
    color: #e8edf2;
    font-weight: 700;
}
button:hover { background-color: #334252; }
button:disabled { background-color: #25292f; color: #70777f; }
button.start { background-color: #b95820; border-color: #ff9c40; }
button.start:hover { background-color: #ce6929; }
button.stop { background-color: #702b30; border-color: #c25353; }
button.stop:hover { background-color: #84363c; }
button.restart { background-color: #1b698b; border-color: #48bce2; }
button.restart:hover { background-color: #237fa5; }
button.launch { background-color: #2d7048; border-color: #5cdc82; }
button.launch:hover { background-color: #38895a; }
button.pizza {
    background-color: #96371c;
    border: 2px solid #f48b2a;
    color: #ffef97;
    font-family: "Comic Sans MS", "Noto Color Emoji", cursive;
    font-size: 16px;
    font-weight: 800;
}
button.pizza:hover { background-color: #ae4724; }
button.patreon {
    background-color: #6a3989;
    border: 2px solid #d976ff;
    color: #ff424d;
    font-size: 25px;
    font-weight: 800;
}
button.patreon:hover { background-color: #7d45a2; }
#world-controls {
    background-color: #192029;
    border: 1px solid #435263;
    border-radius: 8px;
    padding: 7px 12px;
}
.world-uptime { color: #b8c5d1; font-size: 14px; font-weight: 700; }
checkbutton { color: #e2e6eb; font-size: 14px; font-weight: 600; }
checkbutton check { min-width: 18px; min-height: 18px; }
#client-panel {
    background-color: #192029;
    border: 1px solid #435263;
    border-radius: 9px;
    padding: 11px 16px;
}
.client-title { color: #f39a43; font-size: 14px; font-weight: 700; }
.client-path { color: #b8c5d1; font-size: 12px; }
#message-panel {
    background-color: #101921;
    border: 1px solid #2a799a;
    border-radius: 8px;
    padding: 14px 18px;
}
#message { color: #7dbbeb; font-size: 13px; }
)CSS";

fs::path ExecutableDirectory()
{
    std::vector<char> buffer(4096);
    for (;;)
    {
        ssize_t const length = readlink("/proc/self/exe", buffer.data(), buffer.size());
        if (length < 0)
            return fs::current_path();
        if (static_cast<std::size_t>(length) < buffer.size())
            return fs::path(std::string(buffer.data(), static_cast<std::size_t>(length))).parent_path();
        buffer.resize(buffer.size() * 2);
    }
}

fs::path SettingsPath(Launcher const& launcher)
{
    return launcher.root / "DinklepackLauncher.conf";
}

std::string ReadSetting(Launcher const& launcher, std::string const& key)
{
    std::ifstream input(SettingsPath(launcher));
    if (!input)
        return {};
    std::string const prefix = key + "=";
    std::string line;
    while (std::getline(input, line))
    {
        if (!line.empty() && line.back() == '\r')
            line.pop_back();
        if (line.rfind(prefix, 0) == 0)
            return line.substr(prefix.size());
    }
    return {};
}

bool WriteSetting(Launcher const& launcher, std::string const& key, std::string value)
{
    value.erase(std::remove(value.begin(), value.end(), '\r'), value.end());
    value.erase(std::remove(value.begin(), value.end(), '\n'), value.end());
    std::string const prefix = key + "=";
    std::vector<std::string> lines;
    bool replaced = false;
    {
        std::ifstream input(SettingsPath(launcher));
        std::string line;
        while (std::getline(input, line))
        {
            if (!line.empty() && line.back() == '\r')
                line.pop_back();
            if (line.rfind(prefix, 0) == 0)
            {
                line = prefix + value;
                replaced = true;
            }
            if (!line.empty())
                lines.push_back(std::move(line));
        }
    }
    if (!replaced)
        lines.push_back(prefix + value);

    fs::path const temporary = SettingsPath(launcher).string() + ".tmp";
    {
        std::ofstream output(temporary, std::ios::trunc);
        if (!output)
            return false;
        for (std::string const& line : lines)
            output << line << '\n';
        output.flush();
        if (!output)
            return false;
    }
    std::error_code error;
    fs::rename(temporary, SettingsPath(launcher), error);
    if (error)
    {
        fs::remove(temporary, error);
        return false;
    }
    return true;
}

fs::path ServicePath(Launcher const& launcher, Service service)
{
    switch (service)
    {
        case Service::MySql: return launcher.root / "mysql" / "bin" / "mysqld";
        case Service::Auth: return launcher.root / "authserver";
        case Service::World: return launcher.root / "worldserver";
    }
    return {};
}

bool IsNumeric(std::string const& value)
{
    return !value.empty() && std::all_of(value.begin(), value.end(), [](unsigned char character)
    {
        return std::isdigit(character) != 0;
    });
}

bool SameExecutable(fs::path const& candidate, fs::path const& expected)
{
    std::error_code error;
    bool const equivalent = fs::equivalent(candidate, expected, error);
    if (!error)
        return equivalent;

    error.clear();
    fs::path const candidatePath = fs::weakly_canonical(candidate, error);
    if (error)
        return false;
    error.clear();
    fs::path const expectedPath = fs::weakly_canonical(expected, error);
    return !error && candidatePath == expectedPath;
}

ProcessId FindProcess(Launcher const& launcher, Service service)
{
    fs::path const expected = ServicePath(launcher, service);
    std::error_code iteratorError;
    for (fs::directory_iterator entry("/proc", iteratorError), end; entry != end && !iteratorError;
         entry.increment(iteratorError))
    {
        std::string const name = entry->path().filename().string();
        if (!IsNumeric(name))
            continue;

        std::error_code linkError;
        fs::path const executable = fs::read_symlink(entry->path() / "exe", linkError);
        if (!linkError && SameExecutable(executable, expected))
            return static_cast<ProcessId>(std::stol(name));
    }
    return 0;
}

std::string FormatUptime(unsigned long long seconds)
{
    unsigned long long const days = seconds / 86400;
    seconds %= 86400;
    unsigned long long const hours = seconds / 3600;
    seconds %= 3600;
    unsigned long long const minutes = seconds / 60;
    seconds %= 60;

    if (days)
        return std::to_string(days) + "d " + std::to_string(hours) + "h " + std::to_string(minutes) + "m";
    if (hours)
        return std::to_string(hours) + "h " + std::to_string(minutes) + "m " + std::to_string(seconds) + "s";
    return std::to_string(minutes) + "m " + std::to_string(seconds) + "s";
}

std::string WorldUptime(ProcessId process)
{
    if (!process)
        return "World uptime: --";

    std::ifstream statFile("/proc/" + std::to_string(process) + "/stat");
    std::string statLine;
    if (!std::getline(statFile, statLine))
        return "World uptime: unavailable";
    std::size_t const closeParenthesis = statLine.rfind(')');
    if (closeParenthesis == std::string::npos || closeParenthesis + 2 >= statLine.size())
        return "World uptime: unavailable";

    std::istringstream fields(statLine.substr(closeParenthesis + 2));
    std::string value;
    for (int field = 3; field <= 22; ++field)
    {
        if (!(fields >> value))
            return "World uptime: unavailable";
    }
    char* end = nullptr;
    unsigned long long const startTicks = std::strtoull(value.c_str(), &end, 10);
    if (!end || *end != '\0')
        return "World uptime: unavailable";

    std::ifstream uptimeFile("/proc/uptime");
    double elapsedSinceBoot = 0.0;
    if (!(uptimeFile >> elapsedSinceBoot))
        return "World uptime: unavailable";
    long const clockTicks = sysconf(_SC_CLK_TCK);
    if (clockTicks <= 0)
        return "World uptime: unavailable";

    double const elapsed = elapsedSinceBoot - static_cast<double>(startTicks) / static_cast<double>(clockTicks);
    return "World uptime: " + FormatUptime(static_cast<unsigned long long>(std::max(0.0, elapsed)));
}

void SetMessage(Launcher& launcher, std::string const& message)
{
    gtk_label_set_text(GTK_LABEL(launcher.message), message.c_str());
}

std::string ErrorText(char const* action)
{
    return std::string(action) + ": " + std::strerror(errno);
}

std::vector<std::string> MySqlArguments(Launcher const& launcher)
{
    fs::path const linuxConfig = launcher.root / "mysql" / "my.cnf";
    fs::path const windowsConfig = launcher.root / "mysql" / "my.ini";
    if (fs::is_regular_file(linuxConfig))
        return { "--defaults-file=" + linuxConfig.string() };
    if (fs::is_regular_file(windowsConfig))
        return { "--defaults-file=" + windowsConfig.string() };
    return {};
}

bool CommandOnPath(char const* command)
{
    char const* pathVariable = std::getenv("PATH");
    if (!pathVariable)
        return false;
    std::string const paths(pathVariable);
    std::size_t start = 0;
    while (start <= paths.size())
    {
        std::size_t const end = paths.find(':', start);
        std::string const directory = paths.substr(start,
            end == std::string::npos ? std::string::npos : end - start);
        fs::path const candidate = (directory.empty() ? fs::path(".") : fs::path(directory)) / command;
        if (access(candidate.c_str(), X_OK) == 0)
            return true;
        if (end == std::string::npos)
            break;
        start = end + 1;
    }
    return false;
}

struct ClientCommand
{
    fs::path executable;
    bool useWine = false;
};

std::optional<ClientCommand> FindClientCommand(Launcher const& launcher)
{
    if (launcher.clientRoot.empty())
        return std::nullopt;

    for (char const* name : { "Wow", "wow" })
    {
        fs::path const candidate = launcher.clientRoot / name;
        if (fs::is_regular_file(candidate) && access(candidate.c_str(), X_OK) == 0)
            return ClientCommand{ candidate, false };
    }
    for (char const* name : { "Wow.exe", "WoW.exe", "Wow-64.exe" })
    {
        fs::path const candidate = launcher.clientRoot / name;
        if (fs::is_regular_file(candidate) && CommandOnPath("wine"))
            return ClientCommand{ candidate, true };
    }
    return std::nullopt;
}

bool StartClient(Launcher& launcher)
{
    std::optional<ClientCommand> const command = FindClientCommand(launcher);
    if (!command)
    {
        SetMessage(launcher,
            "No launchable client was found. A Windows Wow.exe requires Wine to be installed.");
        return false;
    }

    std::error_code directoryError;
    fs::create_directories(launcher.root / "Logs", directoryError);
    pid_t const child = fork();
    if (child < 0)
    {
        SetMessage(launcher, ErrorText("Could not fork the game client"));
        return false;
    }
    if (child == 0)
    {
        if (setsid() < 0 || chdir(launcher.clientRoot.c_str()) != 0)
            _exit(126);
        int const input = open("/dev/null", O_RDONLY);
        if (input >= 0)
        {
            dup2(input, STDIN_FILENO);
            close(input);
        }
        fs::path const logPath = launcher.root / "Logs" / "launcher-wow.log";
        int const output = open(logPath.c_str(), O_WRONLY | O_CREAT | O_APPEND, 0644);
        if (output >= 0)
        {
            dup2(output, STDOUT_FILENO);
            dup2(output, STDERR_FILENO);
            close(output);
        }
        if (command->useWine)
            execlp("wine", "wine", command->executable.c_str(), static_cast<char*>(nullptr));
        else
            execl(command->executable.c_str(), command->executable.c_str(), static_cast<char*>(nullptr));
        _exit(127);
    }
    SetMessage(launcher, command->useWine ?
        "World of Warcraft client launched through Wine." : "World of Warcraft client launched.");
    return true;
}

bool StartProcess(Launcher& launcher, Service service)
{
    fs::path const executable = ServicePath(launcher, service);
    if (!fs::is_regular_file(executable))
    {
        SetMessage(launcher, "Missing required executable: " + executable.string());
        return false;
    }
    if (access(executable.c_str(), X_OK) != 0)
    {
        SetMessage(launcher, "Executable permission is missing: " + executable.string() +
            " (run chmod +x on it)");
        return false;
    }

    std::vector<std::string> arguments;
    std::string logName;
    switch (service)
    {
        case Service::MySql:
            arguments = MySqlArguments(launcher);
            logName = "launcher-mysql.log";
            break;
        case Service::Auth: logName = "launcher-authserver.log"; break;
        case Service::World: logName = "launcher-worldserver.log"; break;
    }

    std::error_code directoryError;
    fs::create_directories(launcher.root / "Logs", directoryError);
    pid_t const child = fork();
    if (child < 0)
    {
        SetMessage(launcher, ErrorText("Could not fork server process"));
        return false;
    }
    if (child == 0)
    {
        if (setsid() < 0 || chdir(launcher.root.c_str()) != 0)
            _exit(126);

        int const input = open("/dev/null", O_RDONLY);
        if (input >= 0)
        {
            dup2(input, STDIN_FILENO);
            close(input);
        }
        fs::path const logPath = launcher.root / "Logs" / logName;
        int const output = open(logPath.c_str(), O_WRONLY | O_CREAT | O_APPEND, 0644);
        if (output >= 0)
        {
            dup2(output, STDOUT_FILENO);
            dup2(output, STDERR_FILENO);
            close(output);
        }

        std::string executableText = executable.string();
        std::vector<char*> argv;
        argv.push_back(executableText.data());
        for (std::string& argument : arguments)
            argv.push_back(argument.data());
        argv.push_back(nullptr);
        execv(executable.c_str(), argv.data());
        _exit(127);
    }
    return true;
}

bool RequestGracefulStop(Launcher& launcher, Service service, ProcessId process)
{
    if (!process)
        return true;

    // AzerothCore handles SIGINT like a console Ctrl+C. MySQL's documented
    // graceful Unix shutdown signal is SIGTERM. No SIGKILL fallback is used.
    int const signalValue = service == Service::MySql ? SIGTERM : SIGINT;
    if (kill(process, signalValue) == 0 || errno == ESRCH)
        return true;

    SetMessage(launcher, "Could not request graceful shutdown: " + std::string(std::strerror(errno)) +
        ". The process was left running.");
    launcher.operation = Operation::Idle;
    return false;
}

void BeginPhase(Launcher& launcher, Operation operation, std::string const& message)
{
    launcher.operation = operation;
    launcher.phaseStarted = Clock::now();
    SetMessage(launcher, message);
}

void BeginStartingAuth(Launcher& launcher)
{
    if (!FindProcess(launcher, Service::Auth) && !StartProcess(launcher, Service::Auth))
    {
        launcher.operation = Operation::Idle;
        return;
    }
    BeginPhase(launcher, Operation::StartingAuth, "Starting authentication server...");
}

void BeginStartingWorld(Launcher& launcher)
{
    if (!FindProcess(launcher, Service::World) && !StartProcess(launcher, Service::World))
    {
        launcher.operation = Operation::Idle;
        return;
    }
    BeginPhase(launcher, Operation::StartingWorld, "Starting world server...");
}

void StartAll(Launcher& launcher)
{
    if (launcher.operation != Operation::Idle)
        return;
    launcher.worldRestartSuppressed = false;
    if (!FindProcess(launcher, Service::MySql))
    {
        if (!StartProcess(launcher, Service::MySql))
            return;
        BeginPhase(launcher, Operation::StartingMySql, "Starting MySQL...");
        return;
    }
    BeginStartingAuth(launcher);
}

void BeginStoppingAuth(Launcher& launcher)
{
    ProcessId const auth = FindProcess(launcher, Service::Auth);
    if (!auth)
    {
        ProcessId const mysql = FindProcess(launcher, Service::MySql);
        if (!mysql)
        {
            BeginPhase(launcher, Operation::Idle, "All Dinklepack server processes are stopped.");
            return;
        }
        if (!RequestGracefulStop(launcher, Service::MySql, mysql))
            return;
        BeginPhase(launcher, Operation::StoppingMySql, "Waiting for MySQL to shut down cleanly...");
        return;
    }
    if (!RequestGracefulStop(launcher, Service::Auth, auth))
        return;
    BeginPhase(launcher, Operation::StoppingAuth, "Waiting for authentication server to stop...");
}

void StopAll(Launcher& launcher)
{
    if (launcher.operation != Operation::Idle)
        return;
    launcher.worldRestartSuppressed = true;
    ProcessId const world = FindProcess(launcher, Service::World);
    if (!world)
    {
        BeginStoppingAuth(launcher);
        return;
    }
    if (!RequestGracefulStop(launcher, Service::World, world))
        return;
    BeginPhase(launcher, Operation::StoppingWorld, "Waiting for world server to save and stop...");
}

void RestartWorld(Launcher& launcher)
{
    if (launcher.operation != Operation::Idle)
        return;
    launcher.worldRestartSuppressed = true;
    ProcessId const world = FindProcess(launcher, Service::World);
    if (!world)
    {
        BeginStartingWorld(launcher);
        return;
    }
    if (!RequestGracefulStop(launcher, Service::World, world))
        return;
    BeginPhase(launcher, Operation::RestartStoppingWorld,
        "Waiting for world server to save before restart...");
}

void FailTimedOperation(Launcher& launcher, std::string const& processName)
{
    launcher.operation = Operation::Idle;
    SetMessage(launcher, processName +
        " did not respond in time. Inspect its log or stop it manually; it was not killed.");
}

void MonitorWorldServer(Launcher& launcher)
{
    ProcessId const world = FindProcess(launcher, Service::World);
    if (world)
    {
        launcher.lastObservedWorldProcess = world;
        if (launcher.operation == Operation::Idle)
            launcher.worldRestartSuppressed = false;
        return;
    }

    if (!launcher.lastObservedWorldProcess)
        return;

    launcher.lastObservedWorldProcess = 0;
    if (!launcher.autoRestartWorld || launcher.worldRestartSuppressed || launcher.operation != Operation::Idle)
        return;
    if (!FindProcess(launcher, Service::MySql) || !FindProcess(launcher, Service::Auth))
    {
        SetMessage(launcher, "World server exited, but MySQL or authserver is not running. Automatic restart was skipped.");
        return;
    }

    BeginPhase(launcher, Operation::AutoRestartWaiting,
        "World server exited unexpectedly. Restarting automatically in 3 seconds...");
}

void AdvanceOperation(Launcher& launcher)
{
    auto const elapsed = std::chrono::duration_cast<std::chrono::milliseconds>(
        Clock::now() - launcher.phaseStarted).count();
    switch (launcher.operation)
    {
        case Operation::StartingMySql:
            if (FindProcess(launcher, Service::MySql) && elapsed >= 3000)
                BeginStartingAuth(launcher);
            else if (elapsed >= 15000)
                FailTimedOperation(launcher, "MySQL");
            break;
        case Operation::StartingAuth:
            if (FindProcess(launcher, Service::Auth) && elapsed >= 1500)
                BeginStartingWorld(launcher);
            else if (elapsed >= 15000)
                FailTimedOperation(launcher, "Authentication server");
            break;
        case Operation::StartingWorld:
            if (FindProcess(launcher, Service::World) && elapsed >= 1000)
            {
                launcher.worldRestartSuppressed = false;
                BeginPhase(launcher, Operation::Idle, "Dinklepack server is running.");
            }
            else if (elapsed >= 15000)
                FailTimedOperation(launcher, "World server");
            break;
        case Operation::StoppingWorld:
            if (!FindProcess(launcher, Service::World))
                BeginStoppingAuth(launcher);
            else if (elapsed >= 30000)
                FailTimedOperation(launcher, "World server");
            break;
        case Operation::StoppingAuth:
            if (!FindProcess(launcher, Service::Auth))
            {
                ProcessId const mysql = FindProcess(launcher, Service::MySql);
                if (!mysql)
                    BeginPhase(launcher, Operation::Idle, "All Dinklepack server processes are stopped.");
                else if (RequestGracefulStop(launcher, Service::MySql, mysql))
                    BeginPhase(launcher, Operation::StoppingMySql,
                        "Waiting for MySQL to shut down cleanly...");
            }
            else if (elapsed >= 15000)
                FailTimedOperation(launcher, "Authentication server");
            break;
        case Operation::StoppingMySql:
            if (!FindProcess(launcher, Service::MySql))
                BeginPhase(launcher, Operation::Idle, "All Dinklepack server processes are stopped.");
            else if (elapsed >= 30000)
                FailTimedOperation(launcher, "MySQL");
            break;
        case Operation::RestartStoppingWorld:
            if (!FindProcess(launcher, Service::World))
            {
                if (StartProcess(launcher, Service::World))
                    BeginPhase(launcher, Operation::RestartStartingWorld, "Restarting world server...");
                else
                    launcher.operation = Operation::Idle;
            }
            else if (elapsed >= 30000)
                FailTimedOperation(launcher, "World server");
            break;
        case Operation::RestartStartingWorld:
            if (FindProcess(launcher, Service::World) && elapsed >= 1000)
            {
                launcher.worldRestartSuppressed = false;
                BeginPhase(launcher, Operation::Idle, "World server restarted.");
            }
            else if (elapsed >= 15000)
                FailTimedOperation(launcher, "World server");
            break;
        case Operation::AutoRestartWaiting:
            if (FindProcess(launcher, Service::World))
                BeginPhase(launcher, Operation::Idle, "World server is running.");
            else if (elapsed >= 3000)
            {
                if (!FindProcess(launcher, Service::MySql) || !FindProcess(launcher, Service::Auth))
                {
                    launcher.operation = Operation::Idle;
                    SetMessage(launcher, "World server restart was skipped because MySQL or authserver is not running.");
                }
                else if (StartProcess(launcher, Service::World))
                    BeginPhase(launcher, Operation::RestartStartingWorld, "Restarting world server automatically...");
                else
                    launcher.operation = Operation::Idle;
            }
            break;
        case Operation::Idle:
            break;
    }
}

void SetStatus(GtkWidget* label, bool running)
{
    gtk_label_set_text(GTK_LABEL(label), running ? "●  RUNNING" : "●  STOPPED");
    GtkStyleContext* context = gtk_widget_get_style_context(label);
    gtk_style_context_remove_class(context, running ? "stopped" : "running");
    gtk_style_context_add_class(context, running ? "running" : "stopped");
}

void RefreshStatus(Launcher& launcher)
{
    bool const mysql = FindProcess(launcher, Service::MySql) != 0;
    bool const auth = FindProcess(launcher, Service::Auth) != 0;
    ProcessId const worldProcess = FindProcess(launcher, Service::World);
    bool const world = worldProcess != 0;
    SetStatus(launcher.mysqlStatus, mysql);
    SetStatus(launcher.authStatus, auth);
    SetStatus(launcher.worldStatus, world);
    if (launcher.worldUptime)
        gtk_label_set_text(GTK_LABEL(launcher.worldUptime), WorldUptime(worldProcess).c_str());

    bool const idle = launcher.operation == Operation::Idle;
    gtk_widget_set_sensitive(launcher.startButton, idle && !(mysql && auth && world));
    gtk_widget_set_sensitive(launcher.stopButton, idle && (mysql || auth || world));
    gtk_widget_set_sensitive(launcher.restartButton, idle && world);
    if (launcher.clientPath)
        gtk_label_set_text(GTK_LABEL(launcher.clientPath), launcher.clientRoot.empty() ?
            "No client folder selected" : launcher.clientRoot.c_str());
    if (launcher.launchClientButton)
        gtk_widget_set_sensitive(launcher.launchClientButton, FindClientCommand(launcher).has_value());
}

bool OpenDirectory(Launcher& launcher, char const* relativePath)
{
    fs::path const path = launcher.root / relativePath;
    if (!fs::is_directory(path))
    {
        SetMessage(launcher, "Folder not found: " + path.string());
        return false;
    }

    pid_t const child = fork();
    if (child < 0)
    {
        SetMessage(launcher, ErrorText("Could not open folder"));
        return false;
    }
    if (child == 0)
    {
        setsid();
        execlp("xdg-open", "xdg-open", path.c_str(), static_cast<char*>(nullptr));
        _exit(127);
    }
    return true;
}

GtkWidget* MakeLabel(char const* text, char const* cssClass, float alignment)
{
    GtkWidget* label = gtk_label_new(text);
    gtk_label_set_xalign(GTK_LABEL(label), alignment);
    if (cssClass)
        gtk_style_context_add_class(gtk_widget_get_style_context(label), cssClass);
    return label;
}

GtkWidget* MakeButton(char const* text, char const* cssClass, GCallback callback, Launcher* launcher)
{
    GtkWidget* button = gtk_button_new_with_label(text);
    if (cssClass)
        gtk_style_context_add_class(gtk_widget_get_style_context(button), cssClass);
    g_signal_connect(button, "clicked", callback, launcher);
    return button;
}

void OnStart(GtkButton*, gpointer data)
{
    Launcher& launcher = *static_cast<Launcher*>(data);
    StartAll(launcher);
    RefreshStatus(launcher);
}

void OnStop(GtkButton*, gpointer data)
{
    Launcher& launcher = *static_cast<Launcher*>(data);
    StopAll(launcher);
    RefreshStatus(launcher);
}

void OnRestart(GtkButton*, gpointer data)
{
    Launcher& launcher = *static_cast<Launcher*>(data);
    RestartWorld(launcher);
    RefreshStatus(launcher);
}

void OnLogs(GtkButton*, gpointer data)
{
    OpenDirectory(*static_cast<Launcher*>(data), "Logs");
}

void OnConfigs(GtkButton*, gpointer data)
{
    OpenDirectory(*static_cast<Launcher*>(data), "configs");
}

void OnSetClientFolder(GtkButton*, gpointer data)
{
    Launcher& launcher = *static_cast<Launcher*>(data);
    GtkWidget* dialog = gtk_file_chooser_dialog_new("Choose the folder containing Wow.exe",
        GTK_WINDOW(launcher.window), GTK_FILE_CHOOSER_ACTION_SELECT_FOLDER,
        "Cancel", GTK_RESPONSE_CANCEL, "Select Folder", GTK_RESPONSE_ACCEPT, nullptr);
    if (!launcher.clientRoot.empty() && fs::is_directory(launcher.clientRoot))
        gtk_file_chooser_set_current_folder(GTK_FILE_CHOOSER(dialog), launcher.clientRoot.c_str());

    if (gtk_dialog_run(GTK_DIALOG(dialog)) == GTK_RESPONSE_ACCEPT)
    {
        char* selected = gtk_file_chooser_get_filename(GTK_FILE_CHOOSER(dialog));
        if (selected)
        {
            launcher.clientRoot = fs::path(selected);
            g_free(selected);
            if (!WriteSetting(launcher, "linux_client_directory", launcher.clientRoot.string()))
                SetMessage(launcher, "The folder was selected, but DinklepackLauncher.conf could not be saved.");
            else if (!FindClientCommand(launcher))
                SetMessage(launcher,
                    "Client folder saved, but no native Wow executable or Wine-ready Wow.exe was found.");
            else
                SetMessage(launcher, "Client folder saved. It will be reused on future launches.");
        }
    }
    gtk_widget_destroy(dialog);
    RefreshStatus(launcher);
}

void OnLaunchClient(GtkButton*, gpointer data)
{
    Launcher& launcher = *static_cast<Launcher*>(data);
    StartClient(launcher);
    RefreshStatus(launcher);
}

void OnOrderPizza(GtkButton*, gpointer data)
{
    Launcher& launcher = *static_cast<Launcher*>(data);
    pid_t const child = fork();
    if (child < 0)
    {
        SetMessage(launcher, ErrorText("Could not open Pizza Hut"));
        return;
    }
    if (child == 0)
    {
        setsid();
        execlp("xdg-open", "xdg-open", "https://www.pizzahut.com/", static_cast<char*>(nullptr));
        _exit(127);
    }
    SetMessage(launcher, "Pizza Hut opened. The raid has been supplied.");
}

void OnOpenPatreon(GtkButton*, gpointer data)
{
    Launcher& launcher = *static_cast<Launcher*>(data);
    pid_t const child = fork();
    if (child < 0)
    {
        SetMessage(launcher, ErrorText("Could not open Patreon"));
        return;
    }
    if (child == 0)
    {
        setsid();
        execlp("xdg-open", "xdg-open", "https://www.patreon.com/Dinklepack5", static_cast<char*>(nullptr));
        _exit(127);
    }
    SetMessage(launcher, "Patreon opened. Thanks for supporting Dinklepack.");
}

void OnAutoRestartToggled(GtkToggleButton* button, gpointer data)
{
    Launcher& launcher = *static_cast<Launcher*>(data);
    bool const enabled = gtk_toggle_button_get_active(button) != FALSE;
    if (!WriteSetting(launcher, "world_auto_restart", enabled ? "1" : "0"))
    {
        g_signal_handler_block(button, launcher.autoRestartHandler);
        gtk_toggle_button_set_active(button, launcher.autoRestartWorld ? TRUE : FALSE);
        g_signal_handler_unblock(button, launcher.autoRestartHandler);
        SetMessage(launcher, "Could not save the automatic restart setting.");
        return;
    }

    launcher.autoRestartWorld = enabled;
    SetMessage(launcher, enabled ?
        "Automatic world-server restart is armed while this launcher is open." :
        "Automatic world-server restart is disabled.");
}

gboolean OnTimer(gpointer data)
{
    Launcher& launcher = *static_cast<Launcher*>(data);
    AdvanceOperation(launcher);
    MonitorWorldServer(launcher);
    RefreshStatus(launcher);
    return G_SOURCE_CONTINUE;
}

gboolean OnDelete(GtkWidget*, GdkEvent*, gpointer data)
{
    Launcher& launcher = *static_cast<Launcher*>(data);
    bool const running = FindProcess(launcher, Service::MySql) ||
        FindProcess(launcher, Service::Auth) || FindProcess(launcher, Service::World);
    if (!running)
        return FALSE;

    GtkWidget* dialog = gtk_message_dialog_new(GTK_WINDOW(launcher.window), GTK_DIALOG_MODAL,
        GTK_MESSAGE_INFO, GTK_BUTTONS_YES_NO,
        "Server processes are still running. Closing the launcher will leave them running.\n\nClose the launcher?");
    gtk_window_set_title(GTK_WINDOW(dialog), "Dinklepack Server");
    gint const response = gtk_dialog_run(GTK_DIALOG(dialog));
    gtk_widget_destroy(dialog);
    return response == GTK_RESPONSE_YES ? FALSE : TRUE;
}

void AddStatusRow(GtkGrid* grid, int row, char const* name, GtkWidget*& status)
{
    GtkWidget* service = MakeLabel(name, "service-name", 0.0F);
    status = MakeLabel("●  STOPPED", "stopped", 1.0F);
    gtk_widget_set_hexpand(service, TRUE);
    gtk_widget_set_hexpand(status, TRUE);
    gtk_grid_attach(grid, service, 0, row, 1, 1);
    gtk_grid_attach(grid, status, 1, row, 1, 1);
}

void ApplyCss()
{
    GtkCssProvider* provider = gtk_css_provider_new();
    gtk_css_provider_load_from_data(provider, Css, -1, nullptr);
    gtk_style_context_add_provider_for_screen(gdk_screen_get_default(), GTK_STYLE_PROVIDER(provider),
        GTK_STYLE_PROVIDER_PRIORITY_APPLICATION);
    g_object_unref(provider);
}

void CreateInterface(Launcher& launcher)
{
    launcher.window = gtk_window_new(GTK_WINDOW_TOPLEVEL);
    gtk_window_set_title(GTK_WINDOW(launcher.window), "From the Ashes - Dinklepack Launcher");
    gtk_window_set_default_size(GTK_WINDOW(launcher.window), 690, 700);
    gtk_window_set_resizable(GTK_WINDOW(launcher.window), FALSE);
    gtk_container_set_border_width(GTK_CONTAINER(launcher.window), 0);

    fs::path const iconPath = launcher.root / "DinklepackLauncher.png";
    if (fs::is_regular_file(iconPath))
        gtk_window_set_icon_from_file(GTK_WINDOW(launcher.window), iconPath.c_str(), nullptr);

    GtkWidget* root = gtk_box_new(GTK_ORIENTATION_VERTICAL, 0);
    gtk_container_add(GTK_CONTAINER(launcher.window), root);

    GtkWidget* header = gtk_box_new(GTK_ORIENTATION_VERTICAL, 2);
    gtk_widget_set_name(header, "header");
    GtkWidget* title = MakeLabel("FROM THE ASHES", nullptr, 0.0F);
    gtk_widget_set_name(title, "title");
    GtkWidget* subtitle = MakeLabel("Dinklepack Server Control", nullptr, 0.0F);
    gtk_widget_set_name(subtitle, "subtitle");
    std::string const locationText = "Location: " + launcher.root.string();
    GtkWidget* location = MakeLabel(locationText.c_str(), nullptr, 0.0F);
    gtk_widget_set_name(location, "location");
    gtk_label_set_ellipsize(GTK_LABEL(location), PANGO_ELLIPSIZE_MIDDLE);
    gtk_box_pack_start(GTK_BOX(header), title, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(header), subtitle, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(header), location, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(root), header, FALSE, FALSE, 0);

    GtkWidget* content = gtk_box_new(GTK_ORIENTATION_VERTICAL, 16);
    gtk_container_set_border_width(GTK_CONTAINER(content), 24);
    gtk_box_pack_start(GTK_BOX(root), content, TRUE, TRUE, 0);

    GtkWidget* statusPanel = gtk_grid_new();
    gtk_widget_set_name(statusPanel, "status-panel");
    gtk_grid_set_column_spacing(GTK_GRID(statusPanel), 80);
    gtk_grid_set_row_spacing(GTK_GRID(statusPanel), 1);
    AddStatusRow(GTK_GRID(statusPanel), 0, "MySQL Database", launcher.mysqlStatus);
    AddStatusRow(GTK_GRID(statusPanel), 1, "Authentication Server", launcher.authStatus);
    AddStatusRow(GTK_GRID(statusPanel), 2, "World Server", launcher.worldStatus);
    gtk_box_pack_start(GTK_BOX(content), statusPanel, FALSE, FALSE, 0);

    GtkWidget* worldControls = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 16);
    gtk_widget_set_name(worldControls, "world-controls");
    launcher.worldUptime = MakeLabel("World uptime: --", "world-uptime", 0.0F);
    launcher.autoRestartCheck = gtk_check_button_new_with_label("Auto-restart World Server after a crash");
    gtk_toggle_button_set_active(GTK_TOGGLE_BUTTON(launcher.autoRestartCheck),
        launcher.autoRestartWorld ? TRUE : FALSE);
    gtk_box_pack_start(GTK_BOX(worldControls), launcher.worldUptime, TRUE, TRUE, 0);
    gtk_box_pack_end(GTK_BOX(worldControls), launcher.autoRestartCheck, FALSE, FALSE, 0);
    launcher.autoRestartHandler = g_signal_connect(launcher.autoRestartCheck, "toggled",
        G_CALLBACK(OnAutoRestartToggled), &launcher);
    gtk_box_pack_start(GTK_BOX(content), worldControls, FALSE, FALSE, 0);

    GtkWidget* primaryButtons = gtk_grid_new();
    gtk_grid_set_column_homogeneous(GTK_GRID(primaryButtons), TRUE);
    gtk_grid_set_column_spacing(GTK_GRID(primaryButtons), 16);
    launcher.startButton = MakeButton("START ALL", "start", G_CALLBACK(OnStart), &launcher);
    launcher.stopButton = MakeButton("STOP ALL", "stop", G_CALLBACK(OnStop), &launcher);
    launcher.restartButton = MakeButton("RESTART WORLD", "restart", G_CALLBACK(OnRestart), &launcher);
    gtk_grid_attach(GTK_GRID(primaryButtons), launcher.startButton, 0, 0, 1, 1);
    gtk_grid_attach(GTK_GRID(primaryButtons), launcher.stopButton, 1, 0, 1, 1);
    gtk_grid_attach(GTK_GRID(primaryButtons), launcher.restartButton, 2, 0, 1, 1);
    gtk_box_pack_start(GTK_BOX(content), primaryButtons, FALSE, FALSE, 0);

    GtkWidget* utilityButtons = gtk_grid_new();
    gtk_grid_set_column_homogeneous(GTK_GRID(utilityButtons), TRUE);
    gtk_grid_set_column_spacing(GTK_GRID(utilityButtons), 16);
    gtk_container_set_border_width(GTK_CONTAINER(utilityButtons), 0);
    gtk_grid_attach(GTK_GRID(utilityButtons),
        MakeButton("OPEN LOGS", nullptr, G_CALLBACK(OnLogs), &launcher), 0, 0, 1, 1);
    gtk_grid_attach(GTK_GRID(utilityButtons),
        MakeButton("OPEN CONFIGS", nullptr, G_CALLBACK(OnConfigs), &launcher), 1, 0, 1, 1);
    gtk_box_pack_start(GTK_BOX(content), utilityButtons, FALSE, FALSE, 0);

    GtkWidget* clientPanel = gtk_box_new(GTK_ORIENTATION_VERTICAL, 8);
    gtk_widget_set_name(clientPanel, "client-panel");
    GtkWidget* clientTitle = MakeLabel("GAME CLIENT", "client-title", 0.0F);
    launcher.clientPath = MakeLabel(launcher.clientRoot.empty() ? "No client folder selected" :
        launcher.clientRoot.c_str(), "client-path", 0.0F);
    gtk_label_set_ellipsize(GTK_LABEL(launcher.clientPath), PANGO_ELLIPSIZE_MIDDLE);
    GtkWidget* clientButtons = gtk_grid_new();
    gtk_grid_set_column_spacing(GTK_GRID(clientButtons), 12);
    GtkWidget* setClientFolder = MakeButton("SET FOLDER", nullptr, G_CALLBACK(OnSetClientFolder), &launcher);
    launcher.launchClientButton = MakeButton("LAUNCH CLIENT", "launch", G_CALLBACK(OnLaunchClient), &launcher);
    GtkWidget* orderPizza = MakeButton("🍕  PIZZA TIME!!  🍕", "pizza", G_CALLBACK(OnOrderPizza), &launcher);
    GtkWidget* openPatreon = MakeButton("●|", "patreon", G_CALLBACK(OnOpenPatreon), &launcher);
    gtk_widget_set_tooltip_text(openPatreon, "Open Dinklepack Patreon");
    gtk_widget_set_size_request(setClientFolder, 138, -1);
    gtk_widget_set_size_request(launcher.launchClientButton, 154, -1);
    gtk_widget_set_size_request(orderPizza, 222, -1);
    gtk_widget_set_size_request(openPatreon, 42, -1);
    gtk_grid_attach(GTK_GRID(clientButtons), setClientFolder, 0, 0, 1, 1);
    gtk_grid_attach(GTK_GRID(clientButtons), launcher.launchClientButton, 1, 0, 1, 1);
    gtk_grid_attach(GTK_GRID(clientButtons), orderPizza, 2, 0, 1, 1);
    gtk_grid_attach(GTK_GRID(clientButtons), openPatreon, 3, 0, 1, 1);
    gtk_box_pack_start(GTK_BOX(clientPanel), clientTitle, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(clientPanel), launcher.clientPath, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(clientPanel), clientButtons, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(content), clientPanel, FALSE, FALSE, 0);

    GtkWidget* messagePanel = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 0);
    gtk_widget_set_name(messagePanel, "message-panel");
    launcher.message = MakeLabel("Ready. Server processes are controlled gracefully.", nullptr, 0.0F);
    gtk_widget_set_name(launcher.message, "message");
    gtk_label_set_ellipsize(GTK_LABEL(launcher.message), PANGO_ELLIPSIZE_END);
    gtk_box_pack_start(GTK_BOX(messagePanel), launcher.message, TRUE, TRUE, 0);
    gtk_box_pack_end(GTK_BOX(content), messagePanel, FALSE, FALSE, 0);

    g_signal_connect(launcher.window, "delete-event", G_CALLBACK(OnDelete), &launcher);
    g_signal_connect(launcher.window, "destroy", G_CALLBACK(gtk_main_quit), nullptr);
}
}

int main(int argc, char** argv)
{
    gtk_init(&argc, &argv);
    std::signal(SIGCHLD, SIG_IGN);
    ApplyCss();

    Launcher launcher;
    launcher.root = ExecutableDirectory();
    launcher.clientRoot = fs::path(ReadSetting(launcher, "linux_client_directory"));
    launcher.autoRestartWorld = ReadSetting(launcher, "world_auto_restart") == "1";
    CreateInterface(launcher);
    RefreshStatus(launcher);
    g_timeout_add(500, OnTimer, &launcher);
    gtk_widget_show_all(launcher.window);
    gtk_main();
    return 0;
}
