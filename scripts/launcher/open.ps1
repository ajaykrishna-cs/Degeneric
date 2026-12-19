#requires -Version 5.1
<#
.SYNOPSIS
    Open Degeneric, starting the local launcher first when needed.

.DESCRIPTION
    Target of the "Open Degeneric" desktop shortcut. When the recorded
    launcher processes are running, this script opens the existing app in the
    default browser. Otherwise it runs start.ps1 without opening a browser,
    waits until the app is ready, then opens the browser. A named mutex
    serializes repeated shortcut clicks so duplicate servers are not started.

    On failure, a clear message is shown and written to logs\launcher\open.log.
#>

[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

. (Join-Path $PSScriptRoot "common.ps1")

$RepoRoot = Get-DegenericRepoRoot
Set-Location $RepoRoot
$paths = Get-LauncherPaths -RepoRoot $RepoRoot
$openLog = Join-Path $paths.Dir "open.log"
$noBrowser = ($env:DEGENERIC_NO_BROWSER -eq "1")
$noDialog = ($env:DEGENERIC_NO_DIALOG -eq "1")
$mutex = $null
$mutexOwned = $false
$exitCode = 0

function Write-OpenLog {
    param([string]$Message)
    try {
        New-Item -ItemType Directory -Force -Path $paths.Dir | Out-Null
        Add-Content -LiteralPath $openLog -Value ("[{0}] {1}" -f (Get-Date).ToString("o"), $Message)
    }
    catch { }
}

function Show-OpenFailure {
    param([string]$Message)
    $text = "Degeneric could not open.`n`n$Message`n`nLogs: $($paths.Dir)"
    Write-Host ""
    Write-Host "OPEN FAILED: $Message" -ForegroundColor Red
    Write-Host "  Logs: $($paths.Dir)" -ForegroundColor Yellow
    Write-OpenLog -Message ("OPEN FAILED: " + ($Message -replace "`r?`n", " | "))
    if (-not $noDialog) {
        try {
            Add-Type -AssemblyName System.Windows.Forms
            [void][System.Windows.Forms.MessageBox]::Show(
                $text, "Degeneric",
                [System.Windows.Forms.MessageBoxButtons]::OK,
                [System.Windows.Forms.MessageBoxIcon]::Error
            )
        }
        catch { }
    }
}

function Open-DegenericUrl {
    param([string]$Url)
    if ($noBrowser) {
        Write-Host "  note: browser not opened (DEGENERIC_NO_BROWSER=1)."
        Write-OpenLog -Message "browser skipped; app URL: $Url"
        return
    }
    try {
        Start-Process $Url
        Write-Host "  opened $Url"
        Write-OpenLog -Message "opened app URL: $Url"
    }
    catch {
        throw "The default browser could not open $Url. Open that address yourself."
    }
}

try {
    # Serialize shortcut clicks for this installation only (current user).
    $hash = ""
    $sha = [System.Security.Cryptography.SHA1]::Create()
    try {
        $bytes = $sha.ComputeHash([System.Text.Encoding]::UTF8.GetBytes($RepoRoot.ToLowerInvariant()))
        $hash = ([BitConverter]::ToString($bytes)).Replace("-", "").Substring(0, 16)
    }
    finally { $sha.Dispose() }
    $mutex = New-Object System.Threading.Mutex($false, ("Local\DegenericOpen_" + $hash))
    try {
        $mutexOwned = $mutex.WaitOne(180000)
    }
    catch [System.Threading.AbandonedMutexException] {
        $mutexOwned = $true
    }
    if (-not $mutexOwned) {
        throw "Another Degeneric start is still in progress. Wait a moment and click the shortcut again."
    }

    $state = Read-LauncherState -Path $paths.State
    $apiOwned = $false
    $webOwned = $false
    if ($state) {
        $apiOwned = Test-OwnedProcess -Record $state.api -Kind "api"
        $webOwned = Test-OwnedProcess -Record $state.web -Kind "web"
    }

    if ($apiOwned -and $webOwned) {
        $webPort = 3000
        try { $webPort = [int]$state.web_port } catch { $webPort = 3000 }
        $url = "http://127.0.0.1:$webPort/"
        $ready = Wait-ForHttp -Uri $url -TimeoutSeconds 20 `
            -Accept { param($r) return ($r.Status -ge 200 -and $r.Status -lt 400) }
        if (-not $ready.Ok) {
            throw "Degeneric is running, but the web app did not answer at $url ($($ready.Error)). Run stop.ps1, then click the shortcut again."
        }
        Open-DegenericUrl -Url $url
    }
    else {
        $psExe = Join-Path $PSHOME "powershell.exe"
        if (-not (Test-Path -LiteralPath $psExe)) { $psExe = Join-Path $PSHOME "pwsh.exe" }
        if (-not (Test-Path -LiteralPath $psExe)) { $psExe = "powershell.exe" }
        $startScript = Join-Path $RepoRoot "scripts\launcher\start.ps1"
        if (-not (Test-Path -LiteralPath $startScript)) {
            throw "The launcher start script was not found at $startScript."
        }
        $startOut = Join-Path $paths.Dir "open-start.out.log"
        $startErr = Join-Path $paths.Dir "open-start.err.log"
        New-Item -ItemType Directory -Force -Path $paths.Dir | Out-Null
        Remove-Item -LiteralPath $startOut -Force -ErrorAction SilentlyContinue
        Remove-Item -LiteralPath $startErr -Force -ErrorAction SilentlyContinue
        Write-Host "Starting Degeneric..."
        Write-OpenLog -Message "starting Degeneric"
        # Redirect output to files and wait on the process object. A captured
        # pipe would stay open while the started server processes run.
        $startArgs = '-NoProfile -ExecutionPolicy Bypass -File "' + $startScript + '" -NoBrowser'
        $startProcess = Start-Process -FilePath $psExe -ArgumentList $startArgs `
            -WorkingDirectory $RepoRoot -WindowStyle Hidden -PassThru `
            -RedirectStandardOutput $startOut -RedirectStandardError $startErr
        # PowerShell 5.1 needs the handle cached before wait to read ExitCode.
        try { $null = $startProcess.Handle } catch { }
        $startProcess.WaitForExit()
        $startExit = $startProcess.ExitCode
        if ($null -eq $startExit) {
            throw "Degeneric could not be confirmed as started (no exit code from start.ps1). Run stop.ps1, then click the shortcut again."
        }
        if ($startExit -ne 0) {
            $detailLines = @()
            foreach ($logFile in @($startOut, $startErr)) {
                if (Test-Path -LiteralPath $logFile) {
                    $detailLines += @(Get-Content -LiteralPath $logFile -Tail 20 -ErrorAction SilentlyContinue)
                }
            }
            $detail = ""
            if ($detailLines.Count -gt 0) { $detail = "`n" + ($detailLines -join "`n") }
            throw "Degeneric could not start (start.ps1 exit code $startExit).$detail`nStart logs: $($paths.Dir)"
        }

        $state = Read-LauncherState -Path $paths.State
        if (-not $state) {
            throw "Degeneric started, but the launcher state file is missing. Run stop.ps1, then click the shortcut again."
        }
        $webPort = 3000
        try { $webPort = [int]$state.web_port } catch { $webPort = 3000 }
        $url = "http://127.0.0.1:$webPort/"
        $ready = Wait-ForHttp -Uri $url -TimeoutSeconds 30 `
            -Accept { param($r) return ($r.Status -ge 200 -and $r.Status -lt 400) }
        if (-not $ready.Ok) {
            throw "Degeneric started, but the web app did not become ready at $url ($($ready.Error)). Check the logs in $($paths.Dir)."
        }
        Open-DegenericUrl -Url $url
    }
}
catch {
    $exitCode = 1
    Show-OpenFailure -Message $_.Exception.Message
}
finally {
    if ($mutexOwned -and $mutex) {
        try { $mutex.ReleaseMutex() } catch { }
    }
    if ($mutex) {
        try { $mutex.Dispose() } catch { }
    }
}

exit $exitCode
