[CmdletBinding()]
param(
  [string]$Message = 'chore(atlas): verify P1-P8 Crossref DOIs and 8+8 core gates',
  [string[]]$ExtraFiles = @(),
  [switch]$Push
)
$ErrorActionPreference = 'Stop'
$root = (git -C (Get-Location).Path rev-parse --show-toplevel 2>$null)
$root = if ($LASTEXITCODE -eq 0 -and -not [string]::IsNullOrWhiteSpace("$root")) {
  ("$root").Trim()
} else {
  (Get-Location).Path
}
$assertScript = Join-Path $root 'Assert-IraPreCommit.ps1'
$coreScript   = Join-Path $root 'Test-IraKnowledgeCore.ps1'
if (-not (Test-Path -LiteralPath $assertScript)) { throw "Missing $assertScript" }
if (-not (Test-Path -LiteralPath $coreScript))   { throw "Missing $coreScript" }
Write-Host "[1/4] Running Assert-IraPreCommit.ps1..." -ForegroundColor Cyan
& powershell -NoProfile -ExecutionPolicy Bypass -File $assertScript -RepoRoot $root -StrictPartialStaging
if ($LASTEXITCODE -ne 0) {
  Write-Host "[ABORT] Assert-IraPreCommit.ps1 failed (exit=$LASTEXITCODE). Commit blocked." -ForegroundColor Red
  exit $LASTEXITCODE
}
Write-Host "[2/4] Running Test-IraKnowledgeCore.ps1..." -ForegroundColor Cyan
& powershell -NoProfile -ExecutionPolicy Bypass -File $coreScript
if ($LASTEXITCODE -ne 0) {
  Write-Host "[ABORT] Test-IraKnowledgeCore.ps1 failed (exit=$LASTEXITCODE). Commit blocked." -ForegroundColor Red
  exit $LASTEXITCODE
}
$filesToStage = [System.Collections.Generic.List[string]]::new()
foreach ($f in (@('crossref_doi_audit.json','ira_crossref_live_report.json') + @($ExtraFiles))) {
  $trimmed = ([string]$f).Trim()
  if ([string]::IsNullOrWhiteSpace($trimmed)) { continue }
  if ($trimmed -match '\.bak_') { throw "Refusing to stage backup file: $trimmed" }
  $full = Join-Path $root $trimmed
  if (-not (Test-Path -LiteralPath $full)) { throw "Missing file to stage: $trimmed" }
  if (-not $filesToStage.Contains($trimmed)) { $filesToStage.Add($trimmed) | Out-Null }
}
Write-Host "[3/4] Staging: $($filesToStage -join ', ')" -ForegroundColor Cyan
$stagedTargets = @($filesToStage.ToArray())
& git -C $root add -- @stagedTargets
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& git -C $root diff --cached --quiet -- @stagedTargets
if ($LASTEXITCODE -eq 0) {
  Write-Host "[SKIP] No staged changes in target files; nothing to commit." -ForegroundColor Yellow
  exit 0
}
Write-Host "[4/4] Committing..." -ForegroundColor Cyan
& git -C $root commit -m $Message -- @stagedTargets
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if ($Push) {
  Write-Host "Pushing to origin..." -ForegroundColor Cyan
  & git -C $root push -u origin HEAD
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
Write-Host "[DONE] Committed clean IRA audit artifacts." -ForegroundColor Green
