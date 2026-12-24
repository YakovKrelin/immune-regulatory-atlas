param(
    [string]$SuiteDir,
    [string]$OutputJson,
    [switch]$AllowMissingReconciled
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$myDocs    = [Environment]::GetFolderPath('MyDocuments')
$freezeDir = Join-Path $myDocs 'AuditArchives\ImmuneRegulatoryAtlas\_registry_freeze'

$searchDirs = @(
    if (-not [string]::IsNullOrWhiteSpace($SuiteDir)) { $SuiteDir }
    $PWD.Path
    $freezeDir
) | Select-Object -Unique

$suites = @(
    @{ Name = 'RegistryFreeze';  File = 'RegistryFreeze.Tests.ps1';  Required = $true }
    @{ Name = 'PilotScoring';    File = 'PilotScoring.Tests.ps1';    Required = $true }
    @{ Name = 'PilotReconciled'; File = 'PilotReconciled.Tests.ps1'; Required = (-not $AllowMissingReconciled) }
)

function Resolve-SuitePath([string]$FileName, [string[]]$Dirs) {
    foreach ($d in $Dirs) {
        if ([string]::IsNullOrWhiteSpace($d)) { continue }
        $candidate = Join-Path $d $FileName
        if (Test-Path -LiteralPath $candidate -PathType Leaf) {
            return (Resolve-Path -LiteralPath $candidate).Path
        }
    }
    return $null
}

$results     = New-Object System.Collections.Generic.List[PSObject]
$totalTests  = 0
$totalPassed = 0
$totalFailed = 0
$missingReq  = 0

foreach ($s in $suites) {
    $path = Resolve-SuitePath -FileName $s.File -Dirs $searchDirs
    if ($null -eq $path) {
        $status = if ($s.Required) { 'MISSING_REQUIRED' } else { 'SKIPPED_OPTIONAL' }
        if ($s.Required) { $missingReq++ }
        $results.Add([PSCustomObject]@{
            Suite      = $s.Name
            ScriptPath = $s.File
            Status     = $status
            Total      = 0
            Passed     = 0
            Failed     = 0
            DurationMs = 0
        })
        continue
    }

    $sw  = [System.Diagnostics.Stopwatch]::StartNew()
    $res = Invoke-Pester -Script $path -PassThru
    $sw.Stop()

    $totalTests  += [int]$res.TotalCount
    $totalPassed += [int]$res.PassedCount
    $totalFailed += [int]$res.FailedCount

    $status = if ([int]$res.FailedCount -eq 0) { 'PASS' } else { 'FAIL' }
    $results.Add([PSCustomObject]@{
        Suite      = $s.Name
        ScriptPath = $path
        Status     = $status
        Total      = [int]$res.TotalCount
        Passed     = [int]$res.PassedCount
        Failed     = [int]$res.FailedCount
        DurationMs = [long]$sw.ElapsedMilliseconds
    })
}

$overallStatus = if ($missingReq -gt 0 -or $totalFailed -gt 0) { 'FAILED' } else { 'PASSED' }
$summary = [PSCustomObject]@{
    OverallStatus     = $overallStatus
    SuitesExecuted    = (@($results | Where-Object { $_.Status -in @('PASS','FAIL') }).Count)
    MissingRequired   = $missingReq
    TotalTests        = $totalTests
    TotalPassed       = $totalPassed
    TotalFailed       = $totalFailed
    CalibrationLocked = 'false'
    TimestampUtc      = (Get-Date).ToUniversalTime().ToString('o')
}

if (-not [string]::IsNullOrWhiteSpace($OutputJson)) {
    $payload = [PSCustomObject]@{
        Summary = $summary
        Suites  = @($results)
    } | ConvertTo-Json -Depth 4
    [System.IO.File]::WriteAllText($OutputJson, ($payload + "`n"), $utf8NoBom)
}

if ($overallStatus -ne 'PASSED') {
    throw ("Audit runner failed: OverallStatus={0}, MissingRequired={1}, TotalFailed={2}" -f $overallStatus, $missingReq, $totalFailed)
}
