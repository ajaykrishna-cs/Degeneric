#requires -Version 5.1
<#
.SYNOPSIS
    Install and run Degeneric on Windows from GitHub, or set up a source checkout.

.DESCRIPTION
    Remote one-command install from any directory (downloads the latest public
    main branch from GitHub):

        irm https://raw.githubusercontent.com/ajaykrishna-cs/Degeneric/main/scripts/launcher/install.ps1 | iex

    Local setup from a repository checkout:

        powershell -NoProfile -ExecutionPolicy Bypass -File scripts\launcher\install.ps1

    When run remotely, $PSScriptRoot is not available. The script detects this,
    installs into %LOCALAPPDATA%\Programs\Degeneric, keeps existing .env and
    other local files on updates, and then runs the installed copy of this
    installer and start.ps1. Local setup checks Windows, PowerShell, Bun, Python
    and uv, installs missing prerequisites after asking for confirmation,
    installs dependencies with uv and Bun, installs Playwright Chromium, and
    creates .env from .env.example only when .env does not exist.
#>

[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

# ---------------------------------------------------------------- remote bootstrap

# $PSScriptRoot is empty when this script is piped to Invoke-Expression
# (irm ... | iex). Treat that case, or a missing local repository, as remote.
$LauncherDir = ""
if ($PSScriptRoot) { $LauncherDir = [string]$PSScriptRoot }
$LocalLauncher = $false
if ($LauncherDir -and (Test-Path -LiteralPath (Join-Path $LauncherDir "common.ps1"))) {
    $candidateRoot = Split-Path -Path (Split-Path -Path $LauncherDir -Parent) -Parent
    if ($candidateRoot -and
        (Test-Path -LiteralPath (Join-Path $candidateRoot "pyproject.toml")) -and
        (Test-Path -LiteralPath (Join-Path $candidateRoot "package.json")) -and
        (Test-Path -LiteralPath (Join-Path $candidateRoot "apps\web\package.json"))) {
        $LocalLauncher = $true
    }
}

if (-not $LocalLauncher) {
    $tempRoot = ""
    try {
        if ($env:OS -ne "Windows_NT") {
            throw "This launcher supports Windows only."
        }
        if ($PSVersionTable.PSVersion -lt [version]"5.1") {
            throw "PowerShell 5.1 or later is required."
        }
        if (-not [Environment]::Is64BitOperatingSystem) {
            throw "64-bit Windows is required."
        }

        # Safe per-user installation directory. LOCALAPPDATA is set on Windows.
        if (-not $env:LOCALAPPDATA) {
            throw "The LOCALAPPDATA folder is not set."
        }
        $installDir = Join-Path $env:LOCALAPPDATA "Programs\Degeneric"
        if ($env:DEGENERIC_INSTALL_DIR -and $env:DEGENERIC_INSTALL_DIR.Trim()) {
            $installDir = [System.IO.Path]::GetFullPath($env:DEGENERIC_INSTALL_DIR.Trim())
        }
        if (-not $installDir) {
            throw "The installation directory is not set."
        }

        $sourceZipUrl = "https://github.com/ajaykrishna-cs/Degeneric/archive/refs/heads/main.zip"
        if ($env:DEGENERIC_REPO_ZIP_URL -and $env:DEGENERIC_REPO_ZIP_URL.Trim()) {
            $sourceZipUrl = $env:DEGENERIC_REPO_ZIP_URL.Trim()
        }
        $noBrowser = ($env:DEGENERIC_NO_BROWSER -eq "1")

        $psExe = Join-Path $PSHOME "powershell.exe"
        if (-not (Test-Path -LiteralPath $psExe)) { $psExe = Join-Path $PSHOME "pwsh.exe" }
        if (-not (Test-Path -LiteralPath $psExe)) { $psExe = "powershell.exe" }

        Write-Host ""
        Write-Host "== Degeneric remote installation" -ForegroundColor Cyan
        Write-Host "  Source: $sourceZipUrl"
        Write-Host "  Target: $installDir"

        # Older Windows PowerShell 5.1 defaults can reject GitHub TLS.
        try {
            [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        }
        catch { }

        $tempRoot = Join-Path ([System.IO.Path]::GetTempPath()) ("degeneric-install-" + [Guid]::NewGuid().ToString("N"))
        New-Item -ItemType Directory -Force -Path $tempRoot | Out-Null
        $zipPath = Join-Path $tempRoot "main.zip"
        $extractDir = Join-Path $tempRoot "source"

        Write-Host "  downloading latest main branch..."
        Invoke-WebRequest -Uri $sourceZipUrl -OutFile $zipPath -UseBasicParsing
        Expand-Archive -LiteralPath $zipPath -DestinationPath $extractDir -Force

        # GitHub archives wrap repository files in one top-level folder.
        $sourceRoot = $null
        foreach ($candidate in @(Get-ChildItem -LiteralPath $extractDir -Directory)) {
            if ((Test-Path -LiteralPath (Join-Path $candidate.FullName "pyproject.toml")) -and
                (Test-Path -LiteralPath (Join-Path $candidate.FullName "package.json")) -and
                (Test-Path -LiteralPath (Join-Path $candidate.FullName "apps\web\package.json"))) {
                $sourceRoot = $candidate.FullName
                break
            }
        }
        if (-not $sourceRoot) {
            throw "The downloaded archive does not contain the Degeneric repository."
        }

        if (Test-Path -LiteralPath $installDir) {
            Write-Host "  updating existing installation; .env and local files are kept"
            $existingStop = Join-Path $installDir "scripts\launcher\stop.ps1"
            if (Test-Path -LiteralPath $existingStop) {
                Write-Host "  stopping running processes from the existing installation..."
                & $psExe -NoProfile -ExecutionPolicy Bypass -File $existingStop
                if ($LASTEXITCODE -ne 0) {
                    throw "The existing Degeneric processes could not be stopped."
                }
            }
            New-Item -ItemType Directory -Force -Path $installDir | Out-Null
        }
        else {
            Write-Host "  creating installation directory..."
            New-Item -ItemType Directory -Force -Path $installDir | Out-Null
        }

        # Copy the latest source over the installation. The archive contains no
        # .env, .venv, node_modules or logs, so existing local files stay in place.
        Get-ChildItem -LiteralPath $sourceRoot -Force | ForEach-Object {
            Copy-Item -LiteralPath $_.FullName -Destination $installDir -Recurse -Force
        }

        $installedInstall = Join-Path $installDir "scripts\launcher\install.ps1"
        $installedStart = Join-Path $installDir "scripts\launcher\start.ps1"
        $installedStatus = Join-Path $installDir "scripts\launcher\status.ps1"
        $installedStop = Join-Path $installDir "scripts\launcher\stop.ps1"
        if (-not (Test-Path -LiteralPath $installedInstall) -or
            -not (Test-Path -LiteralPath $installedStart)) {
            throw "The installed launcher files are missing after the copy."
        }

        Write-Host ""
        Write-Host "== Install dependencies (installed launcher)" -ForegroundColor Cyan
        & $psExe -NoProfile -ExecutionPolicy Bypass -File $installedInstall
        if ($LASTEXITCODE -ne 0) {
            throw "Dependency installation failed (exit code $LASTEXITCODE)."
        }

        Write-Host ""
        Write-Host "== Start Degeneric" -ForegroundColor Cyan
        if ($noBrowser) {
            & $psExe -NoProfile -ExecutionPolicy Bypass -File $installedStart -NoBrowser
        }
        else {
            & $psExe -NoProfile -ExecutionPolicy Bypass -File $installedStart
        }
        if ($LASTEXITCODE -ne 0) {
            throw "Degeneric could not start (exit code $LASTEXITCODE)."
        }

        Write-Host ""
        Write-Host "Degeneric is installed and running." -ForegroundColor Green
        Write-Host "  App:         http://127.0.0.1:3000/"
        Write-Host "  API:         http://127.0.0.1:8000/health"
        Write-Host "  Install dir: $installDir"
        Write-Host "  Desktop:     Open Degeneric shortcut"
        Write-Host "  Logs:        $(Join-Path $installDir 'logs\launcher')"
        Write-Host ""
        Write-Host "Update (stops, updates, keeps .env and starts again):" -ForegroundColor Cyan
        Write-Host "  irm https://raw.githubusercontent.com/ajaykrishna-cs/Degeneric/main/scripts/launcher/install.ps1 | iex"
        Write-Host "Check status:" -ForegroundColor Cyan
        Write-Host "  powershell -NoProfile -ExecutionPolicy Bypass -File `"$installedStatus`""
        Write-Host "Stop Degeneric:" -ForegroundColor Cyan
        Write-Host "  powershell -NoProfile -ExecutionPolicy Bypass -File `"$installedStop`""
    }
    catch {
        Write-Host ""
        Write-Host "INSTALL FAILED: $($_.Exception.Message)" -ForegroundColor Red
        Write-Host "  The installation did not finish. Fix the error and run the same command again." -ForegroundColor Yellow
    }
    finally {
        if ($tempRoot -and (Test-Path -LiteralPath $tempRoot)) {
            Remove-Item -LiteralPath $tempRoot -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
    # Do not call exit here: when this script is piped to iex, exit would close
    # the user's PowerShell window. Return from this script block instead.
    return
}

. (Join-Path $PSScriptRoot "common.ps1")

# ---------------------------------------------------------------- Windows

if ($env:OS -ne "Windows_NT") {
    Fail "This launcher supports Windows only."
}
if ($PSVersionTable.PSVersion -lt [version]"5.1") {
    Fail "PowerShell 5.1 or later is required." "Current version: $($PSVersionTable.PSVersion)"
}
if (-not [Environment]::Is64BitOperatingSystem) {
    Fail "64-bit Windows is required."
}

$RepoRoot = Get-DegenericRepoRoot
Set-Location $RepoRoot

Write-Step "Degeneric local setup"
Write-Host "  repository: $RepoRoot"
Write-Host "  PowerShell: $($PSVersionTable.PSVersion)"
Write-Host "  Windows:    64-bit"

# ---------------------------------------------------------------- Bun

Write-Step "Check Bun (web runtime)"
$bunCandidates = @((Join-Path $env:USERPROFILE ".bun\bin\bun.exe"))
$bun = Find-Tool -Name "bun" -Candidates $bunCandidates
if (-not $bun) {
    Write-Host "  Bun 1.2 or later is required to install and run the web app."
    Write-Host "  Bun was not found on PATH."
    Write-Host "  The official installer downloads and runs https://bun.sh/install.ps1"
    Write-Host "  for the current user only. It needs no administrator rights."
    if (Confirm-Install "Download and run the official Bun installer now?") {
        try {
            Invoke-Expression (Invoke-RestMethod -Uri "https://bun.sh/install.ps1" -UseBasicParsing)
        }
        catch {
            Fail "The official Bun installer failed." "Install Bun manually from https://bun.sh/docs/installation and run install.ps1 again."
        }
        Update-SessionPath
        $bun = Find-Tool -Name "bun" -Candidates $bunCandidates
    }
    if (-not $bun) {
        Fail "Bun is not installed." "Install Bun from https://bun.sh/docs/installation, open a new PowerShell window and run install.ps1 again."
    }
}

$bunVersionResult = Invoke-Capture -Exe $bun -Arguments @("--version")
$bunVersionText = ($bunVersionResult.Output -join "").Trim()
$bunVersion = $null
try { $bunVersion = [version]($bunVersionText -replace '[^0-9.].*$', '') } catch { $bunVersion = $null }
Write-Host "  Bun: $bunVersionText ($bun)"
if (-not $bunVersion -or $bunVersion -lt [version]"1.2.0") {
    Write-Host "  Bun $bunVersionText is older than the required 1.2."
    Write-Host "  The official installer downloads and runs https://bun.sh/install.ps1"
    if (-not (Confirm-Install "Run the official Bun installer to update Bun now?")) {
        Fail "Bun 1.2 or later is required." "Update Bun from https://bun.sh/docs/installation and run install.ps1 again."
    }
    try {
        Invoke-Expression (Invoke-RestMethod -Uri "https://bun.sh/install.ps1" -UseBasicParsing)
    }
    catch {
        Fail "The official Bun installer failed." "Update Bun manually from https://bun.sh/docs/installation and run install.ps1 again."
    }
    Update-SessionPath
    $bun = Find-Tool -Name "bun" -Candidates $bunCandidates
    if (-not $bun) {
        Fail "Bun was not found after the installer ran." "Open a new PowerShell window and run install.ps1 again."
    }
    $bunVersionResult = Invoke-Capture -Exe $bun -Arguments @("--version")
    $bunVersionText = ($bunVersionResult.Output -join "").Trim()
    try { $bunVersion = [version]($bunVersionText -replace '[^0-9.].*$', '') } catch { $bunVersion = $null }
    if (-not $bunVersion -or $bunVersion -lt [version]"1.2.0") {
        Fail "Bun $bunVersionText is still older than 1.2." "Open a new PowerShell window and run install.ps1 again."
    }
    Write-Host "  Bun: $bunVersionText (updated)"
}

# ---------------------------------------------------------------- Node.js

# The web scripts run through Bun. Node.js is not required for the local
# launcher, but it is reported when present. Next.js 15 itself supports
# Node.js 18.18 or later.
Write-Step "Check Node.js (optional)"
$node = Find-Tool -Name "node"
if ($node) {
    $nodeResult = Invoke-Capture -Exe $node -Arguments @("--version")
    $nodeText = ($nodeResult.Output -join "").Trim()
    Write-Host "  Node.js: $nodeText (optional; Bun runs the web app)"
}
else {
    Write-Host "  Node.js: not installed (optional; Bun runs the web app)"
}

# ---------------------------------------------------------------- uv

Write-Step "Check uv (Python tooling)"
$uvCandidates = @(
    (Join-Path $env:USERPROFILE ".local\bin\uv.exe"),
    (Join-Path $env:LOCALAPPDATA "Programs\uv\uv.exe")
)
$uv = Find-Tool -Name "uv" -Candidates $uvCandidates
if (-not $uv) {
    Write-Host "  uv is required to install and run the Python backend dependencies."
    Write-Host "  uv was not found on PATH."
    Write-Host "  The official installer downloads and runs https://astral.sh/uv/install.ps1"
    Write-Host "  for the current user only. It needs no administrator rights."
    if (Confirm-Install "Download and run the official uv installer now?") {
        try {
            Invoke-Expression (Invoke-RestMethod -Uri "https://astral.sh/uv/install.ps1" -UseBasicParsing)
        }
        catch {
            Fail "The official uv installer failed." "Install uv manually from https://docs.astral.sh/uv/ and run install.ps1 again."
        }
        Update-SessionPath
        $uv = Find-Tool -Name "uv" -Candidates $uvCandidates
    }
    if (-not $uv) {
        Fail "uv is not installed." "Install uv from https://docs.astral.sh/uv/, open a new PowerShell window and run install.ps1 again."
    }
}
$uvVersionResult = Invoke-Capture -Exe $uv -Arguments @("--version")
Write-Host "  uv: $(($uvVersionResult.Output -join ' ').Trim()) ($uv)"

# ---------------------------------------------------------------- Python

Write-Step "Check Python (3.11 or later)"
$venvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$pythonReady = $false

if (Test-Path -LiteralPath $venvPython) {
    $venvVersionResult = Invoke-Capture -Exe $venvPython -Arguments @(
        "-c", "import sys; print('.'.join(str(x) for x in sys.version_info[:3]))"
    )
    $venvVersionText = ($venvVersionResult.Output -join "").Trim()
    if ($venvVersionResult.ExitCode -eq 0 -and $venvVersionText -match '^(\d+)\.(\d+)') {
        $major = [int]$Matches[1]
        $minor = [int]$Matches[2]
        if ($major -gt 3 -or ($major -eq 3 -and $minor -ge 11)) {
            $pythonReady = $true
            Write-Host "  Python: $venvVersionText (.venv)"
        }
    }
}

if (-not $pythonReady) {
    $findPython = Invoke-Capture -Exe $uv -Arguments @("python", "find", ">=3.11")
    $foundPath = ""
    if ($findPython.ExitCode -eq 0 -and $findPython.Output.Count -gt 0) {
        $foundPath = ([string]($findPython.Output | Select-Object -First 1)).Trim()
    }
    if ($foundPath) {
        $pythonReady = $true
        Write-Host "  Python: found $foundPath"
    }
}

if (-not $pythonReady) {
    Write-Host "  Python 3.11 or later is required, but no compatible Python was found."
    Write-Host "  uv can download and manage Python 3.14 for this project (about 30 MB)."
    Write-Host "  It is stored in the uv Python folder and does not change system Python."
    if (-not (Confirm-Install "Let uv install managed Python 3.14 now?")) {
        Fail "Python 3.11 or later is required." "Install Python 3.11+ or run 'uv python install 3.14', then run install.ps1 again."
    }
    Invoke-Native -Exe $uv -Arguments @("python", "install", "3.14") -Label "uv python install 3.14"
}

# ---------------------------------------------------------------- environment

Write-Step "Local environment file"
$envPath = Join-Path $RepoRoot ".env"
$examplePath = Join-Path $RepoRoot ".env.example"
if (Test-Path -LiteralPath $envPath) {
    Write-Host "  kept existing .env (not overwritten)"
}
else {
    if (-not (Test-Path -LiteralPath $examplePath)) {
        Fail ".env.example is missing." "Restore .env.example from the repository and run install.ps1 again."
    }
    Copy-Item -LiteralPath $examplePath -Destination $envPath
    Write-Host "  created .env from .env.example"
}

# ---------------------------------------------------------------- Python dependencies

Write-Step "Install Python dependencies"
Invoke-Native -Exe $uv -Arguments @("sync", "--locked") -Label "uv sync --locked" -WorkingDirectory $RepoRoot

if (-not (Test-Path -LiteralPath $venvPython)) {
    Fail "The Python virtual environment was not created." "Expected $venvPython. Run 'uv sync --locked' manually to see the error."
}

$importResult = Invoke-Capture -Exe $venvPython -Arguments @(
    "-c", "import fastapi, uvicorn, playwright, PIL, degeneric_api, degeneric_schemas; print('ok')"
)
$importText = ($importResult.Output -join " ").Trim()
if ($importResult.ExitCode -ne 0 -or $importText -ne "ok") {
    Fail "Python dependencies are incomplete." "$importText Run 'uv sync --locked' to see the error."
}
$pyVersionResult = Invoke-Capture -Exe $venvPython -Arguments @("--version")
$pyVersionText = ($pyVersionResult.Output -join "").Trim()
if ($pyVersionText -like "Python *") { $pyVersionText = $pyVersionText.Substring(7) }
Write-Host "  ok: Python $pyVersionText imports the API packages"

# ---------------------------------------------------------------- web dependencies

Write-Step "Install web dependencies"
Invoke-Native -Exe $bun -Arguments @("install", "--frozen-lockfile") -Label "bun install --frozen-lockfile" -WorkingDirectory $RepoRoot

$nextPackage = Join-Path $RepoRoot "apps\web\node_modules\next\package.json"
if (-not (Test-Path -LiteralPath $nextPackage)) {
    Fail "The Next.js package was not installed." "Run 'bun install --frozen-lockfile' in the repository root and run install.ps1 again."
}
Write-Host "  ok: Next.js is installed in apps\web\node_modules"

# ---------------------------------------------------------------- browser

Write-Step "Playwright Chromium"
$browserCheckScript = Join-Path $PSScriptRoot "check_browser.py"
$browserResult = Test-BrowserInstall -PythonExe $venvPython -ScriptPath $browserCheckScript
if (-not $browserResult.Ok) {
    Write-Host "  Chromium is not ready for Playwright."
    Write-Host "  Degeneric uses a real Chromium browser for URL capture."
    Write-Host "  Playwright downloads the browser (about 300 MB) to $env:LOCALAPPDATA\ms-playwright."
    Write-Host "  Existing browser downloads and profiles are not changed."
    if (-not (Confirm-Install "Download and install Chromium for Playwright now?")) {
        Fail "Playwright Chromium is not installed." "Run 'uv run playwright install chromium' in the repository root and run install.ps1 again."
    }
    Invoke-Native -Exe $uv -Arguments @("run", "playwright", "install", "chromium") -Label "uv run playwright install chromium" -WorkingDirectory $RepoRoot
    $browserResult = Test-BrowserInstall -PythonExe $venvPython -ScriptPath $browserCheckScript
}
if (-not $browserResult.Ok) {
    Fail "Playwright Chromium did not launch." "$($browserResult.Error) Run 'uv run playwright install chromium' and try again."
}
Write-Host "  ok: Chromium $($browserResult.Version) launches"

# ---------------------------------------------------------------- desktop shortcut

Write-Step "Desktop shortcut"
try {
    $shortcutPath = New-DegenericDesktopShortcut -RepoRoot $RepoRoot
    Write-Host "  created: $shortcutPath" -ForegroundColor Green
}
catch {
    Write-Host "  warning: could not create the desktop shortcut ($($_.Exception.Message))." -ForegroundColor Yellow
    Write-Host "  Run install.ps1 again to retry."
}

# ---------------------------------------------------------------- summary

Write-Step "Setup complete"
Write-Host "  Web app: http://127.0.0.1:3000"
Write-Host "  API:     http://127.0.0.1:8000/health"
Write-Host "  Logs:    $(Join-Path $RepoRoot 'logs\launcher')"
Write-Host "  Desktop: Open Degeneric shortcut"
Write-Host ""
$startScript = Join-Path $RepoRoot "scripts\launcher\start.ps1"
Write-Host "Start Degeneric with:" -ForegroundColor Cyan
Write-Host "  powershell -NoProfile -ExecutionPolicy Bypass -File `"$startScript`""
Write-Host ""
Write-Host "Setup finished successfully." -ForegroundColor Green
exit 0
