#requires -Version 5.1
<#
.SYNOPSIS
    Start the local Degeneric FastAPI backend and Next.js frontend.

.DESCRIPTION
    Run from PowerShell in the repository root:

        powershell -NoProfile -ExecutionPolicy Bypass -File scripts\launcher\start.ps1

    Starts the API with the project .venv Python and the web app with Bun,
    writes logs to logs\launcher, waits for the backend health endpoint and
    frontend readiness, checks /api connectivity, then opens the default
    browser. Use -NoBrowser to skip opening the browser.

    Processes are recorded in logs\launcher\state.json so stop.ps1 only stops
    processes started by this launcher.
#>

[CmdletBinding()]
param(
    [switch]$NoBrowser
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

. (Join-Path $PSScriptRoot "common.ps1")

$RepoRoot = Get-DegenericRepoRoot
Set-Location $RepoRoot
$paths = Get-LauncherPaths -RepoRoot $RepoRoot
$statePath = $paths.State
$apiProcess = $null
$webProcess = $null
$apiRecord = $null
$webRecord = $null

# ---------------------------------------------------------------- existing run

$state = Read-LauncherState -Path $statePath
if ($state) {
    $apiOwned = Test-OwnedProcess -Record $state.api -Kind "api"
    $webOwned = Test-OwnedProcess -Record $state.web -Kind "web"
    if ($apiOwned -and $webOwned) {
        $existingWebPort = [int]$state.web_port
        $existingApiPort = [int]$state.api_port
        Write-Host "Degeneric is already running." -ForegroundColor Green
        Write-Host "  App:  http://127.0.0.1:$existingWebPort/"
        Write-Host "  API:  http://127.0.0.1:$existingApiPort/health"
        Write-Host "  Logs: $($paths.Dir)"
        if (-not $NoBrowser) {
            try { Start-Process "http://127.0.0.1:$existingWebPort/" } catch { }
        }
        exit 0
    }
    if ($apiOwned -or $webOwned) {
        Write-Host "Cleaning up a partial previous run..." -ForegroundColor Yellow
        if ($apiOwned) { [void](Stop-OwnedProcessTree -Record $state.api -Kind "api") }
        if ($webOwned) { [void](Stop-OwnedProcessTree -Record $state.web -Kind "web") }
    }
    Remove-Item -LiteralPath $statePath -Force -ErrorAction SilentlyContinue
}

# ---------------------------------------------------------------- settings

$webPort = 3000
$apiPort = 8000
$dotenvPath = Join-Path $RepoRoot ".env"
$dotenv = Read-DotEnv -Path $dotenvPath
if ($dotenv.ContainsKey("API_PORT")) {
    $parsedPort = 0
    if (-not [int]::TryParse([string]$dotenv["API_PORT"], [ref]$parsedPort) -or
        $parsedPort -lt 1 -or $parsedPort -gt 65535) {
        Fail "API_PORT in .env is not a valid port." "Set API_PORT to a number between 1 and 65535, or remove it to use 8000."
    }
    $apiPort = $parsedPort
}
$apiBase = "http://127.0.0.1:$apiPort"
$webBase = "http://127.0.0.1:$webPort"

# ---------------------------------------------------------------- prerequisites

Write-Step "Check local files"
$venvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $venvPython)) {
    Fail "Python dependencies are not installed." "Run scripts\launcher\install.ps1 first."
}
$bun = Find-Tool -Name "bun" -Candidates @((Join-Path $env:USERPROFILE ".bun\bin\bun.exe"))
if (-not $bun) {
    Fail "Bun was not found." "Run scripts\launcher\install.ps1 first, or open a new PowerShell window."
}
if (-not (Test-Path -LiteralPath (Join-Path $RepoRoot "apps\web\node_modules\next\package.json"))) {
    Fail "Web dependencies are not installed." "Run scripts\launcher\install.ps1 first."
}
if (-not (Test-Path -LiteralPath $dotenvPath)) {
    Write-Host "  note: .env is missing; defaults will be used. Run install.ps1 to create it from .env.example." -ForegroundColor Yellow
}
Write-Host "  ok: Python environment, web dependencies and Bun are available"

# ---------------------------------------------------------------- browser check

$browserResult = Test-BrowserInstall -PythonExe $venvPython -ScriptPath (Join-Path $PSScriptRoot "check_browser.py")
if ($browserResult.Ok) {
    Write-Host "  ok: Playwright Chromium $($browserResult.Version) is ready"
}
else {
    Write-Host "  warning: Playwright Chromium is not ready. URL capture will fail." -ForegroundColor Yellow
    Write-Host "  Run scripts\launcher\install.ps1 to install the browser."
}

# ---------------------------------------------------------------- port checks

Write-Step "Check ports"
if (-not (Test-PortFree -Port $apiPort)) {
    $owner = Get-PortOwnerText -Port $apiPort
    $ownerText = ""
    if ($owner) { $ownerText = " ($owner)" }
    Fail "Port $apiPort is already in use$ownerText." "Stop that process, or set a different API_PORT in .env and run start.ps1 again."
}
if (-not (Test-PortFree -Port $webPort)) {
    $owner = Get-PortOwnerText -Port $webPort
    $ownerText = ""
    if ($owner) { $ownerText = " ($owner)" }
    Fail "Port $webPort is already in use$ownerText." "The web app uses port $webPort. Stop that process and run start.ps1 again."
}
Write-Host "  ok: API port $apiPort and web port $webPort are free"

# ---------------------------------------------------------------- start processes

New-Item -ItemType Directory -Force -Path $paths.Dir | Out-Null

try {
    Write-Step "Start FastAPI backend"
    $apiArgs = @(
        "-m", "uvicorn", "degeneric_api.main:app",
        "--host", "127.0.0.1", "--port", "$apiPort", "--reload"
    )
    Write-Host "  > $venvPython $($apiArgs -join ' ')"
    $apiProcess = Start-Process -FilePath $venvPython -ArgumentList $apiArgs `
        -WorkingDirectory $RepoRoot -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput $paths.ApiOut -RedirectStandardError $paths.ApiErr
    $apiRecord = [pscustomobject]@{
        pid = $apiProcess.Id
        start_ticks = (Get-ProcessStartTicks -Process $apiProcess)
        executable = $venvPython
    }

    Write-Step "Start Next.js frontend"
    $previousProxy = $env:API_PROXY_TARGET
    $previousPublicBase = $env:NEXT_PUBLIC_API_BASE_URL
    $env:API_PROXY_TARGET = $apiBase
    $env:NEXT_PUBLIC_API_BASE_URL = ""
    try {
        Write-Host "  > $bun run dev (working directory: apps\web)"
        $webProcess = Start-Process -FilePath $bun -ArgumentList @("run", "dev") `
            -WorkingDirectory (Join-Path $RepoRoot "apps\web") -WindowStyle Hidden -PassThru `
            -RedirectStandardOutput $paths.WebOut -RedirectStandardError $paths.WebErr
    }
    finally {
        if ($null -eq $previousProxy) { Remove-Item Env:\API_PROXY_TARGET -ErrorAction SilentlyContinue }
        else { $env:API_PROXY_TARGET = $previousProxy }
        if ($null -eq $previousPublicBase) { Remove-Item Env:\NEXT_PUBLIC_API_BASE_URL -ErrorAction SilentlyContinue }
        else { $env:NEXT_PUBLIC_API_BASE_URL = $previousPublicBase }
    }
    $webRecord = [pscustomobject]@{
        pid = $webProcess.Id
        start_ticks = (Get-ProcessStartTicks -Process $webProcess)
        executable = $bun
    }

    # Record the processes before waiting so an interrupted start can still be
    # stopped cleanly by stop.ps1.
    $stateObject = [pscustomobject]@{
        repo_root = $RepoRoot
        started_at = (Get-Date).ToUniversalTime().ToString("o")
        api_port = $apiPort
        web_port = $webPort
        api = $apiRecord
        web = $webRecord
    }
    Write-LauncherState -Path $statePath -State $stateObject

    Write-Step "Wait for readiness"
    Write-Host "  waiting for $apiBase/health ..."
    $apiReady = Wait-ForHttp -Uri "$apiBase/health" -TimeoutSeconds 60 -Process $apiProcess `
        -Accept { param($r) return ($r.Status -eq 200 -and $r.Body -match '"status"\s*:\s*"ok"') }
    if (-not $apiReady.Ok) {
        throw "The API did not become healthy ($($apiReady.Error))."
    }
    Write-Host "  ok: backend health" -ForegroundColor Green

    Write-Host "  waiting for $webBase/ ..."
    $webReady = Wait-ForHttp -Uri "$webBase/" -TimeoutSeconds 90 -Process $webProcess `
        -Accept { param($r) return ($r.Status -ge 200 -and $r.Status -lt 400) }
    if (-not $webReady.Ok) {
        throw "The frontend did not become ready ($($webReady.Error))."
    }
    Write-Host "  ok: frontend readiness" -ForegroundColor Green

    Write-Host "  checking /api through the frontend ..."
    $proxyReady = Wait-ForHttp -Uri "$webBase/api/v1/ingestions/launcher-startup-probe" -TimeoutSeconds 30 `
        -Accept { param($r) return ($r.Status -eq 404 -and $r.Body -match 'NOT_FOUND') }
    if (-not $proxyReady.Ok) {
        throw "The frontend could not reach the API through /api ($($proxyReady.Error))."
    }
    Write-Host "  ok: API connectivity through the web app" -ForegroundColor Green
}
catch {
    Write-Host ""
    Write-Host "START FAILED: $($_.Exception.Message)" -ForegroundColor Red
    Write-LogTail -Path $paths.ApiErr
    Write-LogTail -Path $paths.ApiOut
    Write-LogTail -Path $paths.WebErr
    Write-LogTail -Path $paths.WebOut
    if ($webRecord) { [void](Stop-OwnedProcessTree -Record $webRecord -Kind "web") }
    if ($apiRecord) { [void](Stop-OwnedProcessTree -Record $apiRecord -Kind "api") }
    Remove-Item -LiteralPath $statePath -Force -ErrorAction SilentlyContinue
    exit 1
}

# ---------------------------------------------------------------- ready

$appUrl = "$webBase/"
if (-not $NoBrowser) {
    try {
        Start-Process $appUrl
    }
    catch {
        Write-Host "  warning: could not open the default browser. Open $appUrl yourself." -ForegroundColor Yellow
    }
}

Write-Host ""
Write-Host "Degeneric is running." -ForegroundColor Green
Write-Host "  App:  $appUrl"
Write-Host "  API:  $apiBase/health"
Write-Host "  Logs: $($paths.Dir)"
$statusScript = Join-Path $RepoRoot "scripts\launcher\status.ps1"
$stopScript = Join-Path $RepoRoot "scripts\launcher\stop.ps1"
Write-Host ""
Write-Host "Check status:" -ForegroundColor Cyan
Write-Host "  powershell -NoProfile -ExecutionPolicy Bypass -File `"$statusScript`""
Write-Host "Stop Degeneric:" -ForegroundColor Cyan
Write-Host "  powershell -NoProfile -ExecutionPolicy Bypass -File `"$stopScript`""
exit 0
