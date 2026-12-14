@echo off
setlocal
set "WORLD_INSPECTOR_RUNTIME=C:\Users\Randall\.cache\codex-runtimes\codex-primary-runtime"
if not defined WORLD_INSPECTOR_PYTHON (
  set "WORLD_INSPECTOR_PYTHON=%WORLD_INSPECTOR_RUNTIME%\dependencies\python\python.exe"
)
if not exist "%WORLD_INSPECTOR_PYTHON%" (
  echo Set WORLD_INSPECTOR_PYTHON to a Python 3.10+ executable with numpy installed.
  exit /b 1
)
"%WORLD_INSPECTOR_PYTHON%" "%~dp0inspect_world.py" %*
exit /b %errorlevel%
