$ErrorActionPreference = 'Stop'
$repoRoot = (git -C (Get-Location).Path rev-parse --show-toplevel).Trim()

# --- Job 1: web-build ---
Write-Host "[1/2] Running web-build..." -ForegroundColor Cyan
$webDir = Join-Path $repoRoot 'web'

Push-Location $webDir
try {
  node -v
  npm -v

  if (-not (Test-Path -LiteralPath (Join-Path $webDir 'package-lock.json'))) {
    throw "Missing web/package-lock.json; run 'npm install' or commit the lockfile first."
  }

  npm ci
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

  npx tsc --noEmit
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

  npm run build
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally {
  Pop-Location
}

# --- Job 2: ira-audit-gates ---
Write-Host "[2/2] Running ira-audit-gates..." -ForegroundColor Cyan

& powershell -NoProfile -ExecutionPolicy Bypass `
  -File (Join-Path $repoRoot 'Assert-IraPreCommit.ps1') `
  -RepoRoot $repoRoot `
  -StrictPartialStaging
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& powershell -NoProfile -ExecutionPolicy Bypass `
  -File (Join-Path $repoRoot 'Test-IraKnowledgeCore.ps1')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[PASS] All IRA CI checks succeeded." -ForegroundColor Green
