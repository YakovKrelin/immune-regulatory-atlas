param(
    [string]$FreezeDir,
    [string]$OutputJson,
    [switch]$IncludeUntrackedCsvCheck
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$myDocs = [Environment]::GetFolderPath('MyDocuments')
if ([string]::IsNullOrWhiteSpace($FreezeDir)) {
    $FreezeDir = Join-Path $myDocs 'AuditArchives\ImmuneRegulatoryAtlas\_registry_freeze'
}
if (-not (Test-Path -LiteralPath $FreezeDir -PathType Container)) {
    throw "Registry freeze directory not found: $FreezeDir"
}

$manifests = @(Get-ChildItem -LiteralPath $FreezeDir -Filter 'SHA256SUMS_*' -File | Sort-Object Name)
if ($manifests.Count -eq 0) {
    throw "No SHA256SUMS_* manifests found in $FreezeDir"
}

$utf8NoBom      = New-Object System.Text.UTF8Encoding($false, $true)
$entries        = New-Object System.Collections.Generic.List[PSObject]
$trackedTargets = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)

$passCount = 0; $mismatchCount = 0; $missingCount = 0; $malformedCnt = 0

foreach ($m in $manifests) {
    $lineIdx = 0
    foreach ($rawLine in [System.IO.File]::ReadAllLines($m.FullName)) {
        $lineIdx++
        $trimmed = $rawLine.Trim()
        if ([string]::IsNullOrWhiteSpace($trimmed) -or $trimmed.StartsWith('#')) { continue }

        if ($trimmed -notmatch '^([0-9a-fA-F]{64})\s+[*]?(.+)$') {
            $malformedCnt++
            $entries.Add([PSCustomObject]@{ Manifest = $m.Name; Line = $lineIdx; TargetFile = $trimmed; Status = 'MALFORMED_LINE'; ExpectedHash = ''; ActualHash = '' })
            continue
        }

        $expectedHash = $Matches[1].ToLowerInvariant()
        $targetName   = $Matches[2].Trim()
        $targetPath   = Join-Path $FreezeDir $targetName
        [void]$trackedTargets.Add($targetName)

        if (-not (Test-Path -LiteralPath $targetPath -PathType Leaf)) {
            $missingCount++
            $entries.Add([PSCustomObject]@{ Manifest = $m.Name; Line = $lineIdx; TargetFile = $targetName; Status = 'MISSING_TARGET'; ExpectedHash = $expectedHash; ActualHash = '' })
            continue
        }

        $actualHash = (Get-FileHash -LiteralPath $targetPath -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($actualHash -eq $expectedHash) { $passCount++; $status = 'MATCH' } else { $mismatchCount++; $status = 'HASH_MISMATCH' }
        $entries.Add([PSCustomObject]@{ Manifest = $m.Name; Line = $lineIdx; TargetFile = $targetName; Status = $status; ExpectedHash = $expectedHash; ActualHash = $actualHash })
    }
}

$untrackedCsv = @()
if ($IncludeUntrackedCsvCheck) {
    $allCsv = @(Get-ChildItem -LiteralPath $FreezeDir -Filter '*.csv' -File | Select-Object -ExpandProperty Name)
    $untrackedCsv = @($allCsv | Where-Object { -not $trackedTargets.Contains($_) } | Sort-Object)
}

$overallStatus = if ($mismatchCount -gt 0 -or $missingCount -gt 0 -or $malformedCnt -gt 0) { 'FAILED' } else { 'PASSED' }
$summary = [PSCustomObject]@{
    OverallStatus     = $overallStatus
    ManifestsChecked  = $manifests.Count
    EntriesVerified   = $entries.Count
    Matches           = $passCount
    HashMismatches    = $mismatchCount
    MissingTargets    = $missingCount
    MalformedLines    = $malformedCnt
    UntrackedCsvCount = $untrackedCsv.Count
    UntrackedCsvFiles = if ($untrackedCsv.Count -gt 0) { $untrackedCsv -join ', ' } else { 'none' }
    TimestampUtc      = (Get-Date).ToUniversalTime().ToString('o')
}

if (-not [string]::IsNullOrWhiteSpace($OutputJson)) {
    $payload = [PSCustomObject]@{ Summary = $summary; Entries = @($entries) } | ConvertTo-Json -Depth 4
    [System.IO.File]::WriteAllText($OutputJson, ($payload + "`n"), $utf8NoBom)
}

if ($overallStatus -ne 'PASSED') {
    throw ("Manifest verification failed: Matches={0}, Mismatches={1}, Missing={2}, Malformed={3}" -f $passCount, $mismatchCount, $missingCount, $malformedCnt)
}
