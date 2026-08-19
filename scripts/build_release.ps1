[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $PSCommandPath)
$projectRoot = Split-Path -Parent (Split-Path -Parent $root)
$publicRoot = Join-Path $projectRoot 'public'
New-Item -ItemType Directory -Path $publicRoot -Force | Out-Null
& (Join-Path $root 'scripts\refresh_release_integrity.ps1')

$zipName = 'weibo-echo-graph-1.0.0.zip'
$zipPath = Join-Path $publicRoot $zipName
$tempPath = Join-Path $publicRoot ($zipName + '.tmp')
if (Test-Path -LiteralPath $tempPath) { Remove-Item -LiteralPath $tempPath -Force }
Add-Type -AssemblyName System.IO.Compression
$stream = [System.IO.File]::Open($tempPath, [System.IO.FileMode]::CreateNew, [System.IO.FileAccess]::ReadWrite, [System.IO.FileShare]::None)
try {
    $archive = [System.IO.Compression.ZipArchive]::new($stream, [System.IO.Compression.ZipArchiveMode]::Create, $true)
    try {
        $files = @(Get-ChildItem -LiteralPath $root -Recurse -File -Force | Where-Object {
            $relative = [System.IO.Path]::GetRelativePath($root, $_.FullName).Replace('\','/')
            -not $relative.StartsWith('.git/', [System.StringComparison]::Ordinal)
        } | Sort-Object FullName)
        foreach ($file in $files) {
            if (($file.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) { throw "Reparse point blocked: $($file.FullName)" }
            $relative = [System.IO.Path]::GetRelativePath($root, $file.FullName).Replace('\','/')
            $entry = $archive.CreateEntry("weibo-echo-graph/$relative", [System.IO.Compression.CompressionLevel]::Optimal)
            $entry.LastWriteTime = [DateTimeOffset]::Parse('2026-08-19T00:00:00Z')
            $input = [System.IO.File]::OpenRead($file.FullName)
            $output = $entry.Open()
            try { $input.CopyTo($output) } finally { $output.Dispose(); $input.Dispose() }
        }
    } finally { $archive.Dispose() }
} finally { $stream.Dispose() }
if (Test-Path -LiteralPath $zipPath) { Remove-Item -LiteralPath $zipPath -Force }
Move-Item -LiteralPath $tempPath -Destination $zipPath
$hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $zipPath).Hash.ToLowerInvariant()
[System.IO.File]::WriteAllText(($zipPath + '.sha256'), "$hash  $zipName`n", [System.Text.UTF8Encoding]::new($false))
"RELEASE_BUILT path=$zipPath bytes=$((Get-Item -LiteralPath $zipPath).Length) sha256=$hash"

