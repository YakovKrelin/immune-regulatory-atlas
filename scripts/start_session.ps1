param(
    [string[]]$CoverageTargets = @("hypothesis_engine_v0_1", "bioos")
)

$ErrorActionPreference = "Stop"
Set-Location -LiteralPath "C:\Users\Yakov Krelin\Documents\Immune Regulatory Atlas"

$venvPython = Join-Path "C:\Users\Yakov Krelin\Documents\Immune Regulatory Atlas" ".venv\Scripts\python.exe"
$python = if (Test-Path -LiteralPath $venvPython) { $venvPython } else { (Get-Command python).Source }

Write-Output "=== 1. Git Status & Last Commit ==="
git status -s
git log -n 1 --stat

Write-Output "=== 2. Run Pytest ==="
$env:PYTHONPATH = Join-Path "C:\Users\Yakov Krelin\Documents\Immune Regulatory Atlas" "src"
try {
    & $python -m pytest -q
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }

    if ($CoverageTargets.Count -gt 0) {
        Write-Output "=== 3. Coverage Check (100% required) ==="
        $includeFilter = $CoverageTargets -join ","
        & $python -m coverage erase
        & $python -m coverage run -m pytest -q
        if ($LASTEXITCODE -ne 0) {
            exit $LASTEXITCODE
        }
        & $python -m coverage report --include="$includeFilter" --fail-under=100
        if ($LASTEXITCODE -ne 0) {
            exit $LASTEXITCODE
        }
    }
}
finally {
    if (Test-Path Env:PYTHONPATH) {
        Remove-Item Env:PYTHONPATH
    }
    if (Test-Path ".coverage") {
        Remove-Item ".coverage" -Force
    }
}

Write-Output "=== 4. Final Status ==="
git status -s