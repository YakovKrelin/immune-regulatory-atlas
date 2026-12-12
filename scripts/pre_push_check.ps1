Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
if ([string]::IsNullOrWhiteSpace($repoRoot)) {
    $repoRoot = "C:\Users\Yakov Krelin\Documents\Immune Regulatory Atlas"
}

Set-Location -LiteralPath $repoRoot

$venvPy = Join-Path $repoRoot ".venv\Scripts\python.exe"
$pyCmd = if (Test-Path -LiteralPath $venvPy -PathType Leaf) {
    $venvPy
} else {
    (Get-Command python -ErrorAction Stop).Source
}

$env:PYTHONPATH = "$repoRoot\src;$repoRoot"

"=== Pre-Push Check: Running Pytest Suites ==="
$testTargets = @(
    "tests\test_workspace_csv_tsv_ingestion.py",
    "tests\test_bio_regression_and_replay.py",
    "tests\test_workspace_api.py"
) | Where-Object { Test-Path -LiteralPath (Join-Path $repoRoot $_) -PathType Leaf }

if (@($testTargets).Count -gt 0) {
    & $pyCmd -m pytest @testTargets -v
    if ($LASTEXITCODE -ne 0) {
        throw "Pytest verification failed with exit code $LASTEXITCODE."
    }
} else {
    & $pyCmd -m pytest -v
    if ($LASTEXITCODE -ne 0) {
        throw "Pytest verification failed with exit code $LASTEXITCODE."
    }
}

$webPackageJson = Join-Path $repoRoot "web\package.json"
if (Test-Path -LiteralPath $webPackageJson -PathType Leaf) {
    $npmCmd = Get-Command npm -ErrorAction SilentlyContinue
    if ($null -ne $npmCmd) {
        "=== Pre-Push Check: Building Web Workspace ==="
        Push-Location -LiteralPath (Join-Path $repoRoot "web")
        try {
            & $npmCmd.Source run build
            if ($LASTEXITCODE -ne 0) {
                throw "Web build failed with exit code $LASTEXITCODE."
            }
        } finally {
            Pop-Location
        }
    }
}

"Pre-push verification succeeded."