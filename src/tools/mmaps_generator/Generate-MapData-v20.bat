@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "RUN_LOCK="
set "RUN_LOCK_HELD="

rem Portable AzerothCore map/vmap/mmap generator.
rem Put this file beside map_extractor.exe, vmap4_extractor.exe,
rem vmap4_assembler.exe, mmaps_generator.exe, and mmaps-config.yaml.
rem
rem Usage:
rem   Generate-MapData-v20.bat [WoW client folder] [fresh output folder] [threads]
rem   Generate-MapData-v20.bat --resume [WoW client folder] [output folder] [threads]
rem   Generate-MapData-v20.bat --resume-mmaps [WoW client folder] [output folder] [threads]
rem
rem With no arguments it uses the configured WotLK client and creates
rem GeneratedData-v20 beside this batch file. --resume continues at VMAP
rem assembly. --resume-mmaps reuses completed maps/vmaps and safely fills
rem missing or stale mmap tiles.

if /I "%~1"=="/?" goto :usage
if /I "%~1"=="-h" goto :usage
if /I "%~1"=="--help" goto :usage

set "RUN_MODE=fresh"
if /I "%~1"=="--resume-mmaps" (
    set "RUN_MODE=resume-mmaps"
    shift
)
if /I "%~1"=="--resume" (
    set "RUN_MODE=resume"
    shift
)

set "TOOL_DIR=%~dp0"
set "DEFAULT_CLIENT=G:\WoW Stuff\WotlkClient_Burning"
set "CLIENT_DIR=%~1"
set "OUTPUT_DIR=%~2"
set "THREADS=%~3"

if not defined CLIENT_DIR set "CLIENT_DIR=%DEFAULT_CLIENT%"
if not defined OUTPUT_DIR set "OUTPUT_DIR=%TOOL_DIR%GeneratedData-v20"
if not defined THREADS set "THREADS=3"

for %%I in ("%CLIENT_DIR%") do set "CLIENT_DIR=%%~fI"
for %%I in ("%OUTPUT_DIR%") do set "OUTPUT_DIR=%%~fI"

set "MAP_EXTRACTOR=%TOOL_DIR%map_extractor.exe"
set "VMAP_EXTRACTOR=%TOOL_DIR%vmap4_extractor.exe"
set "VMAP_ASSEMBLER=%TOOL_DIR%vmap4_assembler.exe"
set "MMAPS_GENERATOR=%TOOL_DIR%mmaps_generator.exe"
set "MMAPS_CONFIG=%TOOL_DIR%mmaps-config.yaml"

call :require_file "%MAP_EXTRACTOR%" || goto :failed
call :require_file "%VMAP_EXTRACTOR%" || goto :failed
call :require_file "%VMAP_ASSEMBLER%" || goto :failed
call :require_file "%MMAPS_GENERATOR%" || goto :failed
call :require_file "%MMAPS_CONFIG%" || goto :failed

if /I "%RUN_MODE%"=="fresh" (
    if not exist "%CLIENT_DIR%\Data\" (
        echo ERROR: WoW client Data folder was not found:
        echo   "%CLIENT_DIR%"
        goto :failed
    )
)

echo(%THREADS%| findstr /r "^[1-9][0-9]*$" >nul
if errorlevel 1 (
    echo ERROR: Thread count must be a positive whole number. Received "%THREADS%".
    goto :failed
)

if /I "%RUN_MODE%"=="resume" (
    call :require_nonempty_directory "%OUTPUT_DIR%\maps" "extracted maps" || goto :failed
    call :require_nonempty_directory "%OUTPUT_DIR%\Buildings" "extracted VMAP Buildings" || goto :failed
    call :require_empty_directory "%OUTPUT_DIR%\vmaps" "assembled vmaps" || goto :failed
) else if /I "%RUN_MODE%"=="resume-mmaps" (
    call :require_nonempty_directory "%OUTPUT_DIR%\maps" "extracted maps" || goto :failed
    call :require_nonempty_directory "%OUTPUT_DIR%\vmaps" "assembled vmaps" || goto :failed
    if not exist "%OUTPUT_DIR%\mmaps\" (
        mkdir "%OUTPUT_DIR%\mmaps"
        if errorlevel 1 (
            echo ERROR: Could not create mmap output folder:
            echo   "%OUTPUT_DIR%\mmaps"
            goto :failed
        )
    )
) else (
    if exist "%OUTPUT_DIR%\" (
        for /f "delims=" %%F in ('dir /b /a "%OUTPUT_DIR%" 2^>nul') do (
            echo ERROR: Output folder is not empty. Refusing to mix generation runs:
            echo   "%OUTPUT_DIR%"
            echo Use --resume only after map and detailed VMAP extraction completed.
            echo Use --resume-mmaps when assembled maps and vmaps already exist.
            goto :failed
        )
    ) else (
        mkdir "%OUTPUT_DIR%"
        if errorlevel 1 (
            echo ERROR: Could not create output folder:
            echo   "%OUTPUT_DIR%"
            goto :failed
        )
    )
)

set "RUN_LOCK=%OUTPUT_DIR%\.mapgen-v20.lock"
mkdir "%RUN_LOCK%" 2>nul
if errorlevel 1 (
    echo ERROR: Another map generation run is using this output folder:
    echo   "%OUTPUT_DIR%"
    echo If no generator is running, remove only this stale lock directory:
    echo   "%RUN_LOCK%"
    goto :failed
)
set "RUN_LOCK_HELD=1"

echo.
echo Tools:  "%TOOL_DIR%"
echo Client: "%CLIENT_DIR%"
echo Output: "%OUTPUT_DIR%"
echo Threads: %THREADS%
echo Mode:    %RUN_MODE%
echo.
echo This is a full high-resolution v20 build. It can take a long time.
echo The map extractor uses -f 0 for maximum terrain-height precision.
echo.

pushd "%OUTPUT_DIR%" || (
    echo ERROR: Could not enter output folder.
    goto :failed
)

if /I "%RUN_MODE%"=="resume-mmaps" (
    echo Resuming MMAP generation from completed maps and vmaps.
    echo Existing valid tiles with matching settings will be skipped.
    goto :generate_mmaps
)

if /I "%RUN_MODE%"=="resume" (
    echo Resuming after completed map and detailed VMAP extraction.
    goto :assemble_vmaps
)

echo [1/4] Extracting maps and DBC files...
"%MAP_EXTRACTOR%" -f 0 -i "%CLIENT_DIR%" -o "%OUTPUT_DIR%"
if errorlevel 1 goto :tool_failed

echo [2/4] Extracting detailed collision vmaps...
rem vmap4_extractor expects -d to point directly at the Data directory.
rem -l retains the larger, more detailed vector data; -s is the compact mode.
"%VMAP_EXTRACTOR%" -l -d "%CLIENT_DIR%\Data"
if errorlevel 1 goto :tool_failed

:assemble_vmaps
if not exist "vmaps\" (
    mkdir "vmaps"
    if errorlevel 1 goto :tool_failed
)

echo [3/4] Assembling vmaps...
"%VMAP_ASSEMBLER%" "Buildings" "vmaps"
if errorlevel 1 goto :tool_failed

:generate_mmaps
echo [4/4] Generating mmaps...
set "MMAPS_LOG=%OUTPUT_DIR%\mmaps-generator.log"
echo Full generator output is also saved to:
echo   "%MMAPS_LOG%"
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command ^
  "& { & $env:MMAPS_GENERATOR --config $env:MMAPS_CONFIG --threads ([int]$env:THREADS) --silent 2>&1 | Tee-Object -FilePath $env:MMAPS_LOG; exit $LASTEXITCODE }"
if errorlevel 1 goto :tool_failed

popd
call :release_run_lock
echo.
echo SUCCESS: Map, VMAP, and MMAP generation completed in:
echo   "%OUTPUT_DIR%"
echo Verify map 169 files before deployment if Emerald Dream is expected.
echo Do not copy this folder into the server until you have reviewed the tool output.
goto :done

:tool_failed
set "TOOL_EXIT=%ERRORLEVEL%"
popd
call :release_run_lock
echo.
echo ERROR: A generator returned exit code %TOOL_EXIT%.
echo The output folder was intentionally preserved for inspection:
echo   "%OUTPUT_DIR%"
echo Do not deploy this partial generation run.
if defined MMAPS_LOG (
    echo Full MMAP generator log:
    echo   "%MMAPS_LOG%"
)
goto :failed

:release_run_lock
if not defined RUN_LOCK_HELD exit /b 0
rmdir "%RUN_LOCK%" 2>nul
if exist "%RUN_LOCK%\" (
    echo WARNING: Could not remove generation lock:
    echo   "%RUN_LOCK%"
) else (
    set "RUN_LOCK_HELD="
)
exit /b 0

:require_file
if exist "%~1" exit /b 0
echo ERROR: Required tool/config file is missing:
echo   "%~1"
exit /b 1

:require_nonempty_directory
if not exist "%~1\" (
    echo ERROR: Cannot resume because %~2 directory is missing:
    echo   "%~1"
    exit /b 1
)
for /f "delims=" %%F in ('dir /b /a "%~1" 2^>nul') do exit /b 0
echo ERROR: Cannot resume because %~2 directory is empty:
echo   "%~1"
exit /b 1

:require_empty_directory
if not exist "%~1\" exit /b 0
for /f "delims=" %%F in ('dir /b /a "%~1" 2^>nul') do (
    echo ERROR: Cannot resume VMAP assembly because %~2 already contains files:
    echo   "%~1"
    echo Preserve this output and use a fresh folder for a complete new run.
    exit /b 1
)
exit /b 0

:usage
echo.
echo Usage:
echo   %~nx0 [WoW client folder] [fresh output folder] [threads]
echo   %~nx0 --resume [WoW client folder] [output folder] [threads]
echo   %~nx0 --resume-mmaps [WoW client folder] [output folder] [threads]
echo.
echo Example:
echo   %~nx0 "G:\WoW Stuff\WotlkClient_Burning" "C:\AzerothCore\GeneratedData-v20" 3
echo   %~nx0 --resume
echo   %~nx0 --resume-mmaps
echo.
echo Place this batch file beside the four extractor executables and mmaps-config.yaml.
goto :done

:failed
call :release_run_lock
echo.
if not defined MAPGEN_NO_PAUSE pause
exit /b 1

:done
call :release_run_lock
echo.
if not defined MAPGEN_NO_PAUSE pause
exit /b 0
