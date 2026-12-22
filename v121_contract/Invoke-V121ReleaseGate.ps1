[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    Write-Host "[1/4] Repository gate (vectors + provenance reconciliation)..."
    python -I .\v121_contract\verify_repo_gate.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "[2/4] Canonical AST golden check (128/128 + single body)..."
    & .\v121_contract\Invoke-ScoringContractGolden.ps1 `
        -VectorsPath ".\v121_contract\golden_vectors_v121.json" `
        -ScriptPath @(".\v121_contract\ScoringContract.V121.Canonical.ps1") `
        -RequireSingleBody | Out-Null
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "[3/4] Negative JSON Schema 2020-12 tests..."
    python -I .\v121_contract\test_schema_negative.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "[4/4] Relational provenance export..."
    python -I .\v121_contract\export_provenance_v121.py .\v121_contract
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "ALL AUTOMATED V121.1 GATES PASSED."
}
finally {
    Pop-Location
}
