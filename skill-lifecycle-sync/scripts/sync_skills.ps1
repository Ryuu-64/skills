[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string] $SourceRoot,

    [Parameter(Mandatory = $true)]
    [string[]] $TargetRoot,

    [string[]] $PreserveSkill = @(),

    [string] $ArchiveRoot,

    [switch] $Apply,

    [switch] $AsJson
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$pythonExecutable = $null
$pythonArguments = @()

$pyLauncher = Get-Command py -ErrorAction SilentlyContinue
if ($null -ne $pyLauncher) {
    $pythonExecutable = $pyLauncher.Source
    $pythonArguments += "-3"
}
else {
    $pythonCommand = Get-Command python3 -ErrorAction SilentlyContinue
    if ($null -eq $pythonCommand) {
        $pythonCommand = Get-Command python -ErrorAction SilentlyContinue
    }
    if ($null -eq $pythonCommand) {
        throw "Python 3.9 or newer is required. Install Python and ensure py, python3, or python is on PATH."
    }
    $pythonExecutable = $pythonCommand.Source
}

$pythonScript = Join-Path $PSScriptRoot "sync_skills.py"
$pythonArguments += $pythonScript
$pythonArguments += @("--source-root", $SourceRoot)
foreach ($target in $TargetRoot) {
    $pythonArguments += @("--target-root", $target)
}
foreach ($skill in $PreserveSkill) {
    $pythonArguments += @("--preserve-skill", $skill)
}
if (-not [string]::IsNullOrWhiteSpace($ArchiveRoot)) {
    $pythonArguments += @("--archive-root", $ArchiveRoot)
}
if ($Apply) {
    $pythonArguments += "--apply"
}
if ($AsJson) {
    $pythonArguments += "--json"
}

& $pythonExecutable @pythonArguments
exit $LASTEXITCODE
