$ErrorActionPreference = 'Stop'
$root = (Get-Location).Path
$reportPath = Join-Path $root 'ira_crossref_live_report.json'
if (-not (Test-Path -LiteralPath $reportPath)) {
  Write-Host "[BLOCK] Missing $reportPath" -ForegroundColor Red
  exit 1
}
$aliasToSlot = @{
  'ifng-stat1'    = 'P1'
  'p1-ifng-stat1' = 'P1'
  'p1'            = 'P1'
  'tlr4-lps'      = 'P2'
  'p2-tlr4-lps'   = 'P2'
  'p2'            = 'P2'
  'p3-il6-stat3'  = 'P3'
  'p3'            = 'P3'
  'p4-tnf-nfkb'   = 'P4'
  'p4'            = 'P4'
  'p5-tgfb-smad'  = 'P5'
  'p5'            = 'P5'
  'p6-il10-stat3' = 'P6'
  'p6'            = 'P6'
  'p7-type1-ifn'  = 'P7'
  'p7'            = 'P7'
  'p8-nlrp3-il1b' = 'P8'
  'p8'            = 'P8'
}
$requiredSlots = @('P1','P2','P3','P4','P5','P6','P7','P8')
$raw = [System.IO.File]::ReadAllText($reportPath, [System.Text.UTF8Encoding]::new($false)).Trim()
if ([string]::IsNullOrWhiteSpace($raw)) {
  Write-Host "[BLOCK] $reportPath is empty." -ForegroundColor Red
  exit 1
}
$parsed = $raw | ConvertFrom-Json
$rows = if ($null -eq $parsed) { @() } elseif ($parsed -is [System.Array]) { $parsed } else { @($parsed) }
$bySlot = @{}
foreach ($r in $rows) {
  if (-not $r) { continue }
  $key = ([string]$r.axis).Trim().ToLowerInvariant()
  if ($aliasToSlot.ContainsKey($key)) {
    $slot = $aliasToSlot[$key]
    $bySlot[$slot] = $r
  }
}
$failures = [System.Collections.Generic.List[object]]::new()
foreach ($slot in $requiredSlots) {
  if (-not $bySlot.ContainsKey($slot)) {
    $failures.Add([pscustomobject]@{ slot=$slot; axis='<missing>'; doi=''; httpCode=0; status='missing_row'; topicMatch=$false; retracted=$false; error='Missing from report' }) | Out-Null
    continue
  }
  $r = $bySlot[$slot]
  $status = ([string]$r.status).Trim().ToLowerInvariant()
  $topicOk = ($null -ne $r.topicMatch) -and ([bool]$r.topicMatch)
  $retracted = [bool]$r.retractionSignal
  $httpCode = [int]$r.httpCode
  if ($retracted -or ($status -ne 'verified') -or (-not $topicOk) -or ($httpCode -ne 200)) {
    $reasons = [System.Collections.Generic.List[string]]::new()
    if ($httpCode -ne 200) { $reasons.Add("http=$httpCode") | Out-Null }
    if ($status -ne 'verified') { $reasons.Add("status=$status") | Out-Null }
    if (-not $topicOk) { $reasons.Add('topic_mismatch') | Out-Null }
    if ($retracted) { $reasons.Add('retracted') | Out-Null }
    $failures.Add([pscustomobject]@{
      slot       = $slot
      axis       = [string]$r.axis
      doi        = [string]$r.doi
      httpCode   = $httpCode
      status     = ($reasons -join ',')
      topicMatch = $topicOk
      retracted  = $retracted
      error      = [string]$r.error
    }) | Out-Null
  }
}
if ($failures.Count -gt 0) {
  Write-Host "[BLOCK] Pre-commit failed: $($failures.Count) P1-P8 entries are not verified or topic-matched." -ForegroundColor Red
  $failures | Sort-Object slot | Format-Table slot, axis, httpCode, status, topicMatch, retracted, doi -AutoSize
  exit 1
}
Write-Host "[PASS] Pre-commit check passed: all P1-P8 entries are verified, topic-matched, and non-retracted." -ForegroundColor Green
exit 0
