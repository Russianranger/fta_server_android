@echo off
setlocal EnableExtensions

:: Disables the scheduled Windows Backup and File History triggers found on this PC.
:: This does NOT delete existing backups or remove Windows recovery capability.
:: Run this file as Administrator.

net session >nul 2>&1
if not "%errorlevel%"=="0" (
    echo.
    echo ERROR: Right-click this file and choose "Run as administrator".
    pause
    exit /b 1
)

echo Disabling scheduled Windows system-image backups...
schtasks /Change /TN "\Microsoft\Windows\WindowsBackup\AutomaticBackup" /Disable

echo Disabling the Windows Backup skipped-backup notification task...
schtasks /Change /TN "\Microsoft\Windows\WindowsBackup\Windows Backup Monitor" /Disable

echo Disabling File History maintenance...
schtasks /Change /TN "\Microsoft\Windows\FileHistory\File History (maintenance mode)" /Disable

echo.
echo Backup scheduling is disabled. Existing backups were left untouched.
echo If a backup is currently in progress, stop it from Backup and Restore before
echo shutting down or disconnecting the backup drive.
pause
