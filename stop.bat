@echo off
setlocal enabledelayedexpansion
title Stopping Station QC Server
cd /d "%~dp0"

echo ========================================================
echo              STOPPING STATION QC SERVER
echo ========================================================

set "TARGET_PORT=5001"
if exist ".env" (
    for /f "usebackq eol=# tokens=1,* delims==" %%A in (".env") do (
        if /i "%%~A"=="PORT" if not "%%~B"=="" (
            for /f "tokens=* delims= " %%P in ("%%~B") do set "TARGET_PORT=%%~P"
        )
    )
)

:: 1. Kill processes owning TARGET_PORT via Get-NetTCPConnection and any python/pythonw running this workspace's server
powershell -NoProfile -ExecutionPolicy Bypass -Command "$proj = (Get-Location).Path.TrimEnd('\'); $targetPids = New-Object System.Collections.Generic.HashSet[int]; try { Get-NetTCPConnection -LocalPort %TARGET_PORT% -ErrorAction SilentlyContinue | Where-Object { $_.OwningProcess -gt 4 -and $_.State -ne 'TimeWait' } | ForEach-Object { [void]$targetPids.Add([int]$_.OwningProcess) } } catch {}; try { Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { ($_.Name -eq 'python.exe' -or $_.Name -eq 'pythonw.exe') -and $_.CommandLine -and $_.CommandLine.IndexOf($proj, [StringComparison]::OrdinalIgnoreCase) -ge 0 -and $_.CommandLine -match 'run\.py|app\.py' } | ForEach-Object { [void]$targetPids.Add([int]$_.ProcessId) } } catch {}; foreach ($p in $targetPids) { Write-Host ('Stopping Station QC process PID ' + $p + '...'); & taskkill /F /T /PID $p 2>$null | Out-Null }"

:: 2. Fallback: kill any LISTENING PID reported by netstat on TARGET_PORT
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":%TARGET_PORT% " ^| findstr "LISTENING"') do (
    if not "%%a"=="0" taskkill /F /T /PID %%a >nul 2>&1
)

:: 3. Also close any console window titled Station QC Waitress Server
taskkill /F /FI "WINDOWTITLE eq Station QC Waitress Server*" /T >nul 2>&1

ping 127.0.0.1 -n 2 >nul

:: 4. Verify server is actually down; retry once if still responding
curl.exe -s -m 2 http://127.0.0.1:%TARGET_PORT%/health >nul 2>&1
if %ERRORLEVEL% equ 0 (
    echo [WARNING] Server on port %TARGET_PORT% is still responding. Retrying...
    powershell -NoProfile -ExecutionPolicy Bypass -Command "$proj = (Get-Location).Path.TrimEnd('\'); $targetPids = New-Object System.Collections.Generic.HashSet[int]; try { Get-NetTCPConnection -LocalPort %TARGET_PORT% -ErrorAction SilentlyContinue | Where-Object { $_.OwningProcess -gt 4 -and $_.State -ne 'TimeWait' } | ForEach-Object { [void]$targetPids.Add([int]$_.OwningProcess) } } catch {}; try { Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { ($_.Name -eq 'python.exe' -or $_.Name -eq 'pythonw.exe') -and $_.CommandLine -and $_.CommandLine.IndexOf($proj, [StringComparison]::OrdinalIgnoreCase) -ge 0 -and $_.CommandLine -match 'run\.py|app\.py' } | ForEach-Object { [void]$targetPids.Add([int]$_.ProcessId) } } catch {}; foreach ($p in $targetPids) { & taskkill /F /T /PID $p 2>$null | Out-Null }"
    ping 127.0.0.1 -n 2 >nul
)

curl.exe -s -m 2 http://127.0.0.1:%TARGET_PORT%/health >nul 2>&1
if %ERRORLEVEL% equ 0 (
    echo [ERROR] Could not stop Station QC server on port %TARGET_PORT%.
    echo Please close any running python/pythonw process manually or run as Administrator.
    exit /b 1
)

echo.
echo Station QC server has been stopped.
ping 127.0.0.1 -n 2 >nul
