#requires -Version 5.1
<#
.SYNOPSIS
    Smoke-test the packaged Degeneric runtime built by build.ps1.

.DESCRIPTION
    Starts the bundled Python API and the bundled Node web server from the staged
    folder, then checks:

      - the API answers /health,
      - the four web pages and their static assets are served,
      - /api reaches the API through the Next server's baked rewrite,
      - a URL capture completes with desktop and mobile screenshots and extracted
        structure,
      - the analysis and action plan endpoints answer,
      - the packaged Chromium launches, with and without the sandbox flag.

    No service outside the staged folder is started or stopped. If port 8000 is
    already in use, the API starts on another free port and the /api check reports
    what the baked rewrite target answered instead.

    Prints a JSON summary and exits non-zero if a required check fails.
#>

[CmdletBinding()]
param(
    [string]$OutputDir = "dist\windows",
    [int]$WebPort = 4320,
    [int]$ApiPort = 8000,
    [int]$FixturePort = 4321,
    [switch]$MinimalPath
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Write-Step {
    param([string]$Message)
    Write-Host ""
    Write-Host "== $Message" -ForegroundColor Cyan
}

function Fail {
    param([string]$Message, [string]$Hint)
    Write-Host ""
    Write-Host "VERIFY FAILED: $Message" -ForegroundColor Red
    if ($Hint) { Write-Host "  $Hint" -ForegroundColor Yellow }
    exit 1
}

function Get-RepoRoot {
    $dir = $PSScriptRoot
    while ($dir) {
        if ((Test-Path (Join-Path $dir "pyproject.toml")) -and
            (Test-Path (Join-Path $dir "apps\web\package.json"))) {
            return (Resolve-Path $dir).Path
        }
        $parent = Split-Path $dir -Parent
        if (-not $parent -or $parent -eq $dir) { break }
        $dir = $parent
    }
    Fail "The repository root was not found above '$PSScriptRoot'."
}

function Test-PortFree {
    param([int]$Port)
    $listener = New-Object System.Net.Sockets.TcpListener([System.Net.IPAddress]::Loopback, $Port)
    try { $listener.Start(); return $true }
    catch { return $false }
    finally { $listener.Stop() }
}

function Get-FreePort {
    param([int]$Preferred, [int]$Fallback)
    if (Test-PortFree $Preferred) { return $Preferred }
    if (Test-PortFree $Fallback) { return $Fallback }
    Fail "No free loopback port near $Preferred or $Fallback."
}

function Wait-HttpOk {
    param([string]$Url, [int]$TimeoutSeconds, [System.Diagnostics.Process]$Process = $null)
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        if ($Process -and $Process.HasExited) {
            return @{ Ok = $false; Status = 0; Reason = "process exited with code $($Process.ExitCode)" }
        }
        try {
            $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 5
            if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 400) {
                return @{ Ok = $true; Status = $response.StatusCode; Reason = "" }
            }
        }
        catch { }
        Start-Sleep -Milliseconds 500
    }
    return @{ Ok = $false; Status = 0; Reason = "timed out after $TimeoutSeconds s" }
}

function Invoke-WebRequestAllowError {
    <# Returns Status and Body even when the server answers 404 or 500. #>
    param([string]$Uri, [int]$TimeoutSeconds = 20)
    try {
        $response = Invoke-WebRequest -Uri $Uri -UseBasicParsing -TimeoutSec $TimeoutSeconds
        return @{ Status = [int]$response.StatusCode; Body = $response.Content }
    }
    catch {
        $response = $_.Exception.Response
        if (-not $response) { return @{ Status = 0; Body = "$($_.Exception.Message)" } }
        # PowerShell 5.1 keeps the error response body here. The response stream
        # is already consumed by Invoke-WebRequest and reads as empty.
        $body = $_.ErrorDetails.Message
        if (-not $body) {
            $reader = New-Object System.IO.StreamReader($response.GetResponseStream())
            $body = $reader.ReadToEnd()
        }
        return @{ Status = [int]$response.StatusCode; Body = $body }
    }
}

function Get-Json {
    param([string]$Uri, [int]$TimeoutSeconds = 60)
    return (Invoke-WebRequest -Uri $Uri -UseBasicParsing -TimeoutSec $TimeoutSeconds).Content | ConvertFrom-Json
}

function Start-CaptureJob {
    param([string]$Base, [string]$Url)
    $body = @{ url = $Url } | ConvertTo-Json -Compress
    $created = (Invoke-WebRequest -Uri "$Base/v1/ingestions" -Method Post -ContentType "application/json" `
        -Body $body -UseBasicParsing -TimeoutSec 30).Content | ConvertFrom-Json
    return $created.id
}

function Wait-CaptureJob {
    param([string]$Base, [string]$Id, [int]$TimeoutSeconds = 180)
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    $status = $null
    while ((Get-Date) -lt $deadline) {
        $status = Get-Json -Uri "$Base/v1/ingestions/$Id" -TimeoutSeconds 30
        if ($status.status -eq "completed" -or $status.status -eq "failed") { return $status }
        Start-Sleep -Seconds 1
    }
    return $status
}

function Write-Utf8File {
    param([string]$Path, [string]$Text)
    New-Item -ItemType Directory -Force -Path (Split-Path $Path -Parent) | Out-Null
    [System.IO.File]::WriteAllText($Path, $Text, (New-Object System.Text.UTF8Encoding($false)))
}

$RepoRoot = Get-RepoRoot
Set-Location $RepoRoot

$stageRoot = Join-Path $RepoRoot "$OutputDir\Degeneric"
$pythonExe = Join-Path $stageRoot "app\runtime\python\python.exe"
$nodeExe = Join-Path $stageRoot "app\runtime\node\node.exe"
$webServer = Join-Path $stageRoot "app\web\server.js"
$browserRoot = Join-Path $stageRoot "browser\playwright"

foreach ($required in @($pythonExe, $nodeExe, $webServer, $browserRoot)) {
    if (-not (Test-Path $required)) {
        Fail "Missing packaged component: $required" "Run scripts\windows\build.ps1 first."
    }
}

# -MinimalPath proves the packaged app does not use developer tools. The
# packaged executables are called by absolute path, so a system-only PATH works.
if ($MinimalPath) {
    $env:PATH = "$env:SystemRoot\system32;$env:SystemRoot"
}

$verifyRoot = Join-Path $RepoRoot "dist\verify"
Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $verifyRoot
$userData = Join-Path $verifyRoot "userdata"
$fixtureRoot = Join-Path $verifyRoot "fixture"
$logsRoot = Join-Path $verifyRoot "logs"
New-Item -ItemType Directory -Force -Path $userData, $fixtureRoot, $logsRoot | Out-Null

$apiPort = Get-FreePort -Preferred $ApiPort -Fallback 4330
$webPort = Get-FreePort -Preferred $WebPort -Fallback 4331
$fixturePort = Get-FreePort -Preferred $FixturePort -Fallback 4332
$apiPortBaked = 8000

Write-Step "Degeneric packaged runtime check"
Write-Host "  stage:   $stageRoot"
Write-Host "  api:     http://127.0.0.1:$apiPort"
Write-Host "  web:     http://127.0.0.1:$webPort"
Write-Host "  fixture: http://127.0.0.1:$fixturePort"

$failures = New-Object System.Collections.Generic.List[string]
$results = [ordered]@{}

# Record which executables this check uses. Every one is inside the staged folder.
$results["runtime"] = [ordered]@{
    node_exe                       = $nodeExe
    python_exe                     = $pythonExe
    web_server                     = $webServer
    browsers                       = $browserRoot
    playwright_browsers_path       = $browserRoot
    node_found_on_path             = [bool](Get-Command node -ErrorAction SilentlyContinue)
    python_found_on_path           = [bool](Get-Command python -ErrorAction SilentlyContinue)
    uv_found_on_path               = [bool](Get-Command uv -ErrorAction SilentlyContinue)
    bun_found_on_path              = [bool](Get-Command bun -ErrorAction SilentlyContinue)
    minimal_path                   = $MinimalPath.IsPresent
}

# A local page with measurable content, served by the bundled Python.
Write-Utf8File -Path (Join-Path $fixtureRoot "index.html") -Text @"
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Degeneric packaged runtime fixture</title>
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
  <header><h1>Packaged runtime check</h1><p>This page is captured by the bundled Chromium.</p></header>
  <main>
    <h2>Design signals</h2>
    <p>Typography, colour, layout and component measurements are read from this page.</p>
    <div class="card"><h2>Card component</h2><p>A repeated block for structure extraction.</p><button>Primary action</button></div>
    <div class="card"><h2>Second card</h2><p>Two cards give the extractor a repeated group.</p><button>Secondary action</button></div>
  </main>
</body>
</html>
"@

# A second page with deliberate, measurable design problems. It exists so the
# analysis pipeline must produce at least one finding, not just answer.
Write-Utf8File -Path (Join-Path $fixtureRoot "issues.html") -Text @"
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Degeneric packaged runtime issue fixture</title>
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

$env:PLAYWRIGHT_BROWSERS_PATH = $browserRoot
$env:APP_ENV = "production"
$env:LOG_LEVEL = "INFO"
$env:ALLOW_PRIVATE_NETWORK = "true"   # verification fixture only
$env:INGESTION_STORAGE_DIR = (Join-Path $userData "data\ingestions")
$env:CORS_ORIGINS = "http://127.0.0.1:$webPort"
# Keep a clean user data root as the working directory: no .env must be found.
$env:TEMP = (Join-Path $userData "tmp")
$env:TMP = (Join-Path $userData "tmp")
New-Item -ItemType Directory -Force -Path $env:TEMP, $env:INGESTION_STORAGE_DIR | Out-Null

$fixtureProcess = $null
$apiProcess = $null
$webProcess = $null

try {
    Write-Step "Start the local fixture page"
    $fixtureProcess = Start-Process -FilePath $pythonExe -PassThru -WindowStyle Hidden `
        -WorkingDirectory $fixtureRoot `
        -ArgumentList @("-m", "http.server", "$fixturePort", "--bind", "127.0.0.1", "--directory", $fixtureRoot) `
        -RedirectStandardOutput (Join-Path $logsRoot "fixture.log") `
        -RedirectStandardError (Join-Path $logsRoot "fixture.err")
    $fixtureReady = Wait-HttpOk -Url "http://127.0.0.1:$fixturePort/" -TimeoutSeconds 30 -Process $fixtureProcess
    if (-not $fixtureReady.Ok) { Fail "The fixture page did not start." $fixtureReady.Reason }
    Write-Host "  ok"

    Write-Step "Start the API with the bundled Python"
    $apiArgs = @(
        "-m", "uvicorn", "degeneric_api.main:app",
        "--host", "127.0.0.1", "--port", "$apiPort", "--no-access-log"
    )
    $apiProcess = Start-Process -FilePath $pythonExe -PassThru -WindowStyle Hidden `
        -WorkingDirectory $userData -ArgumentList $apiArgs `
        -RedirectStandardOutput (Join-Path $logsRoot "api.log") `
        -RedirectStandardError (Join-Path $logsRoot "api.err")
    $apiReady = Wait-HttpOk -Url "http://127.0.0.1:$apiPort/health" -TimeoutSeconds 60 -Process $apiProcess
    if (-not $apiReady.Ok) {
        Fail "The bundled API did not answer /health." "$($apiReady.Reason). See $logsRoot\api.err"
    }
    $health = (Invoke-WebRequest -Uri "http://127.0.0.1:$apiPort/health" -UseBasicParsing).Content
    Write-Host "  health: $health"
    $results["api_health"] = $health
    if ($health -notmatch '"status"\s*:\s*"ok"') { $failures.Add("api_health") }

    Write-Step "Start the web server with the bundled Node.js"
    $env:PORT = "$webPort"
    $env:HOSTNAME = "127.0.0.1"
    $env:NODE_ENV = "production"
    $webProcess = Start-Process -FilePath $nodeExe -PassThru -WindowStyle Hidden `
        -WorkingDirectory (Join-Path $stageRoot "app\web") `
        -ArgumentList @($webServer) `
        -RedirectStandardOutput (Join-Path $logsRoot "web.log") `
        -RedirectStandardError (Join-Path $logsRoot "web.err")
    $webReady = Wait-HttpOk -Url "http://127.0.0.1:$webPort/" -TimeoutSeconds 60 -Process $webProcess
    if (-not $webReady.Ok) {
        Fail "The standalone Next server did not answer." "$($webReady.Reason). See $logsRoot\web.err"
    }
    Write-Host "  ok"

    Write-Step "Check pages and static assets"
    $pages = @("/", "/about", "/privacy", "/terms")
    $pageResults = [ordered]@{}
    foreach ($page in $pages) {
        try {
            $response = Invoke-WebRequest -Uri "http://127.0.0.1:$webPort$page" -UseBasicParsing -TimeoutSec 20
            $pageResults[$page] = $response.StatusCode
            if ($response.StatusCode -ne 200) { $failures.Add("page $page") }
        }
        catch {
            $pageResults[$page] = "error"
            $failures.Add("page $page")
        }
    }
    $results["pages"] = $pageResults

    $homePage = (Invoke-WebRequest -Uri "http://127.0.0.1:$webPort/" -UseBasicParsing).Content
    $assetMatches = [regex]::Matches($homePage, '/_next/static/[^"'']+\.(?:css|js)')
    $assetResults = [ordered]@{}
    foreach ($match in ($assetMatches | Select-Object -First 3)) {
        $assetPath = $match.Value
        try {
            $asset = Invoke-WebRequest -Uri "http://127.0.0.1:$webPort$assetPath" -UseBasicParsing -TimeoutSec 20
            $assetResults[$assetPath] = $asset.StatusCode
            if ($asset.StatusCode -ne 200) { $failures.Add("asset $assetPath") }
        }
        catch {
            $assetResults[$assetPath] = "error"
            $failures.Add("asset $assetPath")
        }
    }
    $results["assets"] = $assetResults
    if ($assetResults.Count -eq 0) { $failures.Add("no static asset link found in the page") }

    Write-Step "Check /api through the Next server"
    # The build bakes /api -> http://127.0.0.1:8000. Ask for a job that does not
    # exist: a JSON NOT_FOUND envelope proves the request reached FastAPI through
    # Next, while an HTML page means the rewrite did not reach the API.
    $probe = Invoke-WebRequestAllowError -Uri "http://127.0.0.1:$webPort/api/v1/ingestions/packaging-verify-missing"
    $proxyResult = @{ status = $probe.Status; reached_api = ($probe.Body -match '"NOT_FOUND"') }
    $results["api_through_web"] = $proxyResult
    if (-not $proxyResult.reached_api) {
        $failures.Add("api through web (http $($probe.Status), no API error envelope)")
    }
    else {
        Write-Host "  reached the API through the baked rewrite (http $($probe.Status))"
    }
    # Only one API can own the baked target. When the bundled API could not take
    # 8000, the capture checks below talk to it directly on $apiPort instead.
    $captureBase = "http://127.0.0.1:$apiPort/api"
    if ($apiPort -eq $apiPortBaked) {
        $captureBase = "http://127.0.0.1:$webPort/api"
        Write-Host "  capture requests go through the web origin"
    }
    else {
        Write-Host "  note: the API is on $apiPort because 8000 is in use; captures use the API directly" -ForegroundColor Yellow
    }

    Write-Step "URL capture, screenshots and extraction"
    $fixtureUrl = "http://127.0.0.1:$fixturePort/"
    $jobId = Start-CaptureJob -Base $captureBase -Url $fixtureUrl
    Write-Host "  job: $jobId"
    $status = Wait-CaptureJob -Base $captureBase -Id $jobId
    if ($status.status -ne "completed") {
        $failures.Add("capture job ended as '$($status.status)'")
        $results["capture"] = @{ id = $jobId; status = $status.status; error = "$($status.error)" }
        Write-Host "  capture did not complete: $($status.status) $($status.error)" -ForegroundColor Yellow
    }
    else {
        $result = Get-Json -Uri "$captureBase/v1/ingestions/$jobId/result"
        $captureNames = @($result.captures.PSObject.Properties.Name)
        $headings = @($result.structure.desktop.headings).Count
        $captureInfo = [ordered]@{
            id             = $jobId
            status         = $result.status
            engine         = $result.rendering.engine
            engine_version = $result.rendering.engine_version
            viewports      = $captureNames
            widths         = ($captureNames | ForEach-Object { $result.captures.$_.image_width })
            heights        = ($captureNames | ForEach-Object { $result.captures.$_.image_height })
            desktop_headings = $headings
            truncated      = ($captureNames | ForEach-Object { $result.captures.$_.truncated })
        }
        $results["capture"] = $captureInfo
        Write-Host "  engine: $($result.rendering.engine) $($result.rendering.engine_version)"
        Write-Host "  viewports: $($captureNames -join ', ')"

        if ($captureNames -notcontains "desktop") { $failures.Add("missing desktop capture") }
        if ($captureNames -notcontains "mobile") { $failures.Add("missing mobile capture") }
        if ($headings -lt 1) { $failures.Add("no headings extracted") }

        foreach ($name in $captureNames) {
            $shotUrl = $result.captures.$name.screenshot_url
            if (-not $shotUrl) { $failures.Add("no screenshot URL for $name"); continue }
            $shot = Invoke-WebRequest -Uri "http://127.0.0.1:$apiPort$shotUrl" -UseBasicParsing -TimeoutSec 60
            if ($shot.RawContentLength -lt 2000) { $failures.Add("screenshot $name is too small") }
            Write-Host "  screenshot ${name}: $($shot.RawContentLength) bytes"
        }

        try {
            $analysis = Get-Json -Uri "$captureBase/v1/ingestions/$jobId/analysis" -TimeoutSeconds 90
            $plan = Get-Json -Uri "$captureBase/v1/ingestions/$jobId/action-plan" -TimeoutSeconds 90
            $findingCount = @($analysis.findings).Count
            $taskCount = @($plan.tasks).Count
            $results["analysis"] = @{ status = $analysis.status; findings = $findingCount; tasks = $taskCount }
            Write-Host "  analysis status $($analysis.status), findings $findingCount, action plan tasks $taskCount"
            # This page is deliberately clean. Zero findings is valid here; the
            # pipeline only has to answer. The issues page below must find some.
            if ($analysis.status -ne "completed") { $failures.Add("analysis did not complete") }
        }
        catch {
            $failures.Add("analysis or action plan failed: $($_.Exception.Message)")
        }
    }

    Write-Step "Analysis on a page with design issues"
    $issuesId = Start-CaptureJob -Base $captureBase -Url "http://127.0.0.1:$fixturePort/issues.html"
    Write-Host "  job: $issuesId"
    $issuesStatus = Wait-CaptureJob -Base $captureBase -Id $issuesId
    if ($issuesStatus.status -ne "completed") {
        $failures.Add("issues capture ended as '$($issuesStatus.status)'")
        $results["analysis_with_issues"] = @{ id = $issuesId; status = $issuesStatus.status; error = "$($issuesStatus.error)" }
    }
    else {
        try {
            $issuesAnalysis = Get-Json -Uri "$captureBase/v1/ingestions/$issuesId/analysis" -TimeoutSeconds 90
            $issuesPlan = Get-Json -Uri "$captureBase/v1/ingestions/$issuesId/action-plan" -TimeoutSeconds 90
            $issuesFindingCount = @($issuesAnalysis.findings).Count
            $issuesTaskCount = @($issuesPlan.tasks).Count
            $results["analysis_with_issues"] = @{
                id = $issuesId; status = $issuesAnalysis.status;
                findings = $issuesFindingCount; tasks = $issuesTaskCount;
                sample = @($issuesAnalysis.findings | Select-Object -First 3 | ForEach-Object { $_.title })
            }
            Write-Host "  analysis status $($issuesAnalysis.status), findings $issuesFindingCount, tasks $issuesTaskCount"
            if ($issuesAnalysis.status -ne "completed") { $failures.Add("analysis of the issues page did not complete") }
            if ($issuesFindingCount -lt 1) { $failures.Add("no findings on a page with deliberate design issues") }
        }
        catch {
            $failures.Add("issues analysis failed: $($_.Exception.Message)")
        }
    }

    Write-Step "Packaged Chromium launch and sandbox check"
    $browserCheck = (& $pythonExe (Join-Path $RepoRoot "scripts\windows\check-browser.py") 2>&1) -join "`n"
    try {
        $parsed = $browserCheck | ConvertFrom-Json
        $results["browser"] = $parsed
        Write-Host "  default launch: ok=$($parsed.default_launch.ok) version=$($parsed.default_launch.version)"
        Write-Host "  sandbox launch: ok=$($parsed.sandbox_launch.ok) error=$($parsed.sandbox_launch.error)"
        if (-not $parsed.default_launch.ok) { $failures.Add("packaged Chromium did not launch") }
        if (-not $parsed.headless_shell_executable_exists) { $failures.Add("the headless shell executable is missing") }
        if (-not $parsed.executable_inside_bundle) { $failures.Add("Chromium is configured outside the bundle: $($parsed.configured_executable_path)") }
        Write-Host "  headless shell: $($parsed.headless_shell_executables -join ', ')"
        Write-Host "  full browser present: $($parsed.full_browser_present)"
    }
    catch {
        $results["browser"] = @{ raw = $browserCheck }
        $failures.Add("the browser check did not return JSON")
    }
}
finally {
    ## Stop only the processes this script started.
    foreach ($process in @($webProcess, $apiProcess, $fixtureProcess)) {
        if ($process -and -not $process.HasExited) {
            Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
        }
    }
}

Write-Step "Verify summary"
Write-Host ($results | ConvertTo-Json -Depth 6)
Write-Host ""
if ($failures.Count -gt 0) {
    Write-Host "FAILED checks:" -ForegroundColor Red
    foreach ($item in $failures) { Write-Host "  - $item" -ForegroundColor Red }
    exit 1
}
Write-Host "All packaged runtime checks passed." -ForegroundColor Green
