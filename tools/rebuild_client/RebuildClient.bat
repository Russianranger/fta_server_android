@echo off
setlocal
title Dinklepack WoW 3.3.5a Client Rebuild

set "REBUILD_EXE=%~dp0RebuildClientTool\RebuildClient.exe"
if not exist "%REBUILD_EXE%" (
    echo ERROR: RebuildClient is not installed at:
    echo   %REBUILD_EXE%
    echo.
    pause
    exit /b 3
)

"%REBUILD_EXE%" %* --no-pause
set "REBUILD_EXIT=%ERRORLEVEL%"

echo.
if not "%REBUILD_EXIT%"=="0" echo RebuildClient exited with code %REBUILD_EXIT%.
pause
exit /b %REBUILD_EXIT%
