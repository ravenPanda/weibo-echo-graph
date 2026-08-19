[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory)]
    [ValidateSet('Codex', 'Custom')]
    [string]$TargetPlatform,

    [string]$DestinationRoot
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Assert-NoReparsePoint {
    param([Parameter(Mandatory)][string]$PathToCheck)
    $candidate = [System.IO.Path]::GetFullPath($PathToCheck)
    while ($candidate) {
        if (Test-Path -LiteralPath $candidate) {
            $item = Get-Item -LiteralPath $candidate -Force
            if (($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
                throw "Refusing reparse/symlink/junction path: $candidate"
            }
        }
        $parent = [System.IO.Directory]::GetParent($candidate)
        if ($null -eq $parent) { break }
        $candidate = $parent.FullName
    }
}

$packageRoot = Split-Path -Parent $PSCommandPath
$sourceSkill = Join-Path $packageRoot 'skills\weibo-echo-graph'
$manifestPath = Join-Path $packageRoot 'MANIFEST.json'
if (-not (Test-Path -LiteralPath $sourceSkill -PathType Container)) { throw 'Skill source is missing' }
if (-not (Test-Path -LiteralPath $manifestPath -PathType Leaf)) { throw 'MANIFEST.json is missing' }

if ($TargetPlatform -eq 'Codex') {
    if ($DestinationRoot) { throw 'Do not combine -TargetPlatform Codex with -DestinationRoot' }
    $DestinationRoot = Join-Path ([Environment]::GetFolderPath('UserProfile')) '.codex\skills'
} elseif ([string]::IsNullOrWhiteSpace($DestinationRoot)) {
    throw '-DestinationRoot is required for Custom'
}

$destinationRootFull = [System.IO.Path]::GetFullPath($DestinationRoot)
$target = Join-Path $destinationRootFull 'weibo-echo-graph'
Assert-NoReparsePoint -PathToCheck $packageRoot
Assert-NoReparsePoint -PathToCheck $destinationRootFull
Assert-NoReparsePoint -PathToCheck $target

$manifest = Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
$prefix = 'skills/weibo-echo-graph/'
$expected = @($manifest.files | Where-Object { $_.path.StartsWith($prefix, [System.StringComparison]::Ordinal) })
if ($expected.Count -lt 1) { throw 'Manifest has no Skill files' }

foreach ($entry in $expected) {
    $relative = $entry.path.Substring($prefix.Length) -replace '/', '\'
    $path = Join-Path $sourceSkill $relative
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "Missing source file: $($entry.path)" }
    $item = Get-Item -LiteralPath $path -Force
    if (($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) { throw "Source contains reparse point: $($entry.path)" }
    if ($item.Length -ne [int64]$entry.bytes) { throw "Source size mismatch: $($entry.path)" }
    $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash.ToLowerInvariant()
    if ($hash -ne $entry.sha256) { throw "Source hash mismatch: $($entry.path)" }
}

if (Test-Path -LiteralPath $target) { throw "Target already exists; refusing overwrite: $target" }

if ($PSCmdlet.ShouldProcess($target, 'Install verified EchoGraph Skill')) {
    New-Item -ItemType Directory -Path $destinationRootFull -Force | Out-Null
    Assert-NoReparsePoint -PathToCheck $destinationRootFull
    Copy-Item -LiteralPath $sourceSkill -Destination $target -Recurse
    Assert-NoReparsePoint -PathToCheck $target
    $installed = Get-ChildItem -LiteralPath $target -Recurse -File
    if ($installed.Count -ne $expected.Count) { throw 'Installed file count mismatch' }
    foreach ($entry in $expected) {
        $relative = $entry.path.Substring($prefix.Length) -replace '/', '\'
        $path = Join-Path $target $relative
        $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash.ToLowerInvariant()
        if ($hash -ne $entry.sha256) { throw "Installed hash mismatch: $($entry.path)" }
    }
    "INSTALLED_AND_HASH_VERIFIED target=$target files=$($installed.Count)"
} else {
    "DRY_RUN_NO_CHANGES target=$target files=$($expected.Count)"
}

