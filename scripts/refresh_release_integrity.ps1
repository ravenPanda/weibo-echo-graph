[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $PSCommandPath)
$excluded = @('MANIFEST.json', 'checksums.sha256')
$files = @(Get-ChildItem -LiteralPath $root -Recurse -File -Force | Where-Object {
    $relative = [System.IO.Path]::GetRelativePath($root, $_.FullName).Replace('\','/')
    $excluded -notcontains $relative -and -not $relative.StartsWith('.git/', [System.StringComparison]::Ordinal)
} | Sort-Object FullName)

$entries = foreach ($file in $files) {
    if (($file.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) { throw "Reparse point blocked: $($file.FullName)" }
    $relative = [System.IO.Path]::GetRelativePath($root, $file.FullName).Replace('\','/')
    if ($relative.Contains('..') -or $relative.StartsWith('/')) { throw "Unsafe relative path: $relative" }
    [ordered]@{
        path = $relative
        bytes = [int64]$file.Length
        sha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath $file.FullName).Hash.ToLowerInvariant()
    }
}
$totalBytes = [int64]0
foreach ($entry in $entries) { $totalBytes += [int64]$entry.bytes }
$manifest = [ordered]@{
    schema_version = 1
    package = 'weibo-echo-graph'
    version = '1.0.0'
    generated_at = '2026-08-19T00:00:00Z'
    hash_algorithm = 'SHA-256'
    integrity_scope = 'all regular payload files except MANIFEST.json and checksums.sha256'
    file_count = $entries.Count
    total_bytes = $totalBytes
    files = @($entries)
}
[System.IO.File]::WriteAllText((Join-Path $root 'MANIFEST.json'), (($manifest | ConvertTo-Json -Depth 8) + "`n"), [System.Text.UTF8Encoding]::new($false))
$checksumLines = foreach ($entry in $entries) { "$($entry.sha256)  $($entry.path)" }
$manifestHash = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $root 'MANIFEST.json')).Hash.ToLowerInvariant()
$checksumLines += "$manifestHash  MANIFEST.json"
[System.IO.File]::WriteAllText((Join-Path $root 'checksums.sha256'), (($checksumLines -join "`n") + "`n"), [System.Text.UTF8Encoding]::new($false))
"INTEGRITY_REFRESHED files=$($entries.Count) bytes=$($manifest.total_bytes) manifest=$manifestHash"
