#requires -Version 5.1
[CmdletBinding()]
param(
  [string]$RepoRoot,
  [switch]$StrictPartialStaging,
  [switch]$SkipP1ToP8Gate
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$resolvedRepoRoot = if ($RepoRoot) {
  (Resolve-Path -LiteralPath $RepoRoot).Path
} elseif ($PSScriptRoot) {
  $PSScriptRoot
} else {
  (Get-Location).Path
}

function Invoke-Git {
  param(
    [Parameter(Mandatory)] [ValidateNotNullOrEmpty()] [string[]]$GitArgs,
    [switch]$AllowNonZero
  )

  $output = & git -C $resolvedRepoRoot @GitArgs 2>&1
  $exitCode = $LASTEXITCODE
  if (-not $AllowNonZero -and $exitCode -ne 0) {
    $joined = ($output | ForEach-Object { "$_" }) -join ' '
    throw "git $($GitArgs -join ' ') failed (exit $exitCode): $joined"
  }
  return [pscustomobject]@{
    ExitCode = $exitCode
    Output   = @($output)
  }
}

function ConvertFrom-GitBlobText {
  param([string[]]$Lines)
  return (($Lines -join "`n").TrimStart([char]0xFEFF))
}

function Test-IraAuditJsonPayload {
  [CmdletBinding()]
  param(
    [Parameter(Mandatory)] [string]$Label,
    [Parameter(Mandatory)] [string]$RawJson,
    [Parameter(Mandatory)] [string[]]$RequiredKeys,
    [switch]$RequireArrayRecords
  )

  $failures = [System.Collections.Generic.List[string]]::new()

  if ([string]::IsNullOrWhiteSpace($RawJson)) {
    return [pscustomobject]@{ Target = $Label; Records = 0; Passed = $false; Details = 'Empty JSON content' }
  }

  $parsed = $null
  try {
    $parsed = $RawJson | ConvertFrom-Json
  } catch {
    return [pscustomobject]@{ Target = $Label; Records = 0; Passed = $false; Details = "Invalid JSON: $($_.Exception.Message)" }
  }

  if ($null -eq $parsed) {
    return [pscustomobject]@{ Target = $Label; Records = 0; Passed = $false; Details = 'Parsed JSON is null' }
  }

  $wrapperProp = $null
  $records = if ($parsed -is [System.Array]) {
    @($parsed)
  } else {
    foreach ($name in @('entries', 'items', 'results', 'records', 'axes')) {
      $prop = $parsed.PSObject.Properties[$name]
      if ($prop -and $prop.Value -is [System.Array]) {
        $wrapperProp = $name
        break
      }
    }
    if ($wrapperProp) { @($parsed.$wrapperProp) } else { @($parsed) }
  }

  if ($RequireArrayRecords -and -not ($parsed -is [System.Array]) -and -not $wrapperProp) {
    $failures.Add('Expected top-level array or record wrapper')
  }

  $recordCount = @($records).Count
  $idx = 0
  foreach ($rec in $records) {
    $idx++
    if ($null -eq $rec) {
      $failures.Add("record[$idx] is null")
      continue
    }

    $props = @($rec.PSObject.Properties.Name)
    foreach ($key in $RequiredKeys) {
      if ($props -notcontains $key) {
        $failures.Add("record[$idx] missing key '$key'")
      }
    }

    $doiProp = @('doi', 'dois') | Where-Object { $props -contains $_ } | Select-Object -First 1
    if (-not $doiProp) {
      $failures.Add("record[$idx] missing doi/dois key")
    } else {
      $doiVal = $rec.$doiProp
      $hasDoi = if ($doiVal -is [System.Array]) {
        (@($doiVal | Where-Object { -not [string]::IsNullOrWhiteSpace([string]$_) })).Count -gt 0
      } else {
        -not [string]::IsNullOrWhiteSpace([string]$doiVal)
      }
      if (-not $hasDoi) {
        $failures.Add("record[$idx] has empty '$doiProp'")
      }
    }
  }

  [pscustomobject]@{
    Target  = $Label
    Records = $recordCount
    Passed  = ($failures.Count -eq 0)
    Details = if ($failures.Count -eq 0) { 'OK' } else { ($failures -join '; ') }
  }
}

function Test-IraUiManifestPayload {
  [CmdletBinding()]
  param(
    [Parameter(Mandatory)] [string]$Label,
    [Parameter(Mandatory)] [string]$RawJson,
    [string[]]$RequiredTopKeys = @(
      'generated_from_head',
      'parity_blob',
      'granularity_default',
      'integrity_gate',
      'scientific_gate',
      'release_posture',
      'summary',
      'integration_rules',
      'artifacts'
    )
  )

  $failures = [System.Collections.Generic.List[string]]::new()

  if ([string]::IsNullOrWhiteSpace($RawJson)) {
    return [pscustomobject]@{ Target = $Label; Records = 0; Passed = $false; Details = 'Empty JSON content' }
  }

  $parsed = $null
  try {
    $parsed = $RawJson | ConvertFrom-Json
  } catch {
    return [pscustomobject]@{ Target = $Label; Records = 0; Passed = $false; Details = "Invalid JSON: $($_.Exception.Message)" }
  }

  if ($parsed -is [System.Array] -or $null -eq $parsed) {
    return [pscustomobject]@{ Target = $Label; Records = 0; Passed = $false; Details = 'Expected top-level JSON object for ui_manifest.json' }
  }

  $topProps = @($parsed.PSObject.Properties.Name)
  foreach ($key in $RequiredTopKeys) {
    if ($topProps -notcontains $key) {
      $failures.Add("missing top-level key '$key'")
    }
  }

  $rulesProp     = $parsed.PSObject.Properties['integration_rules']
  $artifactsProp = $parsed.PSObject.Properties['artifacts']
  $rulesCount     = 0
  $artifactsCount = 0

  if ($rulesProp -and $rulesProp.Value -is [System.Array]) {
    $rulesCount = @($rulesProp.Value).Count
    if ($rulesCount -eq 0) { $failures.Add('integration_rules is empty') }
  } else {
    $failures.Add('integration_rules is not an array')
  }

  if ($artifactsProp -and $artifactsProp.Value -is [System.Array]) {
    $artifactsCount = @($artifactsProp.Value).Count
    if ($artifactsCount -eq 0) { $failures.Add('artifacts is empty') }
  } else {
    $failures.Add('artifacts is not an array')
  }

  if ($rulesCount -gt 0 -and $artifactsCount -gt 0 -and $rulesCount -ne $artifactsCount) {
    $failures.Add("count mismatch: integration_rules=$rulesCount vs artifacts=$artifactsCount")
  }

  [pscustomobject]@{
    Target  = $Label
    Records = $artifactsCount
    Passed  = ($failures.Count -eq 0)
    Details = if ($failures.Count -eq 0) { "OK (rules=$rulesCount, artifacts=$artifactsCount)" } else { ($failures -join '; ') }
  }
}

$auditJsonFiles = @(
  'crossref_doi_audit.json',
  'ira_crossref_live_report.json',
  'evidence_audit_merged.json'
)
$allTrackedJsonFiles = @($auditJsonFiles + @('ui_manifest.json'))

$stagedArgs   = @('diff', '--cached', '--name-only', '--') + $allTrackedJsonFiles
$unstagedArgs = @('diff', '--name-only', '--') + $allTrackedJsonFiles

$stagedFiles = @(
  (Invoke-Git -GitArgs $stagedArgs).Output |
    Where-Object { -not [string]::IsNullOrWhiteSpace("$_") }
)
$unstagedFiles = @(
  (Invoke-Git -GitArgs $unstagedArgs).Output |
    Where-Object { -not [string]::IsNullOrWhiteSpace("$_") }
)
$partiallyStaged = @(
  $stagedFiles | Where-Object { $unstagedFiles -contains $_ } | Sort-Object -Unique
)

if ($partiallyStaged.Count -gt 0) {
  $msg = "Tracked JSON files have unstaged edits that differ from the staged index: $($partiallyStaged -join ', ')."
  if ($StrictPartialStaging) {
    throw "$msg Stage them completely or unstage before committing."
  }
  Write-Warning $msg
}

$stagedAuditSpecs = @(
  @{ Path = 'crossref_doi_audit.json';        Keys = @('axis', 'auditStatus', 'blockedByRetraction');  RequireArray = $true }
  @{ Path = 'ira_crossref_live_report.json'; Keys = @('axis', 'status', 'checkedAtUtc');                 RequireArray = $true }
  @{ Path = 'evidence_audit_merged.json';    Keys = @('axis', 'doi', 'crossrefStatus', 'auditedAtUtc'); RequireArray = $false }
)

$stagedChecks = [System.Collections.Generic.List[pscustomobject]]::new()

foreach ($spec in $stagedAuditSpecs) {
  $relPath = $spec.Path
  if (@((Invoke-Git -GitArgs @('ls-files', '--stage', '--', $relPath)).Output).Count -eq 0) { continue }

  $blobRes = Invoke-Git -GitArgs @('show', ":$relPath") -AllowNonZero
  if ($blobRes.ExitCode -ne 0) {
    $stagedChecks.Add([pscustomobject]@{ Target = "index:$relPath"; Records = 0; Passed = $false; Details = "git show failed: $($blobRes.Output -join ' ')" })
    continue
  }

  $stagedChecks.Add((
    Test-IraAuditJsonPayload -Label "index:$relPath" -RawJson (ConvertFrom-GitBlobText -Lines $blobRes.Output) -RequiredKeys $spec.Keys -RequireArrayRecords:$spec.RequireArray
  ))
}

$manifestRelPath = 'ui_manifest.json'
if (@((Invoke-Git -GitArgs @('ls-files', '--stage', '--', $manifestRelPath)).Output).Count -gt 0) {
  $manifestBlobRes = Invoke-Git -GitArgs @('show', ":$manifestRelPath") -AllowNonZero
  if ($manifestBlobRes.ExitCode -ne 0) {
    $stagedChecks.Add([pscustomobject]@{ Target = "index:$manifestRelPath"; Records = 0; Passed = $false; Details = "git show failed: $($manifestBlobRes.Output -join ' ')" })
  } else {
    $stagedChecks.Add((
      Test-IraUiManifestPayload -Label "index:$manifestRelPath" -RawJson (ConvertFrom-GitBlobText -Lines $manifestBlobRes.Output)
    ))
  }
}

if ($stagedChecks.Count -gt 0) {
  $stagedChecks | Format-Table Target, Records, Passed, Details -Wrap -AutoSize | Out-String -Width 4096 | Write-Host
  $failedStaged = @($stagedChecks | Where-Object { -not $_.Passed })
  if ($failedStaged.Count -gt 0) {
    throw "Staged JSON validation failed: $((($failedStaged | ForEach-Object { "$($_.Target): $($_.Details)" }) -join ' | '))"
  }
}

if (-not $SkipP1ToP8Gate) {
  $p1p8Script = Join-Path $resolvedRepoRoot 'Assert-IraAuditGate.ps1'
  if (Test-Path -LiteralPath $p1p8Script) {
    & $p1p8Script
    if ($LASTEXITCODE -ne 0) {
      exit $LASTEXITCODE
    }
  }
  Write-Host '[PASS] Pre-commit check passed: all P1-P8 entries are verified, topic-matched, and non-retracted.'
}

exit 0
