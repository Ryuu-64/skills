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

function Resolve-ExistingDirectory {
    param(
        [Parameter(Mandatory = $true)]
        [string] $Path,
        [Parameter(Mandatory = $true)]
        [string] $Label
    )

    if (-not (Test-Path -LiteralPath $Path -PathType Container)) {
        throw "$Label does not exist or is not a directory: $Path"
    }

    return (Resolve-Path -LiteralPath $Path).Path
}

function Get-SkillDirectories {
    param([Parameter(Mandatory = $true)][string] $Root)

    Get-ChildItem -LiteralPath $Root -Directory -Force |
        Where-Object {
            -not $_.Name.StartsWith(".") -and
            (Test-Path -LiteralPath (Join-Path $_.FullName "SKILL.md") -PathType Leaf)
        } |
        Sort-Object Name
}

function Get-DirectoryFingerprint {
    param([Parameter(Mandatory = $true)][string] $Path)

    $files = Get-ChildItem -LiteralPath $Path -File -Recurse -Force |
        Where-Object { $_.FullName -notmatch "\\.git\\" } |
        Sort-Object FullName

    $rows = foreach ($file in $files) {
        $relative = $file.FullName.Substring($Path.Length).TrimStart("\") -replace "\\", "/"
        $hash = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        "$relative`:$hash"
    }

    $bytes = [System.Text.Encoding]::UTF8.GetBytes(($rows -join "`n"))
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try {
        return ([System.BitConverter]::ToString($sha.ComputeHash($bytes))).Replace("-", "").ToLowerInvariant()
    }
    finally {
        $sha.Dispose()
    }
}

function New-Action {
    param(
        [string] $TargetRoot,
        [string] $Skill,
        [string] $Action,
        [string] $Reason,
        [string] $SourceFingerprint = "",
        [string] $TargetFingerprint = "",
        [string] $ArchivePath = ""
    )

    [pscustomobject]@{
        targetRoot = $TargetRoot
        skill = $Skill
        action = $Action
        reason = $Reason
        sourceFingerprint = $SourceFingerprint
        targetFingerprint = $TargetFingerprint
        archivePath = $ArchivePath
        applied = [bool]$Apply
    }
}

$resolvedSource = Resolve-ExistingDirectory -Path $SourceRoot -Label "SourceRoot"
$resolvedTargets = foreach ($target in $TargetRoot) {
    Resolve-ExistingDirectory -Path $target -Label "TargetRoot"
}

foreach ($target in $resolvedTargets) {
    if ($target -eq $resolvedSource) {
        throw "SourceRoot and TargetRoot must be different: $target"
    }
}

$preserveSet = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
foreach ($name in $PreserveSkill) {
    if (-not [string]::IsNullOrWhiteSpace($name)) {
        [void]$preserveSet.Add($name.Trim())
    }
}

$timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$sourceSkills = @{}
foreach ($skillDir in Get-SkillDirectories -Root $resolvedSource) {
    $sourceSkills[$skillDir.Name] = [pscustomobject]@{
        Path = $skillDir.FullName
        Fingerprint = Get-DirectoryFingerprint -Path $skillDir.FullName
    }
}

$results = New-Object System.Collections.Generic.List[object]

foreach ($target in $resolvedTargets) {
    $targetSkills = @{}
    foreach ($skillDir in Get-SkillDirectories -Root $target) {
        $targetSkills[$skillDir.Name] = [pscustomobject]@{
            Path = $skillDir.FullName
            Fingerprint = Get-DirectoryFingerprint -Path $skillDir.FullName
        }
    }

    foreach ($skillName in ($sourceSkills.Keys | Sort-Object)) {
        $sourceSkill = $sourceSkills[$skillName]
        $targetPath = Join-Path $target $skillName

        if (-not $targetSkills.ContainsKey($skillName)) {
            $results.Add((New-Action -TargetRoot $target -Skill $skillName -Action "missing" -Reason "source skill is absent from target" -SourceFingerprint $sourceSkill.Fingerprint))

            if ($Apply) {
                Copy-Item -LiteralPath $sourceSkill.Path -Destination $target -Recurse -Force
                $newFingerprint = Get-DirectoryFingerprint -Path $targetPath
                $results.Add((New-Action -TargetRoot $target -Skill $skillName -Action "synced" -Reason "copied missing source skill to target" -SourceFingerprint $sourceSkill.Fingerprint -TargetFingerprint $newFingerprint))
            }

            continue
        }

        $targetSkill = $targetSkills[$skillName]
        if ($sourceSkill.Fingerprint -eq $targetSkill.Fingerprint) {
            $results.Add((New-Action -TargetRoot $target -Skill $skillName -Action "synced" -Reason "target fingerprint matches source" -SourceFingerprint $sourceSkill.Fingerprint -TargetFingerprint $targetSkill.Fingerprint))
        }
        else {
            $results.Add((New-Action -TargetRoot $target -Skill $skillName -Action "mismatch" -Reason "target fingerprint differs from source" -SourceFingerprint $sourceSkill.Fingerprint -TargetFingerprint $targetSkill.Fingerprint))

            if ($Apply) {
                Remove-Item -LiteralPath $targetSkill.Path -Recurse -Force
                Copy-Item -LiteralPath $sourceSkill.Path -Destination $target -Recurse -Force
                $newFingerprint = Get-DirectoryFingerprint -Path $targetPath
                $results.Add((New-Action -TargetRoot $target -Skill $skillName -Action "synced" -Reason "replaced mismatched target with source skill" -SourceFingerprint $sourceSkill.Fingerprint -TargetFingerprint $newFingerprint))
            }
        }
    }

    foreach ($skillName in ($targetSkills.Keys | Sort-Object)) {
        if ($sourceSkills.ContainsKey($skillName)) {
            continue
        }

        $targetSkill = $targetSkills[$skillName]
        if ($preserveSet.Contains($skillName)) {
            $results.Add((New-Action -TargetRoot $target -Skill $skillName -Action "preserved" -Reason "target-only skill is explicitly preserved" -TargetFingerprint $targetSkill.Fingerprint))
            continue
        }

        $baseArchiveRoot = if ([string]::IsNullOrWhiteSpace($ArchiveRoot)) {
            Join-Path $target ".archived-source-skills"
        }
        else {
            $ArchiveRoot
        }

        $resolvedArchiveBase = if (Test-Path -LiteralPath $baseArchiveRoot -PathType Container) {
            (Resolve-Path -LiteralPath $baseArchiveRoot).Path
        }
        else {
            $baseArchiveRoot
        }
        $archiveDir = Join-Path $resolvedArchiveBase $timestamp
        $archivePath = Join-Path $archiveDir $skillName

        $results.Add((New-Action -TargetRoot $target -Skill $skillName -Action "extra" -Reason "target active skill is absent from source and not preserved" -TargetFingerprint $targetSkill.Fingerprint -ArchivePath $archivePath))

        if ($Apply) {
            New-Item -ItemType Directory -Path $archiveDir -Force | Out-Null
            Move-Item -LiteralPath $targetSkill.Path -Destination $archivePath
            $results.Add((New-Action -TargetRoot $target -Skill $skillName -Action "archived" -Reason "moved target-only active skill to archive" -TargetFingerprint $targetSkill.Fingerprint -ArchivePath $archivePath))
        }
    }
}

if ($AsJson) {
    $results | ConvertTo-Json -Depth 6
}
else {
    $results | Format-Table -AutoSize
}
