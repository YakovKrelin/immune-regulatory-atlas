param(
    [string]$BundleDir,
    [string]$BundleRoot,
    [string]$OutputJson,
    [switch]$FailOnUntrackedCsv
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$myDocs = [Environment]::GetFolderPath('MyDocuments')
if ([string]::IsNullOrWhiteSpace($BundleRoot)) {
    $BundleRoot = Join-Path $myDocs 'AuditArchives\ImmuneRegulatoryAtlas\_bundles'
}
if ([string]::IsNullOrWhiteSpace($BundleDir)) {
    $latest = Get-ChildItem -LiteralPath $BundleRoot -Directory -Filter 'pilot_audit_*' | Sort-Object Name -Descending | Select-Object -First 1
    if ($null -eq $latest) { throw "No pilot_audit_* folders found under $BundleRoot" }
    $BundleDir = $latest.FullName
}
if (-not (Test-Path -LiteralPath $BundleDir -PathType Container)) { throw "Bundle directory not found: $BundleDir" }

$sumPath = Join-Path $BundleDir 'SHA256SUMS_bundle.txt'
if (-not (Test-Path -LiteralPath $sumPath -PathType Leaf)) { throw "Bundle manifest not found: $sumPath" }

$utf8NoBom      = New-Object System.Text.UTF8Encoding($false, $true)
$entries        = New-Object System.Collections.Generic.List[PSObject]
$trackedFiles   = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
$matchCount = 0; $mismatchCount = 0; $missingCount = 0; $malformedCount = 0
$lineNum = 0

foreach ($rawLine in [System.IO.File]::ReadAllLines($sumPath)) {
    $lineNum++
    $t = $rawLine.Trim()
    if ([string]::IsNullOrWhiteSpace($t) -or $t.StartsWith('#')) { continue }
    if ($t -notmatch '^([0-9a-fA-F]{64})\s+[*]?(.+)$') {
        $malformedCount++
        $entries.Add([PSCustomObject]@{ Line = $lineNum; FileName = $t; Status = 'MALFORMED_LINE'; ExpectedHash = ''; ActualHash = '' })
        continue
    }
    $expectedHash = $Matches[1].ToLowerInvariant()
    $fileName     = $Matches[2].Trim()
    $filePath     = Join-Path $BundleDir $fileName
    [void]$trackedFiles.Add($fileName)

    if (-not (Test-Path -LiteralPath $filePath -PathType Leaf)) {
        $missingCount++
        $entries.Add([PSCustomObject]@{ Line = $lineNum; FileName = $fileName; Status = 'MISSING_FILE'; ExpectedHash = $expectedHash; ActualHash = '' })
        continue
    }
    $actualHash = (Get-FileHash -LiteralPath $filePath -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actualHash -eq $expectedHash) { $matchCount++; $status = 'MATCH' } else { $mismatchCount++; $status = 'HASH_MISMATCH' }
    $entries.Add([PSCustomObject]@{ Line = $lineNum; FileName = $fileName; Status = $status; ExpectedHash = $expectedHash; ActualHash = $actualHash })
}

$bundleCsvs   = @(Get-ChildItem -LiteralPath $BundleDir -Filter '*.csv' -File | Sort-Object Name)
$untrackedCsv = @($bundleCsvs | Where-Object { -not $trackedFiles.Contains($_.Name) } | Select-Object -ExpandProperty Name)
$gateChecks   = New-Object System.Collections.Generic.List[PSObject]
$gateViolations = 0

foreach ($csv in $bundleCsvs) {
    $rows = @(Import-Csv -LiteralPath $csv.FullName)
    if ($rows.Count -eq 0) {
        $gateChecks.Add([PSCustomObject]@{ FileName = $csv.Name; Rows = 0; HasGateColumn = $false; Violations = 0; GateStatus = 'EMPTY_CSV' })
        continue
    }
    $cols = @($rows[0].PSObject.Properties.Name)
    if ($cols -notcontains 'calibration_allowed') {
        $gateChecks.Add([PSCustomObject]@{ FileName = $csv.Name; Rows = $rows.Count; HasGateColumn = $false; Violations = 0; GateStatus = 'NO_GATE_COLUMN' })
        continue
    }
    $badRows = @($rows | Where-Object { ([string]$_.calibration_allowed).Trim().ToLowerInvariant() -ne 'false' })
    $gateViolations += $badRows.Count
    $gateChecks.Add([PSCustomObject]@{ FileName = $csv.Name; Rows = $rows.Count; HasGateColumn = $true; Violations = $badRows.Count; GateStatus = if ($badRows.Count -eq 0) { 'LOCKED_FALSE' } else { 'GATE_VIOLATION' } })
}

$failed = ($mismatchCount -gt 0 -or $missingCount -gt 0 -or $malformedCount -gt 0 -or $gateViolations -gt 0 -or ($FailOnUntrackedCsv -and $untrackedCsv.Count -gt 0))
$overallStatus = if ($failed) { 'FAILED' } else { 'PASSED' }
$summary = [PSCustomObject]@{
    OverallStatus     = $overallStatus
    BundleDir         = $BundleDir
    EntriesVerified   = $entries.Count
    Matches           = $matchCount
    HashMismatches    = $mismatchCount
    MissingFiles      = $missingCount
    MalformedLines    = $malformedCount
    UntrackedCsvCount = $untrackedCsv.Count
    UntrackedCsvFiles = if ($untrackedCsv.Count -gt 0) { $untrackedCsv -join ', ' } else { 'none' }
    GateViolations    = $gateViolations
    TimestampUtc      = (Get-Date).ToUniversalTime().ToString('o')
}

if (-not [string]::IsNullOrWhiteSpace($OutputJson)) {
    $payload = [PSCustomObject]@{ Summary = $summary; Entries = @($entries); GateChecks = @($gateChecks) } | ConvertTo-Json -Depth 4
    [System.IO.File]::WriteAllText($OutputJson, ($payload + "`n"), $utf8NoBom)
}

if ($failed) {
    throw ("Bundle verification failed ({0}): Mismatches={1}, Missing={2}, Malformed={3}, GateViolations={4}, UntrackedCsv={5}" -f $overallStatus, $mismatchCount, $missingCount, $malformedCount, $gateViolations, $untrackedCsv.Count)
}
