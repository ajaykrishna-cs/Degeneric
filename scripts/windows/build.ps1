#requires -Version 5.1
<#
.SYNOPSIS
    Build the Degeneric distributable for Windows (stage 1: application runtime).

.DESCRIPTION
    Builds three components into one folder tree:

        web      Next.js production build, standalone output, run by bundled Node.js
        python   CPython runtime with the FastAPI application and its wheels
        browser  Playwright chromium headless shell

    Nothing is installed on the machine. Downloads are cached under dist\cache and
    reused, so a second build needs no network for the same versions.

    Run it from anywhere:

        powershell -NoProfile -ExecutionPolicy Bypass -File scripts\windows\build.ps1

    Then verify the result:

        powershell -NoProfile -ExecutionPolicy Bypass -File scripts\windows\verify.ps1

.PARAMETER Clean
    Delete the staging folders first. The download cache is kept.

.PARAMETER SkipWeb
.PARAMETER SkipPython
.PARAMETER SkipBrowser
    Rebuild only some components. Use after changing one part.

.NOTES
    Requirements: Windows 10 or later, PowerShell 5.1 or later, uv, network on the
    first build. Node.js and Python are downloaded; they are not needed on PATH.
#>

[CmdletBinding()]
param(
    [switch]$Clean,
    [switch]$SkipWeb,
    [switch]$SkipPython,
    [switch]$SkipBrowser,
    [string]$NodeVersion = "26.15.0",
    [string]$PythonVersion = "3.14",
    [string]$OutputDir = "dist\windows",
    [string]$CacheDir = "dist\cache"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

# ---------------------------------------------------------------- helpers

function Write-Step {
    param([string]$Message)
    Write-Host ""
    Write-Host "== $Message" -ForegroundColor Cyan
}

function Fail {
    param([string]$Message, [string]$Hint)
    Write-Host ""
    Write-Host "BUILD FAILED: $Message" -ForegroundColor Red
    if ($Hint) { Write-Host "  $Hint" -ForegroundColor Yellow }
    exit 1
}

function Get-RepoRoot {
    $dir = $PSScriptRoot
    while ($dir) {
        if ((Test-Path (Join-Path $dir "pyproject.toml")) -and
            (Test-Path (Join-Path $dir "package.json")) -and
            (Test-Path (Join-Path $dir "apps\web\package.json"))) {
            return (Resolve-Path $dir).Path
        }
        $parent = Split-Path $dir -Parent
        if (-not $parent -or $parent -eq $dir) { break }
        $dir = $parent
    }
    Fail "The repository root was not found above '$PSScriptRoot'." "Run this script from the Degeneric repository."
}

function Invoke-Native {
    param(
        [string]$Exe,
        [string[]]$Arguments,
        [string]$Label,
        [string]$WorkingDirectory = $null
    )
    Write-Host "  > $Label" -ForegroundColor DarkGray
    if ($WorkingDirectory) { Push-Location $WorkingDirectory }
    try {
        & $Exe @Arguments
        $code = $LASTEXITCODE
    }
    finally {
        if ($WorkingDirectory) { Pop-Location }
    }
    if ($code -ne 0) {
        Fail "$Label" "The command exited with code $code. Fix the error above and run again."
    }
}

function Get-RemoteFile {
    param([string]$Uri, [string]$Destination)
    if (Test-Path $Destination) {
        Write-Host "  cached: $(Split-Path $Destination -Leaf)" -ForegroundColor DarkGray
        return
    }
    New-Item -ItemType Directory -Force -Path (Split-Path $Destination -Parent) | Out-Null
    Write-Host "  download: $Uri" -ForegroundColor DarkGray
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -Uri $Uri -OutFile "$Destination.part" -UseBasicParsing
    Move-Item -Force "$Destination.part" $Destination
}

function Assert-Sha256 {
    param([string]$Path, [string]$Url)
    $lines = Invoke-WebRequest -Uri $Url -UseBasicParsing | Select-Object -ExpandProperty Content
    $name = Split-Path $Path -Leaf
    $expected = ($lines -split "`n" | Where-Object { $_ -match "\s$([regex]::Escape($name))\s*$" } | Select-Object -First 1)
    if (-not $expected) { Fail "No checksum for $name in $Url" }
    $expected = ($expected -split "\s+")[0].ToUpperInvariant()
    $actual = (Get-FileHash -Algorithm SHA256 -Path $Path).Hash.ToUpperInvariant()
    if ($actual -ne $expected) {
        Remove-Item $Path -Force
        Fail "Checksum mismatch for $name" "Expected $expected, got $actual. The file was deleted; run again."
    }
    Write-Host "  sha256 ok: $name" -ForegroundColor DarkGray
}

function Get-DirSizeMb {
    param([string]$Path)
    if (-not (Test-Path $Path)) { return 0 }
    $sum = (Get-ChildItem -Recurse -File -Force -Path $Path | Measure-Object -Property Length -Sum).Sum
    if (-not $sum) { return 0 }
    return [math]::Round($sum / 1MB, 1)
}

function Find-Uv {
    $command = Get-Command uv -ErrorAction SilentlyContinue
    if ($command) { return $command.Source }
    $candidates = @(
        (Join-Path $env:USERPROFILE ".local\bin\uv.exe"),
        (Join-Path $env:LOCALAPPDATA "Programs\uv\uv.exe")
    )
    foreach ($candidate in $candidates) {
        if (Test-Path $candidate) { return $candidate }
    }
    Fail "uv was not found." "Install uv from https://docs.astral.sh/uv/ and run again. It is needed to download Python and install the API wheels."
}

function Copy-Tree {
    param([string]$Source, [string]$Destination, [string[]]$ExcludeDirs = @(), [string[]]$ExcludeFiles = @())
    if (-not (Test-Path $Source)) { Fail "Missing source folder: $Source" }
    $robocopyArgs = @($Source, $Destination, "/E", "/NFL", "/NDL", "/NJH", "/NJS", "/NP")
    if ($ExcludeDirs.Count -gt 0) { $robocopyArgs += "/XD"; $robocopyArgs += $ExcludeDirs }
    if ($ExcludeFiles.Count -gt 0) { $robocopyArgs += "/XF"; $robocopyArgs += $ExcludeFiles }
    & robocopy @robocopyArgs | Out-Null
    # robocopy: 0-7 mean success, 8 or more means at least one file failed.
    if ($LASTEXITCODE -ge 8) { Fail "Copy failed from $Source to $Destination" "robocopy exit code $LASTEXITCODE" }
}

function Write-Utf8File {
    param([string]$Path, [string]$Text)
    New-Item -ItemType Directory -Force -Path (Split-Path $Path -Parent) | Out-Null
    [System.IO.File]::WriteAllText($Path, $Text, (New-Object System.Text.UTF8Encoding($false)))
}

function Assert-SameFile {
    param([string]$Expected, [string]$Actual, [string]$Label)
    $left = (Get-FileHash -Algorithm SHA256 -Path $Expected).Hash
    $right = (Get-FileHash -Algorithm SHA256 -Path $Actual).Hash
    if ($left -ne $right) {
        Fail "$Label was copied incorrectly." "The file hash differs between '$Expected' and '$Actual'."
    }
}

function Get-RealDirectory {
    <#
      uv installs Python behind a junction (cpython-3.14-windows-x86_64-none ->
      cpython-3.14.9-windows-x86_64-none). Copying through a junction can produce
      stub files, so pick the real versioned folder instead.
    #>
    param([string]$Parent, [string]$Prefix)
    $real = Get-ChildItem -Directory -Path $Parent |
        Where-Object { $_.Name -like "$Prefix*" -and -not ($_.Attributes -band [System.IO.FileAttributes]::ReparsePoint) } |
        Sort-Object Name -Descending |
        Select-Object -First 1
    if (-not $real) { Fail "No real (non-junction) folder '$Prefix*' was found in $Parent" }
    return $real.FullName
}

# ---------------------------------------------------------------- start

$RepoRoot = Get-RepoRoot
Set-Location $RepoRoot

$OutputRoot = Join-Path $RepoRoot $OutputDir
$CacheRoot = Join-Path $RepoRoot $CacheDir
$BuildRoot = Join-Path $RepoRoot "dist\build"
$StageRoot = Join-Path $OutputRoot "Degeneric"

Write-Step "Degeneric Windows build (stage 1)"
Write-Host "  repository: $RepoRoot"
Write-Host "  output:     $StageRoot"
Write-Host "  cache:      $CacheRoot"

if ($Clean) {
    Write-Host "  cleaning staging folders (cache is kept)" -ForegroundColor DarkGray
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $StageRoot, $BuildRoot
}
New-Item -ItemType Directory -Force -Path $StageRoot, $CacheRoot, $BuildRoot | Out-Null

$uv = Find-Uv
Write-Host "  uv:         $uv"
$uvVersion = (& $uv --version) -join " "
Write-Host "  $uvVersion"

# ---------------------------------------------------------------- node

Write-Step "Node.js $NodeVersion runtime"
$nodeZip = Join-Path $CacheRoot "node-v$NodeVersion-win-x64.zip"
$nodeDir = Join-Path $CacheRoot "node\v$NodeVersion"
$nodeUrl = "https://nodejs.org/dist/v$NodeVersion/node-v$NodeVersion-win-x64.zip"

Get-RemoteFile -Uri $nodeUrl -Destination $nodeZip
Assert-Sha256 -Path $nodeZip -Url "https://nodejs.org/dist/v$NodeVersion/SHASUMS256.txt"
if (-not (Test-Path (Join-Path $nodeDir "node.exe"))) {
    Write-Host "  extract: node-v$NodeVersion-win-x64.zip" -ForegroundColor DarkGray
    $expandDir = Join-Path $CacheRoot "node\expand-$NodeVersion"
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $expandDir
    Expand-Archive -Path $nodeZip -DestinationPath $expandDir -Force
    Move-Item -Force (Join-Path $expandDir "node-v$NodeVersion-win-x64") $nodeDir
    Remove-Item -Recurse -Force $expandDir
}
$nodeExe = Join-Path $nodeDir "node.exe"
$npmCmd = Join-Path $nodeDir "npm.cmd"
$nodeVersionActual = (& $nodeExe --version).Trim()
$npmVersion = (& $npmCmd --version).Trim()
Write-Host "  node $nodeVersionActual, npm $npmVersion"
# npm lifecycle scripts (esbuild, sharp) call `node` from PATH. Node.js is not
# required on the machine: the downloaded runtime is put first for this build.
$env:PATH = "$nodeDir;$env:PATH"

$nodeOut = Join-Path $StageRoot "app\runtime\node"
Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $nodeOut
New-Item -ItemType Directory -Force -Path $nodeOut | Out-Null
Copy-Tree -Source $nodeDir -Destination $nodeOut
Assert-SameFile -Expected (Join-Path $nodeDir "node.exe") -Actual (Join-Path $nodeOut "node.exe") -Label "node.exe"
$stagedNodeVersion = (& (Join-Path $nodeOut "node.exe") --version).Trim()
if ($stagedNodeVersion -ne $nodeVersionActual) {
    Fail "The staged Node.js runtime does not run." "Expected $nodeVersionActual, got '$stagedNodeVersion'."
}
Write-Host "  staged: $nodeOut (node $stagedNodeVersion)"

# ---------------------------------------------------------------- python

$pythonOut = Join-Path $StageRoot "app\runtime\python"
$stagedPython = Join-Path $pythonOut "python.exe"
if ($SkipPython) {
    Write-Step "Python runtime skipped"
    if (-not (Test-Path $stagedPython)) { Fail "There is no staged Python runtime to reuse." "Run without -SkipPython first." }
    $stagedVersion = (& $stagedPython -c "import platform; print(platform.python_version())").Trim()
}
else {
Write-Step "Python $PythonVersion runtime"
& $uv python install $PythonVersion
if ($LASTEXITCODE -ne 0) { Fail "uv could not install Python $PythonVersion" }
# Do not use `uv python find`: inside this repository it returns the project's
# .venv, which must not be shipped. Use the uv-managed base runtime instead.
$pythonInstallDir = (& $uv python dir).Trim()
if (-not (Test-Path $pythonInstallDir)) { Fail "uv reported a Python folder that does not exist: $pythonInstallDir" }
$pythonRoot = Get-RealDirectory -Parent $pythonInstallDir -Prefix "cpython-$PythonVersion"
$sourcePython = Join-Path $pythonRoot "python.exe"
$pythonVersionActual = (& $sourcePython -c "import platform; print(platform.python_version())").Trim()
Write-Host "  source python $pythonVersionActual ($pythonRoot)"

$pythonOut = Join-Path $StageRoot "app\runtime\python"
Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $pythonOut
New-Item -ItemType Directory -Force -Path $pythonOut | Out-Null
Copy-Tree -Source $pythonRoot -Destination $pythonOut
# The uv-managed source runtime carries a PEP 668 marker that blocks installs.
# The copy is Degeneric's own runtime, so the marker is removed.
$externallyManaged = Join-Path $pythonOut "Lib\EXTERNALLY-MANAGED"
if (Test-Path $externallyManaged) { Remove-Item $externallyManaged -Force }
$stagedPython = Join-Path $pythonOut "python.exe"
if (-not (Test-Path $stagedPython)) { Fail "The staged runtime has no python.exe at $stagedPython" }
Assert-SameFile -Expected $sourcePython -Actual $stagedPython -Label "python.exe"
$stagedVersion = (& $stagedPython -c "import platform; print(platform.python_version())").Trim()
if ($stagedVersion -ne $pythonVersionActual) {
    Fail "The copied Python runtime does not run." "Expected $pythonVersionActual, got '$stagedVersion'."
}
$stagedPrefix = (& $stagedPython -c "import sys; print(sys.prefix)").Trim()
$expectedPrefix = (Resolve-Path $pythonOut).Path.TrimEnd('\')
if ($stagedPrefix -ne $expectedPrefix) {
    Fail "The copied Python runtime is not relocatable." "It reports sys.prefix '$stagedPrefix' instead of '$expectedPrefix'."
}
Write-Host "  staged: $pythonOut (python $stagedVersion, relocatable)"

Write-Step "Python dependencies"
$requirementsFile = Join-Path $BuildRoot "requirements-runtime.txt"
Invoke-Native -Exe $uv -Label "export pinned runtime requirements" -Arguments @(
    "export", "--locked", "--no-dev", "--no-emit-project", "--no-hashes",
    "--format", "requirements-txt", "--output-file", $requirementsFile
)
Invoke-Native -Exe $uv -Label "install runtime wheels into the bundled Python" -Arguments @(
    "pip", "install", "--system", "--break-system-packages", "--python", $stagedPython, "--quiet",
    "--requirements", $requirementsFile
)
$schemasPath = Join-Path $RepoRoot "packages\schemas"
$apiPath = Join-Path $RepoRoot "apps\api"
Invoke-Native -Exe $uv -Label "install degeneric-schemas and degeneric-api from source" -Arguments @(
    "pip", "install", "--system", "--break-system-packages", "--python", $stagedPython, "--quiet", "--no-deps",
    $schemasPath, $apiPath
)
$importCheck = (& $stagedPython -c "import fastapi, uvicorn, pydantic, PIL, playwright, degeneric_api, degeneric_schemas; print('ok')" 2>&1) -join " "
if ($importCheck.Trim() -ne "ok") {
    Fail "The bundled Python cannot import the API." $importCheck
}
Write-Host "  imports: fastapi, uvicorn, pydantic, PIL, playwright, degeneric_api, degeneric_schemas"
}

# ---------------------------------------------------------------- browser

$browserOut = Join-Path $StageRoot "browser\playwright"
if (-not $SkipBrowser) {
    Write-Step "Playwright Chromium headless shell"
    New-Item -ItemType Directory -Force -Path $browserOut | Out-Null
    $previousBrowsersPath = $env:PLAYWRIGHT_BROWSERS_PATH
    $env:PLAYWRIGHT_BROWSERS_PATH = $browserOut
    try {
        Invoke-Native -Exe $stagedPython -Label "playwright install chromium-headless-shell" -Arguments @(
            "-m", "playwright", "install", "chromium-headless-shell"
        )
    }
    finally {
        if ($null -eq $previousBrowsersPath) { Remove-Item Env:\PLAYWRIGHT_BROWSERS_PATH -ErrorAction SilentlyContinue }
        else { $env:PLAYWRIGHT_BROWSERS_PATH = $previousBrowsersPath }
    }
    $browserBuilds = Get-ChildItem -Directory -Path $browserOut -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -like "chromium_headless_shell-*" }
    if (-not $browserBuilds) {
        Fail "No chromium_headless_shell folder was installed in $browserOut" "Playwright did not report an error but the browser is missing."
    }
    Write-Host "  staged: $browserOut ($($browserBuilds.Name -join ', '))"
}

# ---------------------------------------------------------------- web

$webOut = Join-Path $StageRoot "app\web"
if (-not $SkipWeb) {
    Write-Step "Next.js standalone build"
    $webBuild = Join-Path $BuildRoot "web"
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $webBuild
    New-Item -ItemType Directory -Force -Path $webBuild | Out-Null
    $webSource = Join-Path $RepoRoot "apps\web"
    if (-not (Test-Path (Join-Path $webSource "package-lock.json"))) {
        Fail "apps\web\package-lock.json is missing." "Release builds install with npm ci, which needs the lockfile."
    }
    Copy-Tree -Source $webSource -Destination $webBuild `
        -ExcludeDirs @("node_modules", ".next", ".next-dev", "coverage", ".vitest-cache") `
        -ExcludeFiles @("tsconfig.tsbuildinfo", "*.log")

    Invoke-Native -Exe $npmCmd -Label "npm ci (reproducible install from apps\web\package-lock.json)" `
        -Arguments @("ci", "--no-audit", "--no-fund", "--fund=false") -WorkingDirectory $webBuild

    $previousNodeEnv = $env:NODE_ENV
    $previousStandalone = $env:NEXT_STANDALONE
    $env:NODE_ENV = "production"
    $env:NEXT_STANDALONE = "1"
    # The /api rewrite target is baked in at build time; the supervisor proxy in
    # stage 2 answers /api before this rewrite. Keep the documented default.
    if (-not $env:API_PROXY_TARGET) { $env:API_PROXY_TARGET = "http://127.0.0.1:8000" }
    try {
        Invoke-Native -Exe $npmCmd -Label "npm run build (next build, NODE_ENV=production, NEXT_STANDALONE=1)" `
            -Arguments @("run", "build") -WorkingDirectory $webBuild
    }
    finally {
        if ($null -eq $previousNodeEnv) { Remove-Item Env:\NODE_ENV -ErrorAction SilentlyContinue }
        else { $env:NODE_ENV = $previousNodeEnv }
        if ($null -eq $previousStandalone) { Remove-Item Env:\NEXT_STANDALONE -ErrorAction SilentlyContinue }
        else { $env:NEXT_STANDALONE = $previousStandalone }
    }

    $standalone = Join-Path $webBuild ".next\standalone"
    $serverJs = Join-Path $standalone "server.js"
    if (-not (Test-Path $serverJs)) {
        $nested = Get-ChildItem -Recurse -File -Filter "server.js" -Path $standalone -ErrorAction SilentlyContinue |
            Where-Object { $_.DirectoryName -like "*" } | Select-Object -First 1
        if (-not $nested) {
            Fail "Next did not produce .next\standalone\server.js" "The build needs output: 'standalone'. It is enabled when NEXT_STANDALONE=1."
        }
        $standalone = $nested.DirectoryName
        $serverJs = $nested.FullName
    }

    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $webOut
    New-Item -ItemType Directory -Force -Path $webOut | Out-Null
    Copy-Tree -Source $standalone -Destination $webOut
    $staticSource = Join-Path $webBuild ".next\static"
    if (-not (Test-Path $staticSource)) { Fail "The production build has no .next\static folder." }
    Copy-Tree -Source $staticSource -Destination (Join-Path $webOut ".next\static")
    $publicSource = Join-Path $webSource "public"
    if (Test-Path $publicSource) {
        Copy-Tree -Source $publicSource -Destination (Join-Path $webOut "public")
    }
    Write-Host "  staged: $webOut"
    Write-Host "  standalone server: $(Join-Path $webOut 'server.js')"
}
else {
    Write-Step "Next.js build skipped"
}

# ---------------------------------------------------------------- metadata

Write-Step "Resources and launch notes"

$playwrightVersion = (& $stagedPython -c "import importlib.metadata as m; print(m.version('playwright'))").Trim()
$fastapiVersion = (& $stagedPython -c "import importlib.metadata as m; print(m.version('fastapi'))").Trim()
$uvicornVersion = (& $stagedPython -c "import importlib.metadata as m; print(m.version('uvicorn'))").Trim()
$pillowVersion = (& $stagedPython -c "import importlib.metadata as m; print(m.version('pillow'))").Trim()
$chromiumBuild = ""
if (Test-Path $browserOut) {
    $chromiumBuild = (Get-ChildItem -Directory -Path $browserOut |
        Where-Object { $_.Name -like "chromium_headless_shell-*" } |
        Select-Object -First 1).Name
}
$appVersion = (& $stagedPython -c "import degeneric_api.config as c; print(c.Settings().version)").Trim()
$webVersion = (Get-Content -Raw (Join-Path $RepoRoot "apps\web\package.json") | ConvertFrom-Json).version

$versionInfo = [ordered]@{
    app_version         = $appVersion
    web_version         = $webVersion
    build_time_utc      = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    node_version        = $nodeVersionActual
    npm_version         = $npmVersion
    python_version      = $stagedVersion
    fastapi_version     = $fastapiVersion
    uvicorn_version     = $uvicornVersion
    pillow_version      = $pillowVersion
    playwright_version  = $playwrightVersion
    chromium_build      = $chromiumBuild
    api_proxy_target    = "http://127.0.0.1:8000"
}
$versionFile = Join-Path $StageRoot "resources\version.json"
Write-Utf8File -Path $versionFile -Text ($versionInfo | ConvertTo-Json -Depth 4)
Write-Host "  wrote: $versionFile"

Write-Utf8File -Path (Join-Path $StageRoot "launch\README.txt") -Text @"
Degeneric launch folder
=======================

Stage 1 only packages the application runtime. The real launcher (the supervisor)
is stage 2 of the Windows roadmap and is not part of this build.

When the supervisor exists it will:
  - find free loopback ports,
  - start app\web\server.js with the bundled Node.js,
  - start the API with the bundled Python,
  - listen on one origin and forward /api to the API,
  - open the default browser.

To run the packaged parts by hand for a check, use:
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\windows\verify.ps1

Paths in an installed copy (stage 2+):
  install   %LOCALAPPDATA%\Programs\Degeneric
  settings  %APPDATA%\Degeneric\config.json
  data      %LOCALAPPDATA%\Degeneric\data
  logs      %LOCALAPPDATA%\Degeneric\logs
"@
Write-Host "  wrote: $(Join-Path $StageRoot 'launch\README.txt')"

# ---------------------------------------------------------------- summary

Write-Step "Build summary"
$components = [ordered]@{
    "app\web (Next standalone)"     = (Join-Path $StageRoot "app\web")
    "app\runtime\node"              = (Join-Path $StageRoot "app\runtime\node")
    "app\runtime\python"            = (Join-Path $StageRoot "app\runtime\python")
    "browser\playwright (headless)" = (Join-Path $StageRoot "browser\playwright")
    "resources + launch"            = (Join-Path $StageRoot "resources")
}
$total = 0
foreach ($name in $components.Keys) {
    $size = Get-DirSizeMb $components[$name]
    $total += $size
    Write-Host ("  {0,-34} {1,8:N1} MB" -f $name, $size)
}
Write-Host ("  {0,-34} {1,8:N1} MB" -f "TOTAL", $total) -ForegroundColor Green
Write-Host ""
Write-Host "Next: powershell -NoProfile -ExecutionPolicy Bypass -File scripts\windows\verify.ps1" -ForegroundColor Cyan
