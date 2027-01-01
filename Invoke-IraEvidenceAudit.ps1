$ErrorActionPreference = 'Stop'

$root = (Get-Location).Path
$crossrefPath = Join-Path $root 'crossref_doi_audit.json'
$mergedPath   = Join-Path $root 'evidence_audit_merged.json'

if (Test-Path -LiteralPath $crossrefPath) {
  $rows = @(Get-Content -LiteralPath $crossrefPath -Raw | ConvertFrom-Json)
} else {
  $rows = @(
    [pscustomobject]@{ axis = 'ifng-stat1'; doi = '10.1146/annurev.immunol.22.012703.104643'; status = 'pending'; title = ''; year = $null },
    [pscustomobject]@{ axis = 'tlr4-lps';   doi = '10.1126/science.282.5396.2085';                  status = 'pending'; title = ''; year = $null }
  )
}

if (Test-Path -LiteralPath $mergedPath) {
  Copy-Item -LiteralPath $mergedPath -Destination "$mergedPath.bak_epmc" -Force
}

function Normalize-Title([string]$t) {
  if ([string]::IsNullOrWhiteSpace($t)) { return '' }
  return (($t.ToLowerInvariant() -replace '[^a-z0-9]+', ' ').Trim())
}

$headers = @{ 'User-Agent' = 'ImmuneRegulatoryAtlas/1.0 (audit-script)' }
$merged = @()

foreach ($row in $rows) {
  $doi = ([string]$row.doi).Trim()
  $encodedQuery = [uri]::EscapeDataString('DOI:"' + $doi + '"')
  $epmcUrl = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=$encodedQuery&format=json&resultType=core"

  $epmcFound = $false
  $pmid = ''
  $pmcid = ''
  $epmcTitle = ''
  $epmcYear = $null
  $pubTypes = @()
  $retractionFlags = @()
  $epmcError = ''

  try {
    $resp = Invoke-RestMethod -Uri $epmcUrl -Method Get -TimeoutSec 20 -Headers $headers
    $results = @()
    if ($resp -and $resp.resultList -and $resp.resultList.result) {
      $results = @($resp.resultList.result)
    }

    if ($results.Count -gt 0) {
      $epmcFound = $true
      $top = $results[0]
      $pmid = [string]$top.pmid
      $pmcid = [string]$top.pmcid
      $epmcTitle = [string]$top.title
      if ($top.pubYear) { $epmcYear = [string]$top.pubYear }

      if ($top.pubTypeList -and $top.pubTypeList.pubType) {
        $pubTypes = @($top.pubTypeList.pubType | ForEach-Object { [string]$_ })
      }

      $combinedText = (@($epmcTitle, ($pubTypes -join ' '), [string]$top.isOpenAccess, [string]$top.inEPMC) -join ' ').ToLowerInvariant()

      if ($pubTypes -match 'retract' -or $combinedText -match 'retracted publication|retraction of') {
        $retractionFlags += 'RETRACTED_PUBLICATION'
      }
      if ($pubTypes -match 'expression of concern' -or $combinedText -match 'expression of concern') {
        $retractionFlags += 'EXPRESSION_OF_CONCERN'
      }
      if ($pubTypes -match 'erratum|corrigendum' -or $combinedText -match '\berratum\b|\bcorrigendum\b') {
        $retractionFlags += 'ERRATUM_OR_CORRIGENDUM'
      }
    }
  } catch {
    $epmcError = $_.Exception.Message
  }

  $crTitleNorm = Normalize-Title ([string]$row.title)
  $epTitleNorm = Normalize-Title $epmcTitle
  $titleAgreement = 'unknown'
  if ($crTitleNorm -and $epTitleNorm) {
    if ($crTitleNorm -eq $epTitleNorm -or $crTitleNorm.Contains($epTitleNorm) -or $epTitleNorm.Contains($crTitleNorm)) {
      $titleAgreement = 'match'
    } else {
      $titleAgreement = 'mismatch'
    }
  }

  $yearAgreement = 'unknown'
  if ($row.year -and $epmcYear) {
    $yearAgreement = if ([string]$row.year -eq [string]$epmcYear) { 'match' } else { 'mismatch' }
  }

  $crossrefOk = ($row.status -eq 'verified')
  $blockedByRetraction = ($retractionFlags -contains 'RETRACTED_PUBLICATION')
  $stage2Verified = (-not $blockedByRetraction) -and ($crossrefOk -or $epmcFound)

  $merged += [pscustomobject]@{
    axis                 = [string]$row.axis
    doi                  = $doi
    crossrefStatus       = [string]$row.status
    crossrefTitle        = [string]$row.title
    crossrefYear         = $row.year
    epmcFound            = $epmcFound
    pmid                 = $pmid
    pmcid                = $pmcid
    epmcTitle            = $epmcTitle
    epmcYear             = $epmcYear
    pubTypes             = $pubTypes
    titleAgreement       = $titleAgreement
    yearAgreement        = $yearAgreement
    retractionFlags      = @($retractionFlags | Select-Object -Unique)
    blockedByRetraction = $blockedByRetraction
    discoveryGates       = [pscustomobject]@{
      stage1SourceFound     = ($crossrefOk -or $epmcFound)
      stage2SourceVerified  = $stage2Verified
      stage3Applicable      = $false
      stage4SupportsClaim   = $false
    }
    epmcError            = $epmcError
    auditedAtUtc         = (Get-Date).ToUniversalTime().ToString('o')
  }
}

$jsonOut = $merged | ConvertTo-Json -Depth 6
[System.IO.File]::WriteAllText($mergedPath, $jsonOut, [System.Text.UTF8Encoding]::new($false))

Write-Host "EPMC_AUDIT_OK: $($merged.Count) record(s) written -> $mergedPath" -ForegroundColor Green
$merged | Select-Object axis, doi, crossrefStatus, epmcFound, pmid, titleAgreement, yearAgreement, @{n='flags';e={$_.retractionFlags -join ';'}} | Format-Table -AutoSize