param(
    [switch]$Verify,
    [string]$Model
)

$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $PSScriptRoot
$python = Join-Path $project '.venv\Scripts\python.exe'
$previousKey = $env:ANTHROPIC_API_KEY
$previousModel = $env:BATCHPILOT_CLAUDE_MODEL_ID
if (-not $previousKey) {
    $keyPath = Join-Path $env:LOCALAPPDATA 'BatchPilot\claude-key.xml'
    if (-not (Test-Path -LiteralPath $keyPath -PathType Leaf)) {
        throw 'Set ANTHROPIC_API_KEY or save the key with Export-Clixml as shown in README.md.'
    }
    $secret = Import-Clixml -LiteralPath $keyPath
    if ($secret -isnot [System.Security.SecureString]) {
        throw 'The Claude key file must contain a Windows SecureString.'
    }
    $env:ANTHROPIC_API_KEY = [System.Net.NetworkCredential]::new('', $secret).Password
}
if ($Model) { $env:BATCHPILOT_CLAUDE_MODEL_ID = $Model }

Push-Location -LiteralPath $project
try {
    if ($Verify) {
        & $python -m scripts.smoke_local --provider claude
    } else {
        & $python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
    }
    $result = $LASTEXITCODE
} finally {
    $env:ANTHROPIC_API_KEY = $previousKey
    $env:BATCHPILOT_CLAUDE_MODEL_ID = $previousModel
    Pop-Location
}
exit $result
