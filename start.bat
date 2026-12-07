@echo off
setlocal enabledelayedexpansion
title Station QC Launcher
cd /d "%~dp0"

echo ========================================================
echo                STATION QC APPLICATION
echo ========================================================

:: 0. Apply app logo to any Desktop shortcut pointing to start.bat (or create one if missing)
powershell -NoProfile -ExecutionPolicy Bypass -Command "$proj = (Get-Location).Path.TrimEnd('\'); $bat = Join-Path $proj 'start.bat'; $icon = Join-Path $proj 'static\stationary_kavach_logo.ico'; if (Test-Path $icon) { $wantIcon = $icon + ',0'; $wsh = New-Object -ComObject WScript.Shell; $userDesk = [Environment]::GetFolderPath('Desktop'); $dirs = @($userDesk, [Environment]::GetFolderPath('CommonDesktopDirectory'), (Join-Path $env:USERPROFILE 'Desktop')) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -Unique; $found = $false; $updated = $false; foreach ($d in $dirs) { Get-ChildItem -LiteralPath $d -Filter '*.lnk' -ErrorAction SilentlyContinue | ForEach-Object { try { $sc = $wsh.CreateShortcut($_.FullName); if ($sc.TargetPath -and ($sc.TargetPath.TrimEnd('\') -ieq $bat)) { $found = $true; if ($sc.IconLocation -ine $wantIcon) { $sc.IconLocation = $wantIcon; if (-not $sc.WorkingDirectory) { $sc.WorkingDirectory = $proj }; $sc.Save(); $updated = $true } } } catch {} } }; if (-not $found -and $userDesk -and (Test-Path $userDesk)) { $defaultLnk = Join-Path $userDesk 'Station QC.lnk'; if (-not (Test-Path $defaultLnk)) { try { $sc = $wsh.CreateShortcut($defaultLnk); $sc.TargetPath = $bat; $sc.WorkingDirectory = $proj; $sc.Description = 'Launch Station QC Python Application'; $sc.IconLocation = $wantIcon; $sc.Save(); $updated = $true } catch {} } }; if ($updated) { try { & (Join-Path $env:SystemRoot 'System32\ie4uinit.exe') -show 2>$null } catch {} } }" >nul 2>&1

:: 1. Check if server is already running
curl.exe -s -m 2 http://localhost:5001/health >nul 2>&1
if %ERRORLEVEL% equ 0 (
    echo.
    echo Station QC server is ALREADY running on http://localhost:5001/
    echo Opening login page in your browser...
    start http://localhost:5001/login.html
    ping 127.0.0.1 -n 3 >nul
    exit /b 0
)

:: 2. Check if virtual environment exists; if not, create it cleanly
if exist "%~dp0venv\Scripts\python.exe" goto START_SERVER

echo.
echo [*] Virtual environment not found. Initializing now...
echo.

python --version >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Python is not installed or not in system PATH!
    echo Please install Python 3.10+ from python.org and check Add python.exe to PATH.
    pause
    exit /b 1
)

echo [*] Creating virtual environment in .\venv ...
python -m venv "%~dp0venv"
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Failed to create virtual environment.
    pause
    exit /b 1
)

echo [*] Installing dependencies from requirements.txt ...
"%~dp0venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
"%~dp0venv\Scripts\python.exe" -m pip install -r "%~dp0requirements.txt"
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Failed to install dependencies.
    pause
    exit /b 1
)

if not exist "%~dp0.env" (
    if exist "%~dp0.env.example" copy "%~dp0.env.example" "%~dp0.env" >nul
)

echo [OK] Virtual environment successfully configured!
echo.

:START_SERVER
echo Starting Station QC Waitress Server on port 5001...
start "Station QC Waitress Server" cmd /c ""%~dp0venv\Scripts\python.exe" run.py || pause"

echo Waiting for server to initialize on http://localhost:5001/ ...
set /a attempts=0

:WAIT_LOOP
set /a attempts+=1
ping 127.0.0.1 -n 2 >nul

curl.exe -s -m 2 http://localhost:5001/health >nul 2>&1
if !ERRORLEVEL! equ 0 (
    echo.
    echo Server is ready! Connected in !attempts! seconds.
    echo Opening login page at: http://localhost:5001/login.html
    start http://localhost:5001/login.html
    ping 127.0.0.1 -n 3 >nul
    exit /b 0
)

if !attempts! lss 15 (
    <nul set /p=.
    goto WAIT_LOOP
)

echo.
echo [WARNING] Server took longer than 15 seconds to respond.
echo Please check the Station QC Waitress Server window for details.
echo Opening browser at login page anyway...
start http://localhost:5001/login.html
pause
