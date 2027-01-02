$ErrorActionPreference = 'Stop'
$root = (Get-Location).Path
$xrefPath = Join-Path $root 'crossref_doi_audit.json'
$reportPath = Join-Path $root 'ira_crossref_live_report.json'
if (-not (Test-Path -LiteralPath $xrefPath)) { throw "Missing $xrefPath" }
$raw = [System.IO.File]::ReadAllText($xrefPath, [System.Text.UTF8Encoding]::new($false)).Trim()
$parsed = if ([string]::IsNullOrWhiteSpace($raw)) { @() } else { $raw | ConvertFrom-Json }
$rows = if ($null -eq $parsed) { @() } elseif ($parsed -is [System.Array]) { $parsed } else { @($parsed) }
$axisKeywords = @{
  'ifng-stat1'    = @('interferon','ifn','stat1','jak','gamma')
  'p1-ifng-stat1' = @('interferon','ifn','stat1','jak','gamma')
  'tlr4-lps'      = @('tlr4','toll-like','lps','lipopolysaccharide','md2')
  'p2-tlr4-lps'   = @('tlr4','toll-like','lps','lipopolysaccharide','md2')
  'p3-il6-stat3'  = @('il-6','il6','interleukin-6','stat3','gp130')
  'p4-tnf-nfkb'   = @('tnf','tumor necrosis','nf-kb','nfkb','rel')
  'p5-tgfb-smad'  = @('tgf','transforming growth','smad','treg')
  'p6-il10-stat3' = @('il-10','il10','interleukin-10','stat3')
  'p7-type1-ifn'  = @('type i interferon','ifn-alpha','ifn-beta','ifnar','isgf3','interferon')
  'p8-nlrp3-il1b' = @('nlrp3','inflammasome','il-1beta','il-1','caspase-1','pyroptosis')
  's1-secondary'  = @('cytokine release','crs','hyperinflammatory')
  's2-secondary'  = @('sepsis','immunoparalysis','endotoxin tolerance')
  's3-secondary'  = @('autoimmune','flare','relapse')
  's4-secondary'  = @('exhaustion','checkpoint','pd-1')
  's5-secondary'  = @('fibrosis','fibrotic','remodeling')
  's6-secondary'  = @('interferonopathy','interferon','type i')
  's7-secondary'  = @('cryopyrin','autoinflammatory','caps')
  's8-secondary'  = @('mucosal','dysbiosis','microbiome','barrier')
}
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
$results = [System.Collections.Generic.List[object]]::new()
$flagged = 0
foreach ($r in $rows) {
  $axis = if ($r.axis) { ([string]$r.axis).Trim().ToLowerInvariant() } else { '' }
  $doi  = if ($r.doi)  { ([string]$r.doi).Trim() }  else { '' }
  $encodedDoi = [Uri]::EscapeDataString($doi)
  $url = "https://api.crossref.org/works/$encodedDoi"
  $httpCode = 0
  $status = 'unknown'
  $title = ''
  $year = $null
  $retractionSignal = $false
  $retractionReasons = [System.Collections.Generic.List[string]]::new()
  $matchedKeywords = [System.Collections.Generic.List[string]]::new()
  $topicMatch = $false
  $errorMsg = ''
  try {
    $headers = @{ 'User-Agent' = 'ImmuneRegulatoryAtlas/1.0 (mailto:kreliny@gmail.com)' }
    $resp = Invoke-RestMethod -Uri $url -Headers $headers -TimeoutSec 20 -ErrorAction Stop
    $work = $resp.message
    $httpCode = 200
    if ($work.title -and $work.title.Count -gt 0) { $title = ([string]$work.title[0]).Trim() }
    $cleanTitle = [System.Text.RegularExpressions.Regex]::Replace($title, '<[^>]+>', ' ')
    $cleanTitle = [System.Net.WebUtility]::HtmlDecode($cleanTitle).ToLowerInvariant()
    $dp = $work.'published-print'.
'date-parts'
    if (-not $dp) { $dp = $work.'published-online'.
'date-parts'
 }
    if (-not $dp) { $dp = $work.created.
'date-parts'
 }
    if ($dp -and $dp.Count -gt 0 -and $dp[0].Count -gt 0) { $year = [int]$dp[0][0] }
    $typeStr = ([string]$work.type).ToLowerInvariant()
    if ($typeStr -match 'retract') { $retractionSignal = $true; $retractionReasons.Add("type=$typeStr") | Out-Null }
    if ($cleanTitle -match '\bretracted\b|\bretraction of\b') { $retractionSignal = $true; $retractionReasons.Add('title_match') | Out-Null }
    if ($work.'update-to') {
      foreach ($u in @($work.'update-to')) {
        $ut = ([string]$u.type).ToLowerInvariant()
        if ($ut -match 'retract|withdraw|erratum|corrig') {
          if ($ut -match 'retract|withdraw') { $retractionSignal = $true }
          $retractionReasons.Add("update-to:$ut") | Out-Null
        }
      }
    }
    $expected = if ($axisKeywords.ContainsKey($axis)) { $axisKeywords[$axis] } else { @() }
    foreach ($kw in $expected) {
      if ($cleanTitle.Contains($kw.ToLowerInvariant())) { $matchedKeywords.Add($kw) | Out-Null }
    }
    $topicMatch = ($expected.Count -eq 0) -or ($matchedKeywords.Count -gt 0)
    $status = if ($retractionSignal) { 'retracted' } elseif (-not $topicMatch) { 'topic_mismatch' } else { 'verified' }
  } catch {
    $ex = $_.Exception
    $rawMsg = [string]$ex.Message
    $webResp = $ex.Response
    if ($webResp -and $webResp.StatusCode) {
      $httpCode = [int]$webResp.StatusCode
      $reason = [string]$webResp.StatusDescription
      if ([string]::IsNullOrWhiteSpace($reason) -or $reason -match '[^\x20-\x7E]') {
        $reason = switch ($httpCode) { 400 { 'Bad Request' } 403 { 'Forbidden' } 404 { 'Not Found' } 429 { 'Too Many Requests' } 500 { 'Internal Server Error' } 502 { 'Bad Gateway' } 503 { 'Service Unavailable' } default { 'HTTP Error' } }
      }
      $errorMsg = "HTTP $httpCode $reason"
      $status = if ($httpCode -eq 404) { '404_not_found' } else { "http_$httpCode" }
    } elseif ($rawMsg -match '\((\d{3})\)') {
      $httpCode = [int]$Matches[1]
      $reason = switch ($httpCode) { 404 { 'Not Found' } 429 { 'Too Many Requests' } default { 'HTTP Error' } }
      $errorMsg = "HTTP $httpCode $reason"
      $status = if ($httpCode -eq 404) { '404_not_found' } else { "http_$httpCode" }
    } else {
      $status = 'request_error'
      $errorMsg = "Transport error ($($ex.GetType().Name))"
    }
  }
  $isFlagged = ($httpCode -eq 404) -or $retractionSignal -or (-not $topicMatch) -or ($status -ne 'verified')
  if ($isFlagged) { $flagged++ }
  $entry = [pscustomobject]@{
    axis = $axis
    doi = $doi
    httpCode = $httpCode
    status = $status
    topicMatch = $topicMatch
    matchedKeywords = ($matchedKeywords -join ',')
    retractionSignal = $retractionSignal
    retractionReasons = ($retractionReasons -join '; ')
    year = $year
    title = $title
    error = $errorMsg
    checkedAtUtc = (Get-Date).ToUniversalTime().ToString('o')
  }
  $results.Add($entry) | Out-Null
  if ($httpCode -eq 404 -or $retractionSignal) {
    Write-Host "[FLAG] $axis ($doi) -> $status | retracted=$retractionSignal | $errorMsg" -ForegroundColor Red
  } elseif ($status -eq 'topic_mismatch') {
    Write-Host "[TOPIC] $axis ($doi) -> 200 OK but off-topic | $year | $title" -ForegroundColor Yellow
  } elseif ($status -ne 'verified') {
    Write-Host "[WARN] $axis ($doi) -> $status | $errorMsg" -ForegroundColor Yellow
  } else {
    Write-Host "[OK]   $axis ($doi) -> $year | kw=[$($matchedKeywords -join ',')] | $title" -ForegroundColor Green
  }
  Start-Sleep -Milliseconds 250
}
[System.IO.File]::WriteAllText($reportPath, ($results | ConvertTo-Json -Depth 6), [System.Text.UTF8Encoding]::new($false))
Write-Host ""
Write-Host "Checked $($results.Count) DOIs; flagged=$flagged. Report: $reportPath"
$results | Where-Object { $_.status -ne 'verified' } | Format-List axis, doi, httpCode, status, topicMatch, matchedKeywords, retractionSignal, error, title
if ($flagged -gt 0) { exit 1 }
