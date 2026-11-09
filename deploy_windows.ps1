<#
.SYNOPSIS
    Deploy DealHunter as a Windows Scheduled Task

.DESCRIPTION
    Creates a Windows Task Scheduler task to run DealHunter continuously.
    The task runs on system boot and when the system is idle.

.PARAMETER TaskName
    Name of the scheduled task (default: DealHunter)

.PARAMETER EmailUser
    Gmail username for email notifications

.PARAMETER EmailPass
    Gmail app password for email notifications

.PARAMETER EmailTo
    Destination email address for notifications

.PARAMETER PythonPath
    Path to Python executable (default: auto-detect)

.EXAMPLE
    .\deploy_windows.ps1 -EmailUser "me@gmail.com" -EmailPass "apppassword" -EmailTo "alerts@gmail.com"

.EXAMPLE
    .\deploy_windows.ps1 -Action Remove

.EXAMPLE
    .\deploy_windows.ps1 -Action Status
#>

param(
    [Parameter(Mandatory=$false)]
    [string]$Action = "Install",

    [Parameter(Mandatory=$false)]
    [string]$TaskName = "DealHunter",

    [Parameter(Mandatory=$false)]
    [string]$EmailUser,

    [Parameter(Mandatory=$false)]
    [string]$EmailPass,

    [Parameter(Mandatory=$false)]
    [string]$EmailTo,

    [Parameter(Mandatory=$false)]
    [string]$PythonPath
)

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$deployScript = Join-Path $scriptDir "deploy_windows.py"

if (-not (Test-Path $deployScript)) {
    Write-Error "Deployment script not found: $deployScript"
    exit 1
}

# Auto-detect Python if not provided
if (-not $PythonPath) {
    # Get all python executables and prefer non-WindowsApps
    $pythonPaths = @(where.exe python 2>$null)
    foreach ($p in $pythonPaths) {
        if ($p -notlike "*WindowsApps*") {
            $PythonPath = $p
            break
        }
    }
    if (-not $PythonPath) {
        $pythonPaths = @(where.exe python3 2>$null)
        foreach ($p in $pythonPaths) {
            if ($p -notlike "*WindowsApps*") {
                $PythonPath = $p
                break
            }
        }
    }
    if (-not $PythonPath) {
        $PythonPath = (Get-Command py -ErrorAction SilentlyContinue).Source
    }
    if (-not $PythonPath) {
        Write-Error "Python not found in PATH. Please specify -PythonPath"
        exit 1
    }
}

Write-Host "Using Python: $PythonPath"
Write-Host "Project directory: $projectDir"

$args = @($deployScript, $Action.ToLower(), "--name", $TaskName)

if ($EmailUser) { $args += "--email-user", $EmailUser }
if ($EmailPass) { $args += "--email-pass", $EmailPass }
if ($EmailTo) { $args += "--email-to", $EmailTo }

& $PythonPath $args

if ($LASTEXITCODE -eq 0) {
    Write-Host "`nDeployment completed successfully!" -ForegroundColor Green
} else {
    Write-Error "`nDeployment failed!"
    exit $LASTEXITCODE
}