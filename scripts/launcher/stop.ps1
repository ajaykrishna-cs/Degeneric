#requires -Version 5.1
<#
.SYNOPSIS
    Stop the local Degeneric processes started by start.ps1.

.DESCRIPTION
    Run from PowerShell in the repository root:

        powershell -NoProfile -ExecutionPolicy Bypass -File scripts\launcher\stop.ps1

    Only processes recorded in logs\launcher\state.json are stopped. Each PID
    is checked against its recorded start time, executable and command line
    before it is stopped, so unrelated Node.js or Python processes are never
    touched.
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

if (-not $state) {
    Write-Host "Degeneric is not running (no launcher state file)."
    exit 0
}

Write-Step "Stop Degeneric"

$entries = @(
    @{ Kind = "api"; Name = "FastAPI backend"; Record = $state.api },
    @{ Kind = "web"; Name = "Next.js frontend"; Record = $state.web }
)

$stoppedAny = $false
$failed = $false
foreach ($entry in $entries) {
    $record = $entry.Record
    if (-not (Test-RecordedProcess -Record $record)) {
        Write-Host "  $($entry.Name): already stopped"
        continue
    }
    if (-not (Test-OwnedProcess -Record $record -Kind $entry.Kind)) {
        Write-Host "  $($entry.Name): PID $($record.pid) is not the recorded Degeneric process; not stopped." -ForegroundColor Yellow
        continue
    }
    if (Stop-OwnedProcessTree -Record $record -Kind $entry.Kind) {
        Write-Host "  stopped $($entry.Name) (PID $($record.pid))" -ForegroundColor Green
        $stoppedAny = $true
    }
    else {
        Write-Host "  failed to stop $($entry.Name) (PID $($record.pid))" -ForegroundColor Red
        $failed = $true
    }
}

if ($failed) {
    Write-Host "Some recorded processes could not be stopped. The state file was kept." -ForegroundColor Yellow
    exit 1
}

Remove-Item -LiteralPath $paths.State -Force -ErrorAction SilentlyContinue
if ($stoppedAny) {
    Write-Host "Degeneric stopped." -ForegroundColor Green
}
else {
    Write-Host "Degeneric was not running. Stale state file removed."
}
exit 0
