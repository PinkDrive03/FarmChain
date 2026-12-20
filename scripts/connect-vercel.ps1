param([ValidateSet('deploy', 'start', 'recover', 'status', 'stop')][string]$Action = 'deploy')
$ErrorActionPreference = 'Stop'
$farmChainRoot = Split-Path -Parent $PSScriptRoot
Push-Location -LiteralPath $farmChainRoot
try {
    & (Join-Path $farmChainRoot 'backend\.venv\Scripts\python.exe') -u (Join-Path $PSScriptRoot 'vercel-local.py') $Action
    if ($LASTEXITCODE -ne 0) { throw 'FarmChain Vercel connection failed. Read the error above.' }
} finally {
    Pop-Location
}
