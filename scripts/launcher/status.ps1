#requires -Version 5.1
<#
.SYNOPSIS
    Show whether the local Degeneric frontend and backend are running.

.DESCRIPTION
    Run from PowerShell in the repository root:

        powershell -NoProfile -ExecutionPolicy Bypass -File scripts\launcher\status.ps1

    Checks the recorded launcher processes, the backend health endpoint, the
    frontend page, API connectivity through the frontend, and the Playwright
    Chromium installation. Exits 0 only when the launcher is running and every
    check passes.
#>

[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

. (Join-Path $PSScriptRoot "common.ps1")

$RepoRoot = Get-DegenericRepoRoot
Set-Location $RepoRoot
$paths = Get-LauncherPaths -RepoRoot $RepoRoot
$state = Read-LauncherState -Path $paths.State

$apiOwned = $false
$webOwned = $false
$apiPort = 8000
$webPort = 3000
$startedAt = ""

if ($state) {
    $apiOwned = Test-OwnedProcess -Record $state.api -Kind "api"
    $webOwned = Test-OwnedProcess -Record $state.web -Kind "web"
    $apiPort = [int]$state.api_port
    $webPort = [int]$state.web_port
    try { $startedAt = [string]$state.started_at } catch { $startedAt = "" }
}

$running = ($apiOwned -and $webOwned)
$allOk = $running

Write-Step "Degeneric local status"
if ($running) {
    Write-Host "  Launcher: running (started $startedAt)"
    Write-Host "  Backend process: running (PID $($state.api.pid))"
    Write-Host "  Web process: running (PID $($state.web.pid))"
}
else {
    Write-Host "  Launcher: stopped"
    if ($apiOwned) { Write-Host "  Backend process: running but the web app is not recorded" -ForegroundColor Yellow }
    if ($webOwned) { Write-Host "  Web process: running but the backend is not recorded" -ForegroundColor Yellow }
}

if ($running) {
    $apiBase = "http://127.0.0.1:$apiPort"
    $webBase = "http://127.0.0.1:$webPort"

    $health = Invoke-WebResult -Uri "$apiBase/health" -TimeoutSeconds 5
    if ($health.Status -eq 200 -and $health.Body -match '"status"\s*:\s*"ok"') {
        Write-Host "  Backend health: ok ($apiBase/health)" -ForegroundColor Green
    }
    else {
        Write-Host "  Backend health: FAILED (status $($health.Status) $($health.Error))" -ForegroundColor Red
        $allOk = $false
    }

    $frontend = Invoke-WebResult -Uri "$webBase/" -TimeoutSeconds 10
    if ($frontend.Status -ge 200 -and $frontend.Status -lt 400) {
        Write-Host "  Frontend readiness: ok ($webBase/)" -ForegroundColor Green
    }
    else {
        Write-Host "  Frontend readiness: FAILED (status $($frontend.Status) $($frontend.Error))" -ForegroundColor Red
        $allOk = $false
    }

    $proxy = Invoke-WebResult -Uri "$webBase/api/v1/ingestions/launcher-status-probe" -TimeoutSeconds 10
    if ($proxy.Status -eq 404 -and $proxy.Body -match 'NOT_FOUND') {
        Write-Host "  API connectivity through frontend: ok" -ForegroundColor Green
    }
    else {
        Write-Host "  API connectivity through frontend: FAILED (status $($proxy.Status))" -ForegroundColor Red
        $allOk = $false
    }
}
else {
    Write-Host "  Backend health: not checked (launcher is stopped)"
    Write-Host "  Frontend readiness: not checked (launcher is stopped)"
    Write-Host "  API connectivity through frontend: not checked (launcher is stopped)"
}

$browserResult = Test-BrowserInstall -PythonExe (Join-Path $RepoRoot ".venv\Scripts\python.exe") -ScriptPath (Join-Path $PSScriptRoot "check_browser.py")
if ($browserResult.Ok) {
    Write-Host "  Playwright Chromium: ready ($($browserResult.Version))" -ForegroundColor Green
}
else {
    Write-Host "  Playwright Chromium: not ready ($($browserResult.Error))" -ForegroundColor Yellow
    $allOk = $false
}

if ($running) {
    $stopScript = Join-Path $RepoRoot "scripts\launcher\stop.ps1"
    Write-Host ""
    Write-Host "  Logs: $($paths.Dir)"
    Write-Host "  Stop: powershell -NoProfile -ExecutionPolicy Bypass -File `"$stopScript`""
}

if ($allOk) { exit 0 }
exit 1
