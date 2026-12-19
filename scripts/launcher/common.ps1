#requires -Version 5.1
<#
    Shared helpers for the Degeneric Windows local launcher scripts.
    This file is dot-sourced by install.ps1, start.ps1, stop.ps1, status.ps1 and open.ps1.
#>

Set-StrictMode -Version Latest

function Write-Step {
    param([string]$Message)
    Write-Host ""
    Write-Host "== $Message" -ForegroundColor Cyan
}

function Fail {
    param([string]$Message, [string]$Hint = "")
    Write-Host ""
    Write-Host "FAILED: $Message" -ForegroundColor Red
    if ($Hint) { Write-Host "  $Hint" -ForegroundColor Yellow }
    exit 1
}

function Get-DegenericRepoRoot {
    param([string]$StartDir = $PSScriptRoot)
    $dir = $StartDir
    while ($dir) {
        if ((Test-Path -LiteralPath (Join-Path $dir "pyproject.toml")) -and
            (Test-Path -LiteralPath (Join-Path $dir "package.json")) -and
            (Test-Path -LiteralPath (Join-Path $dir "apps\web\package.json"))) {
            return (Resolve-Path -LiteralPath $dir).Path
        }
        $parent = Split-Path -Path $dir -Parent
        if (-not $parent -or $parent -eq $dir) { break }
        $dir = $parent
    }
    Fail "The Degeneric repository root was not found above '$StartDir'."
}

function Write-Utf8File {
    param([string]$Path, [string]$Text)
    New-Item -ItemType Directory -Force -Path (Split-Path -Path $Path -Parent) | Out-Null
    [System.IO.File]::WriteAllText($Path, $Text, (New-Object System.Text.UTF8Encoding($false)))
}

function Read-DotEnv {
    param([string]$Path)
    $values = @{}
    if (-not (Test-Path -LiteralPath $Path)) { return $values }
    foreach ($line in (Get-Content -LiteralPath $Path -ErrorAction Stop)) {
        if ($line -match '^\s*#') { continue }
        if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$') {
            $name = $Matches[1]
            $value = $Matches[2]
            if ($value.Length -ge 2 -and
                (($value.StartsWith('"') -and $value.EndsWith('"')) -or
                 ($value.StartsWith("'") -and $value.EndsWith("'")))) {
                $value = $value.Substring(1, $value.Length - 2)
            }
            $values[$name] = $value
        }
    }
    return $values
}

function Find-Tool {
    param(
        [string]$Name,
        [string[]]$Candidates = @()
    )
    $command = Get-Command $Name -ErrorAction SilentlyContinue
    if ($command -and $command.Source) { return $command.Source }
    foreach ($candidate in $Candidates) {
        if ($candidate -and (Test-Path -LiteralPath $candidate)) {
            return (Resolve-Path -LiteralPath $candidate).Path
        }
    }
    return $null
}

function Update-SessionPath {
    $machinePath = [Environment]::GetEnvironmentVariable("Path", "Machine")
    $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
    $parts = @()
    if ($machinePath) { $parts += $machinePath }
    if ($userPath) { $parts += $userPath }
    if ($parts.Count -gt 0) { $env:PATH = $parts -join ";" }
}

function Invoke-Capture {
    <# Run a native command and return its output lines and exit code without
       letting stderr or a non-zero exit stop the caller. #>
    param(
        [string]$Exe,
        [string[]]$Arguments = @()
    )
    $previous = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $output = @(& $Exe @Arguments 2>$null)
        $code = $LASTEXITCODE
    }
    catch {
        $output = @()
        $code = 1
    }
    finally {
        $ErrorActionPreference = $previous
    }
    return @{ Output = $output; ExitCode = $code }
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
        Fail "$Label (exit code $code)." "Fix the error above and run the command again."
    }
}

function Confirm-Install {
    param([string]$Question)
    $answer = Read-Host "$Question [Y/n]"
    if ($answer -match '^\s*(n|no)\s*$') { return $false }
    return $true
}

function Test-PortFree {
    param([int]$Port)
    $listener = New-Object System.Net.Sockets.TcpListener([System.Net.IPAddress]::Loopback, $Port)
    try { $listener.Start(); return $true }
    catch { return $false }
    finally { try { $listener.Stop() } catch { } }
}

function Get-FreePort {
    param([int]$Preferred = 0)
    if ($Preferred -gt 0 -and (Test-PortFree -Port $Preferred)) { return $Preferred }
    $listener = New-Object System.Net.Sockets.TcpListener([System.Net.IPAddress]::Loopback, 0)
    try {
        $listener.Start()
        return ([System.Net.IPEndPoint]$listener.LocalEndpoint).Port
    }
    finally { try { $listener.Stop() } catch { } }
}

function Get-PortOwnerText {
    param([int]$Port)
    try {
        $connections = @(Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction Stop)
        if ($connections.Count -eq 0) { return "" }
        $owners = @()
        foreach ($connection in $connections) {
            $proc = Get-Process -Id $connection.OwningProcess -ErrorAction SilentlyContinue
            if ($proc) { $owners += "PID $($connection.OwningProcess) ($($proc.ProcessName))" }
            else { $owners += "PID $($connection.OwningProcess)" }
        }
        return (($owners | Select-Object -Unique) -join ", ")
    }
    catch {
        return ""
    }
}

function Invoke-WebResult {
    <# Return Status, Body and Error for one HTTP request. HTTP error statuses
       are returned normally so callers can inspect the API error envelope. #>
    param(
        [string]$Uri,
        [int]$TimeoutSeconds = 10
    )
    try {
        $response = Invoke-WebRequest -Uri $Uri -UseBasicParsing -TimeoutSec $TimeoutSeconds
        return @{ Status = [int]$response.StatusCode; Body = [string]$response.Content; Error = "" }
    }
    catch {
        $response = $_.Exception.Response
        if (-not $response) {
            return @{ Status = 0; Body = ""; Error = "$($_.Exception.Message)" }
        }
        $body = $_.ErrorDetails.Message
        if (-not $body) {
            try {
                $reader = New-Object System.IO.StreamReader($response.GetResponseStream())
                $body = $reader.ReadToEnd()
                $reader.Dispose()
            }
            catch { $body = "" }
        }
        $status = 0
        try { $status = [int]$response.StatusCode } catch { $status = 0 }
        return @{ Status = $status; Body = [string]$body; Error = "" }
    }
}

function Wait-ForHttp {
    param(
        [string]$Uri,
        [int]$TimeoutSeconds,
        [System.Diagnostics.Process]$Process = $null,
        [scriptblock]$Accept = { param($Result) return ($Result.Status -ge 200 -and $Result.Status -lt 400) }
    )
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    $last = @{ Status = 0; Body = ""; Error = "" }
    while ((Get-Date) -lt $deadline) {
        if ($Process) {
            $Process.Refresh()
            if ($Process.HasExited) {
                return @{
                    Ok = $false
                    Status = 0
                    Body = ""
                    Error = "process exited with code $($Process.ExitCode)"
                }
            }
        }
        $last = Invoke-WebResult -Uri $Uri -TimeoutSeconds 3
        if (& $Accept $last) {
            return @{ Ok = $true; Status = $last.Status; Body = $last.Body; Error = "" }
        }
        Start-Sleep -Milliseconds 500
    }
    $message = "timed out after $TimeoutSeconds s"
    if ($last.Error) { $message = "$message ($($last.Error))" }
    return @{ Ok = $false; Status = 0; Body = ""; Error = $message }
}

function Write-LogTail {
    param(
        [string]$Path,
        [int]$Lines = 20
    )
    if (-not (Test-Path -LiteralPath $Path)) { return }
    Write-Host "  --- last lines of $Path ---" -ForegroundColor DarkGray
    Get-Content -LiteralPath $Path -Tail $Lines -ErrorAction SilentlyContinue |
        ForEach-Object { Write-Host "  $_" }
}

function Get-LauncherPaths {
    param([string]$RepoRoot)
    $dir = Join-Path $RepoRoot "logs\launcher"
    return @{
        Dir = $dir
        State = (Join-Path $dir "state.json")
        ApiOut = (Join-Path $dir "api.out.log")
        ApiErr = (Join-Path $dir "api.err.log")
        WebOut = (Join-Path $dir "web.out.log")
        WebErr = (Join-Path $dir "web.err.log")
    }
}

function Read-LauncherState {
    param([string]$Path)
    if (-not (Test-Path -LiteralPath $Path)) { return $null }
    try {
        $raw = Get-Content -LiteralPath $Path -Raw -ErrorAction Stop
        if (-not $raw) { return $null }
        return ($raw | ConvertFrom-Json)
    }
    catch {
        return $null
    }
}

function Write-LauncherState {
    param([string]$Path, $State)
    Write-Utf8File -Path $Path -Text ($State | ConvertTo-Json -Depth 5)
}

function Get-ProcessStartTicks {
    param([System.Diagnostics.Process]$Process)
    try { return $Process.StartTime.ToUniversalTime().Ticks.ToString() }
    catch { return "" }
}

function Test-RecordedProcess {
    <# True only when the recorded PID still belongs to the process that was
       started by the launcher. A reused PID has a different start time. #>
    param($Record)
    if (-not $Record) { return $false }
    $pidValue = 0
    $ticksWanted = ""
    try {
        $pidValue = [int]$Record.pid
        $ticksWanted = [string]$Record.start_ticks
    }
    catch {
        return $false
    }
    if ($pidValue -le 0 -or -not $ticksWanted) { return $false }
    $proc = Get-Process -Id $pidValue -ErrorAction SilentlyContinue
    if (-not $proc) { return $false }
    $ticks = ""
    try { $ticks = $proc.StartTime.ToUniversalTime().Ticks.ToString() }
    catch { return $false }
    return ($ticks -eq $ticksWanted)
}

function Get-CommandLineForProcess {
    param([int]$ProcessId)
    try {
        $cim = Get-CimInstance Win32_Process -Filter "ProcessId = $ProcessId" -ErrorAction Stop
        if ($cim) { return [string]$cim.CommandLine }
    }
    catch { }
    return ""
}

function Get-ExecutableForProcess {
    param([int]$ProcessId)
    try {
        $cim = Get-CimInstance Win32_Process -Filter "ProcessId = $ProcessId" -ErrorAction Stop
        if ($cim) { return [string]$cim.ExecutablePath }
    }
    catch { }
    return ""
}

function Test-OwnedProcess {
    <# Verify the recorded PID, its start time, executable and command line
       before the launcher stops anything. #>
    param($Record, [string]$Kind)
    if (-not (Test-RecordedProcess -Record $Record)) { return $false }
    $pidValue = [int]$Record.pid
    $expectedExe = ""
    try { $expectedExe = [string]$Record.executable } catch { $expectedExe = "" }
    $actualExe = Get-ExecutableForProcess -ProcessId $pidValue
    if ($expectedExe -and $actualExe -and
        ($actualExe.ToLowerInvariant() -ne $expectedExe.ToLowerInvariant())) {
        return $false
    }
    $cmd = Get-CommandLineForProcess -ProcessId $pidValue
    if (-not $cmd) { return $false }
    if ($Kind -eq "api") {
        return ($cmd -match 'uvicorn' -and $cmd -match 'degeneric_api\.main:app')
    }
    if ($Kind -eq "web") {
        return ($cmd -match 'run\s+dev' -or $cmd -match 'next\s+dev')
    }
    return $false
}

function Stop-OwnedProcessTree {
    param($Record, [string]$Kind)
    if (-not (Test-OwnedProcess -Record $Record -Kind $Kind)) { return $false }
    $pidValue = [int]$Record.pid
    try {
        & taskkill.exe /PID $pidValue /T /F 2>&1 | Out-Null
    }
    catch { }
    $deadline = (Get-Date).AddSeconds(5)
    while ((Get-Date) -lt $deadline) {
        if (-not (Get-Process -Id $pidValue -ErrorAction SilentlyContinue)) { return $true }
        Start-Sleep -Milliseconds 200
    }
    return (-not (Get-Process -Id $pidValue -ErrorAction SilentlyContinue))
}

function Get-DegenericDesktopDir {
    if ($env:DEGENERIC_DESKTOP_DIR -and $env:DEGENERIC_DESKTOP_DIR.Trim()) {
        return [System.IO.Path]::GetFullPath($env:DEGENERIC_DESKTOP_DIR.Trim())
    }
    $desktop = [Environment]::GetFolderPath("Desktop")
    if (-not $desktop -or -not $desktop.Trim()) {
        if (-not $env:USERPROFILE) { throw "The current user's Desktop folder was not found." }
        $desktop = Join-Path $env:USERPROFILE "Desktop"
    }
    return [System.IO.Path]::GetFullPath($desktop)
}

function New-DegenericDesktopShortcut {
    <# Create the current user's "Open Degeneric" desktop shortcut. The shortcut
       runs open.ps1 without administrator rights and quotes the script path
       so installation folders with spaces work. #>
    param([string]$RepoRoot)
    $openScript = Join-Path $RepoRoot "scripts\launcher\open.ps1"
    if (-not (Test-Path -LiteralPath $openScript)) {
        throw "The launcher helper was not found at $openScript."
    }
    $desktopDir = Get-DegenericDesktopDir
    if (-not (Test-Path -LiteralPath $desktopDir)) {
        New-Item -ItemType Directory -Force -Path $desktopDir | Out-Null
    }
    $shortcutPath = Join-Path $desktopDir "Open Degeneric.lnk"
    $psExe = Join-Path $PSHOME "powershell.exe"
    if (-not (Test-Path -LiteralPath $psExe)) { $psExe = Join-Path $PSHOME "pwsh.exe" }
    if (-not (Test-Path -LiteralPath $psExe)) { $psExe = "powershell.exe" }
    $arguments = '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "' + $openScript + '"'
    $shell = $null
    try {
        $shell = New-Object -ComObject WScript.Shell
        $shortcut = $shell.CreateShortcut($shortcutPath)
        $shortcut.TargetPath = $psExe
        $shortcut.Arguments = $arguments
        $shortcut.WorkingDirectory = $RepoRoot
        $shortcut.Description = "Open Degeneric"
        $shortcut.Save()
    }
    finally {
        if ($shell) {
            try { [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($shell) } catch { }
        }
    }
    if (-not (Test-Path -LiteralPath $shortcutPath)) {
        throw "The desktop shortcut was not created at $shortcutPath."
    }
    return $shortcutPath
}

function Test-BrowserInstall {
    param(
        [string]$PythonExe,
        [string]$ScriptPath
    )
    if (-not (Test-Path -LiteralPath $PythonExe)) {
        return @{ Ok = $false; Version = ""; Error = "Python environment is missing."; Executable = "" }
    }
    if (-not (Test-Path -LiteralPath $ScriptPath)) {
        return @{ Ok = $false; Version = ""; Error = "Browser check script is missing."; Executable = "" }
    }
    $result = Invoke-Capture -Exe $PythonExe -Arguments @($ScriptPath)
    $text = ($result.Output -join "`n").Trim()
    if (-not $text) {
        return @{
            Ok = $false
            Version = ""
            Error = "browser check exited with code $($result.ExitCode)"
            Executable = ""
        }
    }
    try {
        $parsed = $text | ConvertFrom-Json
        return @{
            Ok = [bool]$parsed.ok
            Version = [string]$parsed.version
            Error = [string]$parsed.error
            Executable = [string]$parsed.executable_path
        }
    }
    catch {
        return @{ Ok = $false; Version = ""; Error = $text; Executable = "" }
    }
}
