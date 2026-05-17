param(
    [switch]$CodexOnly,
    [switch]$ClaudeOnly
)

$ErrorActionPreference = "Stop"

$skillRoot = Split-Path -Parent $PSScriptRoot
$repoRoot = Split-Path -Parent (Split-Path -Parent $skillRoot)

function Test-LlmWikiRoot {
    param([string]$Path)

    $requiredFiles = @("AGENTS.md", "index.md", "log.md")
    $requiredDirs = @("wiki", "sources", "skills")

    foreach ($file in $requiredFiles) {
        if (-not (Test-Path -LiteralPath (Join-Path $Path $file) -PathType Leaf)) {
            return $false
        }
    }

    foreach ($dir in $requiredDirs) {
        if (-not (Test-Path -LiteralPath (Join-Path $Path $dir) -PathType Container)) {
            return $false
        }
    }

    return $true
}

if (-not (Test-LlmWikiRoot -Path $repoRoot)) {
    throw "Run this script from the llm-wiki repository checkout."
}

if (-not $env:USERPROFILE) {
    throw "USERPROFILE is not set; cannot resolve Codex or Claude skill directories."
}

$targets = @()
if (-not $ClaudeOnly) {
    $targets += Join-Path $env:USERPROFILE ".codex\skills\llm-wiki"
}
if (-not $CodexOnly) {
    $targets += Join-Path $env:USERPROFILE ".claude\skills\llm-wiki"
}

foreach ($target in $targets) {
    $parent = Split-Path -Parent $target
    New-Item -ItemType Directory -Force -Path $parent | Out-Null
    New-Item -ItemType Directory -Force -Path $target | Out-Null

    Copy-Item -LiteralPath (Join-Path $skillRoot "SKILL.md") -Destination $target -Force

    $referencesTarget = Join-Path $target "references"
    New-Item -ItemType Directory -Force -Path $referencesTarget | Out-Null
    Get-ChildItem -LiteralPath (Join-Path $skillRoot "references") | ForEach-Object {
        Copy-Item -LiteralPath $_.FullName -Destination $referencesTarget -Recurse -Force
    }

    $scriptsTarget = Join-Path $target "scripts"
    New-Item -ItemType Directory -Force -Path $scriptsTarget | Out-Null
    Get-ChildItem -LiteralPath (Join-Path $skillRoot "scripts") | ForEach-Object {
        Copy-Item -LiteralPath $_.FullName -Destination $scriptsTarget -Recurse -Force
    }

    Write-Host "Installed llm-wiki skill to $target"
}
