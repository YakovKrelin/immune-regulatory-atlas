Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$repoRoot = (git rev-parse --show-toplevel).Trim()
if (-not $repoRoot) { throw "Unable to determine git repository root." }
$staged = @(git diff --cached --name-only --diff-filter=ACMR)
if ($staged.Count -eq 0) { exit 0 }

$assertScript = Join-Path $repoRoot 'Assert-IraPreCommit.ps1'
if (-not (Test-Path -LiteralPath $assertScript)) {
    throw "Pre-commit failed: missing '$assertScript'."
}

Write-Host "[pre-commit] Running Assert-IraPreCommit.ps1 (-StrictPartialStaging)..."
& powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $assertScript -RepoRoot $repoRoot -StrictPartialStaging
if ($LASTEXITCODE -ne 0) {
    throw "Pre-commit failed: Assert-IraPreCommit.ps1 exited with code $LASTEXITCODE."
}

$v121Patterns = @(
    '^RUN_V121_FULL_AUDIT\.ps1$'
    '^v121_.*\.ps1$'
    '^v121_contract/'
    '^scripts/verify_v121_contract\.ps1$'
    '^\.github/workflows/bioos-ci\.yml$'
)

$matchesV121 = $false
foreach ($file in $staged) {
    $norm = ($file -replace '\\', '/').TrimStart('./')
    foreach ($pat in $v121Patterns) {
        if ($norm -match $pat) { $matchesV121 = $true; break }
    }
    if ($matchesV121) { break }
}

if (-not $matchesV121) { exit 0 }

$verifier = Join-Path $repoRoot 'scripts\verify_v121_contract.ps1'
if (-not (Test-Path -LiteralPath $verifier)) { throw "Pre-commit failed: missing '$verifier'." }

Write-Host "[pre-commit] Staged V121 changes detected; running scripts/verify_v121_contract.ps1..."
& $verifier -ProjectRoot $repoRoot
if ($LASTEXITCODE -ne 0) {
    throw "Pre-commit failed: scripts/verify_v121_contract.ps1 exited with code $LASTEXITCODE."
}
