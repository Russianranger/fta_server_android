@echo off
setlocal
if defined WORLD_AUTHORING_PYTHON goto custom
set "CAVE_LAB_PYTHON=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if exist "%CAVE_LAB_PYTHON%" goto bundled
py -3 %*
exit /b %errorlevel%
:custom
"%WORLD_AUTHORING_PYTHON%" %*
exit /b %errorlevel%
:bundled
"%CAVE_LAB_PYTHON%" %*
exit /b %errorlevel%
