// Exercise the production Windows startup state machine without starting or stopping any service.
#include "../src/main.cpp"
#include <iostream>
#include <stdexcept>

int wmain(int argc, wchar_t** argv)
{
    try
    {
        if (argc != 2)
            throw std::runtime_error("Pass the existing pack root");
        g_root = argv[1];
        std::string auth, world;
        if (!DatabaseReady::ReadConfig(JoinPath(g_root, L"configs\\authserver.conf"), auth) ||
            !DatabaseReady::ReadConfig(JoinPath(g_root, L"configs\\worldserver.conf"), world))
            throw std::runtime_error("Cannot read existing pack configs");
        auto require = [](bool value, char const* label)
        {
            if (!value)
                throw std::runtime_error(label);
            std::cout << "PASS: " << label << '\n';
        };
        std::wstring const library = JoinPath(g_root, L"libmysql.dll");
        require(DatabaseReady::Probe(library, auth, world) == DatabaseReady::Result::Ready,
            "All three configured databases answer real table queries");
        require(DatabaseReady::Probe(library, "", world) == DatabaseReady::Result::ConfigurationError,
            "Malformed config is rejected before attempting a connection");
        require(DatabaseReady::Probe(L"Z:\\missing-raid-readiness.dll", auth, world) ==
            DatabaseReady::Result::LibraryError, "Missing MySQL client library fails closed");
        require(DatabaseReady::Value("# LoginDatabaseInfo = bad\nLoginDatabaseInfo = \"host;3306;u;p;db\"\n",
            "LoginDatabaseInfo") == "host;3306;u;p;db", "Commented connection strings are ignored");
        PackProcessSnapshot const before = FindPackProcesses();
        require(before.mysql != 0 && before.auth != 0, "Existing MySQL and authserver fixture is available");
        StartAll();
        require(g_operation == Operation::StartingMySql,
            "Start All still waits when the MySQL process already exists");
        g_phaseStarted = GetTickCount64() - 6000;
        auto completed = [&](DatabaseReady::Result result)
        {
            g_databaseProbePid = before.mysql;
            std::promise<DatabaseReady::Result> promise;
            g_databaseProbe = promise.get_future();
            promise.set_value(result);
            AdvanceOperation();
        };
        completed(DatabaseReady::Result::Ready);
        require(g_operation == Operation::StartingMySql && g_databaseReadyChecks == 1,
            "One successful database check cannot start authserver");
        completed(DatabaseReady::Result::Retry);
        require(g_operation == Operation::StartingMySql && g_databaseReadyChecks == 0,
            "Unavailable tables reset readiness despite a live MySQL process");
        completed(DatabaseReady::Result::Ready);
        completed(DatabaseReady::Result::Ready);
        require(g_operation == Operation::StartingAuth,
            "Two successful checks advance to the already-running authserver");
        g_operation = Operation::StartingMySql;
        g_phaseStarted = GetTickCount64() - 120001;
        AdvanceOperation();
        require(g_operation == Operation::Idle, "Recovery timeout cancels startup");
        PackProcessSnapshot const after = FindPackProcesses();
        require(before.mysql == after.mysql && before.auth == after.auth && before.world == after.world,
            "Readiness verification leaves all existing services unchanged");
        return 0;
    }
    catch (std::exception const& error)
    {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
