param(
    [string]$ScriptDir,
    [string]$FreezeDir,
    [string]$BundleDir,
    [string]$OutputJson,
    [string[]]$IgnoredDriftFiles = @(
        'claim_registry_freeze_draft.csv',
        'model_8plus8_matrix_freeze_draft.csv',
        'RegistryFreeze.Tests.ps1',
        'SHA256SUMS_bundle.txt',
        'SHA256SUMS_freeze_1_5.txt'
    ),
    [switch]$AllowMissingReconciled,
    [switch]$IncludeUntrackedCsvCheck,
    [switch]$FailOnUntrackedCsv
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$myDocs = [Environment]::GetFolderPath('MyDocuments')
if ([string]::IsNullOrWhiteSpace($FreezeDir)) {
    $FreezeDir = Join-Path $myDocs 'AuditArchives\ImmuneRegulatoryAtlas\_registry_freeze'
}
if ([string]::IsNullOrWhiteSpace($BundleDir)) {
    $BundleDir = Join-Path $myDocs 'AuditArchives\ImmuneRegulatoryAtlas\_bundles\pilot_audit_20261223_205750Z'
}
if ([string]::IsNullOrWhiteSpace($OutputJson)) {
    $stamp = (Get-Date).ToUniversalTime().ToString('yyyyMMdd_HHmmssZ')
    $OutputJson = Join-Path (Split-Path -Parent $FreezeDir) ("release_readiness_{0}.json" -f $stamp)
}

$ignoredSet = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
foreach ($item in @($IgnoredDriftFiles)) {
    if (-not [string]::IsNullOrWhiteSpace($item)) {
        [void]$ignoredSet.Add($item.Trim())
    }
}
$ignoredList = @($ignoredSet | Sort-Object)

$searchDirs = @(
    if (-not [string]::IsNullOrWhiteSpace($ScriptDir)) { $ScriptDir }
    $PWD.Path
    $FreezeDir
) | Select-Object -Unique

function Resolve-Script([string]$Name) {
    foreach ($d in $searchDirs) {
        if ([string]::IsNullOrWhiteSpace($d)) { continue }
        $candidate = Join-Path $d $Name
        if (Test-Path -LiteralPath $candidate -PathType Leaf) {
            return (Resolve-Path -LiteralPath $candidate).Path
        }
    }
    throw "Required script not found: $Name"
}

$utf8NoBom = New-Object System.Text.UTF8Encoding($false, $true)
$tempDir   = Join-Path ([System.IO.Path]::GetTempPath()) ("pilot_readiness_{0}" -f ([guid]::NewGuid().ToString('N')))
[void][System.IO.Directory]::CreateDirectory($tempDir)

$stepSpecs = @(
    @{ Name = 'AuditSuites';       File = 'Invoke-AuditSuites.ps1' }
    @{ Name = 'RegistryManifests'; File = 'Verify-RegistryManifests.ps1' }
    @{ Name = 'PilotAuditBundle';  File = 'Verify-PilotAuditBundle.ps1' }
    @{ Name = 'BundleToFreezeDiff';  File = 'Compare-BundleToFreeze.ps1' }
)

$steps       = New-Object System.Collections.Generic.List[PSObject]
$failedSteps = 0

try {
    foreach ($spec in $stepSpecs) {
        $scriptPath = Resolve-Script -Name $spec.File
        $stepJson   = Join-Path $tempDir ($spec.Name + '.json')

        $invokeParams = @{}
        switch ($spec.Name) {
            'AuditSuites' {
                if (-not [string]::IsNullOrWhiteSpace($ScriptDir)) { $invokeParams['SuiteDir'] = $ScriptDir }
                $invokeParams['OutputJson'] = $stepJson
                if ($AllowMissingReconciled) { $invokeParams['AllowMissingReconciled'] = $true }
            }
            'RegistryManifests' {
                $invokeParams['FreezeDir']  = $FreezeDir
                $invokeParams['OutputJson'] = $stepJson
                if ($IncludeUntrackedCsvCheck) { $invokeParams['IncludeUntrackedCsvCheck'] = $true }
            }
            'PilotAuditBundle' {
                $invokeParams['BundleDir']  = $BundleDir
                $invokeParams['OutputJson'] = $stepJson
                if ($FailOnUntrackedCsv) { $invokeParams['FailOnUntrackedCsv'] = $true }
            }
            'BundleToFreezeDiff' {
                $invokeParams['BundleDir']  = $BundleDir
                $invokeParams['FreezeDir']  = $FreezeDir
                $invokeParams['OutputJson'] = $stepJson
                $invokeParams['ExcludeFiles'] = $ignoredList
            }
        }

        $sw        = [System.Diagnostics.Stopwatch]::StartNew()
        $exitOk    = $true
        $errorText = ''
        $stepData  = $null

        try {
            & $scriptPath @invokeParams | Out-Null
        }
        catch {
            $exitOk    = $false
            $errorText = $_.Exception.Message
        }
        finally {
            $sw.Stop()
        }

        if (Test-Path -LiteralPath $stepJson -PathType Leaf) {
            $stepData = (Get-Content -LiteralPath $stepJson -Raw) | ConvertFrom-Json
        }

        $ignoredApplied = @()
        $stepStatus     = if ($exitOk) { 'PASSED' } else { 'FAILED' }

        if ($spec.Name -eq 'BundleToFreezeDiff' -and $null -ne $stepData -and $null -ne $stepData.Diffs) {
            $ignoredApplied = $ignoredList
            $relevantDiffs  = @(
                $stepData.Diffs | Where-Object { -not $ignoredSet.Contains($_.FileName) }
            )
            $relevantDrift  = @(
                $relevantDiffs | Where-Object { $_.Status -ne 'MATCH' }
            )
            $stepStatus = if ($relevantDrift.Count -eq 0) { 'PASSED' } else { 'FAILED' }
            if ($stepStatus -eq 'PASSED') {
                $errorText = ''
            }
            else {
                $errorText = 'Relevant drift outside allowlist: ' + (($relevantDrift | ForEach-Object { "$($_.FileName)=$($_.Status)" }) -join ', ')
            }
        }

        if ($stepStatus -ne 'PASSED') { $failedSteps++ }

        $steps.Add([PSCustomObject]@{
            Step           = $spec.Name
            ScriptPath     = $scriptPath
            Status         = $stepStatus
            OriginalExitOk = $exitOk
            IgnoredInGate  = $ignoredApplied
            DurationMs     = [long]$sw.ElapsedMilliseconds
            Error          = $errorText
            Report         = $stepData
        })
    }

    $overallStatus = if ($failedSteps -eq 0) { 'READY' } else { 'BLOCKED' }
    $report = [PSCustomObject]@{
        OverallStatus     = $overallStatus
        FailedSteps       = $failedSteps
        IgnoredDriftFiles = $ignoredList
        FreezeDir         = $FreezeDir
        BundleDir         = $BundleDir
        CalibrationLocked = 'false'
        TimestampUtc      = (Get-Date).ToUniversalTime().ToString('o')
        Steps             = @($steps)
    }

    $jsonText = ($report | ConvertTo-Json -Depth 8) + "`n"
    [System.IO.File]::WriteAllText($OutputJson, $jsonText, $utf8NoBom)

    $steps | Select-Object Step, Status, DurationMs, Error | Format-Table -AutoSize -Wrap
    [PSCustomObject]@{
        OverallStatus     = $overallStatus
        FailedSteps       = $failedSteps
        IgnoredDriftFiles = ($ignoredList -join ', ')
        ReportPath        = $OutputJson
        TimestampUtc      = $report.TimestampUtc
    } | Format-List

    if ($overallStatus -ne 'READY') {
        throw ("Release readiness BLOCKED ({0} failed step(s)). See report: {1}" -f $failedSteps, $OutputJson)
    }
}
finally {
    if (Test-Path -LiteralPath $tempDir -PathType Container) {
        Remove-Item -LiteralPath $tempDir -Recurse -Force -ErrorAction SilentlyContinue
    }
}
