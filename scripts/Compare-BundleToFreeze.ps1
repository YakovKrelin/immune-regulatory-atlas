param(
    [string]$BundleDir,
    [string]$FreezeDir,
    [string]$OutputJson,
    [string[]]$ExcludeFiles = @()
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$myDocs = [Environment]::GetFolderPath('MyDocuments')
if ([string]::IsNullOrWhiteSpace($BundleDir)) {
    $BundleDir = Join-Path $myDocs 'AuditArchives\ImmuneRegulatoryAtlas\_bundles\pilot_audit_20261223_205750Z'
}
if ([string]::IsNullOrWhiteSpace($FreezeDir)) {
    $FreezeDir = Join-Path $myDocs 'AuditArchives\ImmuneRegulatoryAtlas\_registry_freeze'
}
if (-not (Test-Path -LiteralPath $BundleDir -PathType Container)) { throw "Bundle directory not found: $BundleDir" }
if (-not (Test-Path -LiteralPath $FreezeDir -PathType Container)) { throw "Freeze directory not found: $FreezeDir" }

$excludeSet = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
foreach ($item in @($ExcludeFiles)) {
    if ([string]::IsNullOrWhiteSpace($item)) { continue }
    $norm = ($item -replace '\\', '/').Trim()
    while ($norm.StartsWith('./')) { $norm = $norm.Substring(2) }
    $norm = $norm.TrimStart('/')
    if (-not [string]::IsNullOrWhiteSpace($norm)) {
        [void]$excludeSet.Add($norm)
        [void]$excludeSet.Add([System.IO.Path]::GetFileName($norm))
    }
}

function Get-FileHashMap([string]$DirPath, [System.Collections.Generic.HashSet[string]]$Excluded) {
    $map = @{}
    foreach ($f in (Get-ChildItem -LiteralPath $DirPath -File | Sort-Object Name)) {
        if ($Excluded.Contains($f.Name)) { continue }
        $map[$f.Name] = (Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
    }
    return $map
}

$bundleMap = Get-FileHashMap -DirPath $BundleDir -Excluded $excludeSet
$freezeMap = Get-FileHashMap -DirPath $FreezeDir -Excluded $excludeSet
$allNames  = @(@($bundleMap.Keys) + @($freezeMap.Keys) | Select-Object -Unique | Sort-Object)

$diffs = New-Object System.Collections.Generic.List[PSObject]
$matchCount = 0; $mismatchCount = 0; $onlyBundleCnt = 0; $onlyFreezeCnt = 0

foreach ($name in $allNames) {
    $inBundle = $bundleMap.ContainsKey($name)
    $inFreeze = $freezeMap.ContainsKey($name)
    if ($inBundle -and $inFreeze) {
        if ($bundleMap[$name] -eq $freezeMap[$name]) { $matchCount++; $status = 'MATCH' } else { $mismatchCount++; $status = 'HASH_MISMATCH' }
        $diffs.Add([PSCustomObject]@{ FileName = $name; Status = $status; BundleHash = $bundleMap[$name]; FreezeHash = $freezeMap[$name] })
    }
    elseif ($inBundle) {
        $onlyBundleCnt++
        $diffs.Add([PSCustomObject]@{ FileName = $name; Status = 'ONLY_IN_BUNDLE'; BundleHash = $bundleMap[$name]; FreezeHash = '' })
    }
    else {
        $onlyFreezeCnt++
        $diffs.Add([PSCustomObject]@{ FileName = $name; Status = 'ONLY_IN_FREEZE'; BundleHash = ''; FreezeHash = $freezeMap[$name] })
    }
}

$hasDrift = ($mismatchCount -gt 0 -or $onlyBundleCnt -gt 0 -or $onlyFreezeCnt -gt 0)
$summary = [PSCustomObject]@{
    OverallStatus  = if ($hasDrift) { 'DRIFT_DETECTED' } else { 'IDENTICAL' }
    BundleDir      = $BundleDir
    FreezeDir      = $FreezeDir
    ExcludedFiles  = @($excludeSet | Sort-Object)
    TotalFiles     = $diffs.Count
    Matches        = $matchCount
    HashMismatches = $mismatchCount
    OnlyInBundle   = $onlyBundleCnt
    OnlyInFreeze   = $onlyFreezeCnt
    TimestampUtc   = (Get-Date).ToUniversalTime().ToString('o')
}

if (-not [string]::IsNullOrWhiteSpace($OutputJson)) {
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false, $true)
    $payload = [PSCustomObject]@{ Summary = $summary; Diffs = @($diffs) } | ConvertTo-Json -Depth 4
    [System.IO.File]::WriteAllText($OutputJson, ($payload + "`n"), $utf8NoBom)
}

if ($hasDrift) {
    throw ("Bundle/freeze hash drift detected: Mismatches={0}, OnlyInBundle={1}, OnlyInFreeze={2}" -f $mismatchCount, $onlyBundleCnt, $onlyFreezeCnt)
}