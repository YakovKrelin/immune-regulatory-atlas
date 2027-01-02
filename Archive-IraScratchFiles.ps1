[CmdletBinding(SupportsShouldProcess)]
param(
  [switch]$IncludeArchiveScript
)
$ErrorActionPreference = 'Stop'
$root = (Get-Location).Path
$archiveDir = Join-Path $root '_archive'
if (-not (Test-Path -LiteralPath $archiveDir)) {
  New-Item -ItemType Directory -Path $archiveDir -Force | Out-Null
}
$keepScripts = @{
  'Assert-IraPreCommit.ps1'  = $true
  'Check-IraCrossrefLive.ps1' = $true
  'Commit-IraAuditClean.ps1'  = $true
  'Test-IraKnowledgeCore.ps1' = $true
}
if (-not $IncludeArchiveScript) {
  $keepScripts['Archive-IraScratchFiles.ps1'] = $true
}
$scratchScripts = @(
  'Add-IraP3ToP8Dois.ps1',
  'Apply-IraCandidateDois.ps1',
  'Audit-IraCrossrefDois.ps1',
  'Compare-IraLiveVsBackup.ps1',
  'Find-IraCandidateDois.ps1',
  'Resolve-IraDoisFromEpmc.ps1',
  'Restore-IraP1P2Dois.ps1',
  'Select-IraCandidateDois.ps1',
  'Show-IraCandidateDois.ps1',
  'Update-IraCrossrefDois.ps1'
)
$targets = [System.Collections.Generic.List[string]]::new()
foreach ($bak in (Get-ChildItem -LiteralPath $root -Filter '*.bak_*' -File -ErrorAction SilentlyContinue)) {
  $targets.Add($bak.FullName) | Out-Null
}
$candJson = Join-Path $root 'ira_candidate_dois.json'
if (Test-Path -LiteralPath $candJson) {
  $targets.Add($candJson) | Out-Null
}
foreach ($name in $scratchScripts) {
  if ($keepScripts.ContainsKey($name)) { continue }
  $p = Join-Path $root $name
  if (Test-Path -LiteralPath $p) { $targets.Add($p) | Out-Null }
}
$moved = 0
foreach ($src in ($targets | Sort-Object -Unique)) {
  $leaf = [System.IO.Path]::GetFileName($src)
  $dest = Join-Path $archiveDir $leaf
  if (Test-Path -LiteralPath $dest) {
    $stamp = (Get-Date).ToString('yyyyMMdd_HHmmss')
    $dest = Join-Path $archiveDir "${leaf}.${stamp}"
  }
  if ($PSCmdlet.ShouldProcess($leaf, "Move to _archive")) {
    Move-Item -LiteralPath $src -Destination $dest -Force
    Write-Host "[MOVED] $leaf -> _archive/$([System.IO.Path]::GetFileName($dest))" -ForegroundColor Green
    $moved++
  }
}
Write-Host "Archived $moved item(s) to $archiveDir" -ForegroundColor Cyan
Write-Host "=== git status -s ===" -ForegroundColor Cyan
& git -C $root status -s
