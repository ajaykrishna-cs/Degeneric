#requires -Version 5.1
<#
.SYNOPSIS
    Verify the running local Degeneric launcher and all four analysis modes.

.DESCRIPTION
    Run from PowerShell in the repository root while Degeneric is running:

        powershell -NoProfile -ExecutionPolicy Bypass -File scripts\launcher\verify.ps1

    Checks the backend health endpoint, frontend readiness, API connectivity
    through the frontend and the Playwright Chromium installation. Then runs
    screenshot and ZIP analysis through the running frontend origin, and URL
    capture and multi-page analysis against a temporary local fixture site and
    a temporary API process (ALLOW_PRIVATE_NETWORK=true for the fixture only).
    The temporary processes are stopped before the script exits.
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

Write-Step "Degeneric local verification"

if (-not $state) {
    Fail "Degeneric is not running." "Start it with scripts\launcher\start.ps1, then run verify.ps1 again."
}
$apiOwned = Test-OwnedProcess -Record $state.api -Kind "api"
$webOwned = Test-OwnedProcess -Record $state.web -Kind "web"
if (-not ($apiOwned -and $webOwned)) {
    Fail "The recorded Degeneric processes are not running." "Start it with scripts\launcher\start.ps1, then run verify.ps1 again."
}

$apiPort = [int]$state.api_port
$webPort = [int]$state.web_port
$apiBase = "http://127.0.0.1:$apiPort"
$webBase = "http://127.0.0.1:$webPort"
$venvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$failures = @()

# ---------------------------------------------------------------- readiness checks

Write-Step "Launcher checks"

$health = Invoke-WebResult -Uri "$apiBase/health" -TimeoutSeconds 5
if ($health.Status -eq 200 -and $health.Body -match '"status"\s*:\s*"ok"') {
    Write-Host "  PASS backend health: $apiBase/health" -ForegroundColor Green
}
else {
    Write-Host "  FAIL backend health: status $($health.Status) $($health.Error)" -ForegroundColor Red
    $failures += "backend health"
}

$frontend = Invoke-WebResult -Uri "$webBase/" -TimeoutSeconds 10
if ($frontend.Status -ge 200 -and $frontend.Status -lt 400) {
    Write-Host "  PASS frontend readiness: $webBase/" -ForegroundColor Green
}
else {
    Write-Host "  FAIL frontend readiness: status $($frontend.Status) $($frontend.Error)" -ForegroundColor Red
    $failures += "frontend readiness"
}

$proxy = Invoke-WebResult -Uri "$webBase/api/v1/ingestions/launcher-verify-probe" -TimeoutSeconds 10
if ($proxy.Status -eq 404 -and $proxy.Body -match 'NOT_FOUND') {
    Write-Host "  PASS API connectivity through frontend" -ForegroundColor Green
}
else {
    Write-Host "  FAIL API connectivity through frontend: status $($proxy.Status)" -ForegroundColor Red
    $failures += "API connectivity"
}

$browser = Test-BrowserInstall -PythonExe $venvPython -ScriptPath (Join-Path $PSScriptRoot "check_browser.py")
if ($browser.Ok) {
    Write-Host "  PASS browser installation: Chromium $($browser.Version)" -ForegroundColor Green
}
else {
    Write-Host "  FAIL browser installation: $($browser.Error)" -ForegroundColor Red
    $failures += "browser installation"
}

if ($failures.Count -gt 0) {
    Fail "Launcher checks failed: $($failures -join ', ')." "Fix these checks before testing the analysis modes."
}

# ---------------------------------------------------------------- fixtures

$verifyDir = Join-Path $paths.Dir "verify"
Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $verifyDir
New-Item -ItemType Directory -Force -Path $verifyDir | Out-Null
$storageDir = Join-Path $verifyDir "storage"

Write-Utf8File -Path (Join-Path $verifyDir "index.html") -Text @"
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Degeneric launcher fixture</title>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <style>
    body { margin: 0; font-family: Georgia, serif; background: #f4f1ec; color: #1d1d1f; }
    header { padding: 64px 32px; background: #14213d; color: #f4f1ec; }
    h1 { font-size: 48px; margin: 0 0 12px; }
    main { max-width: 880px; margin: 0 auto; padding: 48px 32px; }
    h2 { font-size: 28px; color: #14213d; }
    p { font-size: 18px; line-height: 1.6; }
    .card { border: 1px solid #c9c2b6; padding: 24px; border-radius: 12px; margin-top: 24px; }
    button { background: #e76f51; color: #fff; border: 0; padding: 12px 20px; font-size: 16px; }
    @media (max-width: 600px) { h1 { font-size: 32px; } header { padding: 40px 20px; } }
  </style>
</head>
<body>
  <header><h1>Launcher fixture</h1><p>This page is captured by Playwright Chromium.</p></header>
  <main>
    <h2>Design signals</h2>
    <p>Typography, colour, layout and component measurements are read from this page.</p>
    <div class="card"><h2>Card component</h2><p>A repeated block for structure extraction.</p><button>Primary action</button></div>
    <div class="card"><h2>Second card</h2><p>Two cards give the extractor a repeated group.</p><button>Secondary action</button></div>
  </main>
</body>
</html>
"@

Write-Utf8File -Path (Join-Path $verifyDir "issues.html") -Text @"
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Degeneric launcher issue fixture</title>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <style>
    body { margin: 0; font-family: Arial, Helvetica, sans-serif; font-size: 12px; line-height: 1.1; color: #9a9a9a; background: #fafafa; }
    .banner { background: #ececec; padding: 8px; }
    .page { width: 1200px; padding: 10px; }
    h2 { font-size: 34px; margin: 0; }
    h3 { font-size: 32px; margin: 0; }
    p { font-size: 12px; line-height: 1.1; }
  </style>
</head>
<body>
  <div class="banner">Utility banner with no navigation landmark and no main landmark</div>
  <div class="page">
    <h2>Deliberate design problems</h2>
    <h3>Sub heading with a close size</h3>
    <p>This paragraph is small and wide. It is repeated to be long enough to count as a long line of text, so the typography rules have a clear measurement to report instead of a borderline case. It says the same thing many times: the body copy is set at twelve pixels, the line height is tight, the page is fixed at twelve hundred pixels wide, and no first-level heading exists on this page. The paragraph continues so that the measured line length and paragraph length pass the rule thresholds. It must not be a near miss. It says again that the body copy is set at twelve pixels, the line height is tight, the page is fixed at twelve hundred pixels wide, and no first-level heading exists on this page.</p>
    <p>Second paragraph, also small and wide, so the repeated measurement is stable. It says the same thing many times: the body copy is set at twelve pixels, the line height is tight, the page is fixed at twelve hundred pixels wide, and no first-level heading exists on this page.</p>
  </div>
</body>
</html>
"@

# ---------------------------------------------------------------- temporary services

$fixtureProcess = $null
$tempApiProcess = $null
$tempApiRecord = $null
$verifyExit = 1

try {
    $fixturePort = Get-FreePort
    $tempApiPort = Get-FreePort -Preferred 0
    while ($tempApiPort -eq $fixturePort) { $tempApiPort = Get-FreePort }

    Write-Step "Start local fixture site"
    $fixtureProcess = Start-Process -FilePath $venvPython `
        -ArgumentList @("-m", "http.server", "$fixturePort", "--bind", "127.0.0.1", "--directory", $verifyDir) `
        -WorkingDirectory $verifyDir -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $verifyDir "fixture.out.log") `
        -RedirectStandardError (Join-Path $verifyDir "fixture.err.log")
    $fixtureReady = Wait-ForHttp -Uri "http://127.0.0.1:$fixturePort/index.html" -TimeoutSeconds 20 -Process $fixtureProcess
    if (-not $fixtureReady.Ok) {
        throw "The local fixture site did not start ($($fixtureReady.Error))."
    }
    Write-Host "  fixture: http://127.0.0.1:$fixturePort/"

    Write-Step "Start temporary API for local fixture capture"
    $previousAllowPrivate = $env:ALLOW_PRIVATE_NETWORK
    $previousStorage = $env:INGESTION_STORAGE_DIR
    $env:ALLOW_PRIVATE_NETWORK = "true"
    $env:INGESTION_STORAGE_DIR = $storageDir
    try {
        $tempApiProcess = Start-Process -FilePath $venvPython `
            -ArgumentList @("-m", "uvicorn", "degeneric_api.main:app", "--host", "127.0.0.1", "--port", "$tempApiPort") `
            -WorkingDirectory $RepoRoot -WindowStyle Hidden -PassThru `
            -RedirectStandardOutput (Join-Path $verifyDir "api.out.log") `
            -RedirectStandardError (Join-Path $verifyDir "api.err.log")
    }
    finally {
        if ($null -eq $previousAllowPrivate) { Remove-Item Env:\ALLOW_PRIVATE_NETWORK -ErrorAction SilentlyContinue }
        else { $env:ALLOW_PRIVATE_NETWORK = $previousAllowPrivate }
        if ($null -eq $previousStorage) { Remove-Item Env:\INGESTION_STORAGE_DIR -ErrorAction SilentlyContinue }
        else { $env:INGESTION_STORAGE_DIR = $previousStorage }
    }
    $tempApiRecord = [pscustomobject]@{
        pid = $tempApiProcess.Id
        start_ticks = (Get-ProcessStartTicks -Process $tempApiProcess)
        executable = $venvPython
    }
    $tempApiReady = Wait-ForHttp -Uri "http://127.0.0.1:$tempApiPort/health" -TimeoutSeconds 60 -Process $tempApiProcess `
        -Accept { param($r) return ($r.Status -eq 200 -and $r.Body -match '"status"\s*:\s*"ok"') }
    if (-not $tempApiReady.Ok) {
        throw "The temporary API did not become healthy ($($tempApiReady.Error))."
    }
    Write-Host "  temporary API: http://127.0.0.1:$tempApiPort"

    Write-Step "Run analysis mode checks"
    $featureScript = Join-Path $PSScriptRoot "verify_features.py"
    & $venvPython $featureScript `
        --app-base $webBase `
        --local-api "http://127.0.0.1:$tempApiPort" `
        --fixture-a "http://127.0.0.1:$fixturePort/index.html" `
        --fixture-b "http://127.0.0.1:$fixturePort/issues.html" `
        --work-dir $verifyDir
    $verifyExit = $LASTEXITCODE
    if ($verifyExit -ne 0) {
        Write-LogTail -Path (Join-Path $verifyDir "api.err.log")
        Write-LogTail -Path (Join-Path $verifyDir "api.out.log")
    }
}
catch {
    Write-Host ""
    Write-Host "VERIFY FAILED: $($_.Exception.Message)" -ForegroundColor Red
    Write-LogTail -Path (Join-Path $verifyDir "api.err.log")
    Write-LogTail -Path (Join-Path $verifyDir "fixture.err.log")
    $verifyExit = 1
}
finally {
    if ($tempApiRecord -and (Test-OwnedProcess -Record $tempApiRecord -Kind "api")) {
        [void](Stop-OwnedProcessTree -Record $tempApiRecord -Kind "api")
    }
    if ($fixtureProcess -and -not $fixtureProcess.HasExited) {
        try { & taskkill.exe /PID $fixtureProcess.Id /T /F 2>&1 | Out-Null } catch { }
    }
}

Write-Step "Verification summary"
if ($verifyExit -eq 0) {
    Write-Host "All launcher checks and all four analysis modes passed." -ForegroundColor Green
    exit 0
}
Write-Host "Verification failed. Logs are in $verifyDir" -ForegroundColor Red
exit 1
