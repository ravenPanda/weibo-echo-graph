[CmdletBinding()]
param([string]$OutputRoot)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$env:PYTHONDONTWRITEBYTECODE = '1'

$packageRoot = Split-Path -Parent $PSCommandPath
$skillRoot = Join-Path $packageRoot 'skills\weibo-echo-graph'
$pythonCommand = Get-Command python -ErrorAction Stop
$versionText = & $pythonCommand.Source -c "import sys; print('.'.join(map(str, sys.version_info[:3])))"
if ($LASTEXITCODE -ne 0) { throw 'Python could not start' }
$parts = $versionText.Trim().Split('.')
if ([int]$parts[0] -lt 3 -or ([int]$parts[0] -eq 3 -and [int]$parts[1] -lt 10)) { throw "Python 3.10+ required; found $versionText" }

if ([string]::IsNullOrWhiteSpace($OutputRoot)) {
    $OutputRoot = Join-Path ([System.IO.Path]::GetTempPath()) ("echograph-verify-" + [guid]::NewGuid().ToString('N'))
}
$runRoot = [System.IO.Path]::GetFullPath($OutputRoot)
if (Test-Path -LiteralPath $runRoot) {
    if ((Get-ChildItem -LiteralPath $runRoot -Force | Measure-Object).Count -gt 0) { throw 'OutputRoot must be new or empty' }
} else {
    New-Item -ItemType Directory -Path $runRoot | Out-Null
}

$selftestText = (& $pythonCommand.Source -B (Join-Path $skillRoot 'scripts\selftest.py')) -join "`n"
if ($LASTEXITCODE -ne 0) { throw 'Skill selftest failed' }
$selftest = $selftestText | ConvertFrom-Json
if ($selftest.status -ne 'PASS') { throw 'Skill selftest did not report PASS' }

$graphDir = Join-Path $runRoot 'graph'
$decisionDir = Join-Path $runRoot 'decision'
$outcomeDir = Join-Path $runRoot 'outcome'
& $pythonCommand.Source -B (Join-Path $skillRoot 'scripts\build_echo_graph.py') --input (Join-Path $skillRoot 'assets\synthetic-sample.json') --output-dir $graphDir
if ($LASTEXITCODE -ne 0) { throw 'Graph build failed' }
& $pythonCommand.Source -B (Join-Path $skillRoot 'scripts\record_human_decision.py') --graph (Join-Path $graphDir 'context-graph.json') --decision (Join-Path $skillRoot 'assets\synthetic-decision.json') --output-dir $decisionDir
if ($LASTEXITCODE -ne 0) { throw 'Decision recording failed' }
& $pythonCommand.Source -B (Join-Path $skillRoot 'scripts\record_experiment_outcome.py') --experiment-card (Join-Path $decisionDir 'experiment-card.json') --outcome (Join-Path $skillRoot 'assets\synthetic-outcome.json') --output-dir $outcomeDir
if ($LASTEXITCODE -ne 0) { throw 'Outcome recording failed' }

$graph = Get-Content -LiteralPath (Join-Path $graphDir 'context-graph.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$experiment = Get-Content -LiteralPath (Join-Path $decisionDir 'experiment-card.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$outcomeReceipt = Get-Content -LiteralPath (Join-Path $outcomeDir 'experiment-outcome-receipt.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$learning = Get-Content -LiteralPath (Join-Path $outcomeDir 'learning-card.json') -Raw -Encoding UTF8 | ConvertFrom-Json
if ($graph.status -ne 'READY_FOR_HUMAN_REVIEW') { throw 'Unexpected graph status' }
if ($experiment.status -ne 'HUMAN_APPROVED_LOCAL_DRAFT') { throw 'Unexpected experiment status' }
if ($learning.status -ne 'LOCAL_LEARNING_CARD') { throw 'Unexpected learning status' }
if ($experiment.publication_authorized -ne $false -or $outcomeReceipt.publication_authorized -ne $false) { throw 'Publication boundary failed' }
if ($experiment.platform_write_operations -ne 0 -or $outcomeReceipt.platform_write_operations -ne 0) { throw 'Platform write boundary failed' }
if ($outcomeReceipt.causal_claim_authorized -ne $false) { throw 'Causal boundary failed' }

$receipt = [ordered]@{
    schema_version = 1
    product = 'EchoGraph 回声增长图谱'
    evidence_mode = 'synthetic'
    status = 'PASS'
    python_version = $versionText.Trim()
    selftest_count = [int]$selftest.tests
    graph_status = $graph.status
    graph_sha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $graphDir 'context-graph.json')).Hash.ToLowerInvariant()
    experiment_status = $experiment.status
    learning_status = $learning.status
    publication_authorized = $false
    platform_write_operations = 0
    causal_claim_authorized = $false
    output_root = $runRoot
    limits = @('synthetic_only','no_live_weibo','no_platform_write','not_effectiveness_proof','not_security_certification')
}
$receiptPath = Join-Path $runRoot 'verification-receipt.json'
[System.IO.File]::WriteAllText($receiptPath, (($receipt | ConvertTo-Json -Depth 8) + "`n"), [System.Text.UTF8Encoding]::new($false))
"ECHOGRAPH_SYNTHETIC_VERIFICATION_PASS tests=$($selftest.tests) receipt=$receiptPath"

