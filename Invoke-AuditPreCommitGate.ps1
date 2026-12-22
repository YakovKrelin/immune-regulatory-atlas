[CmdletBinding()]
param(
    [string]$BaseDir = (Get-Location).Path
)

$ErrorActionPreference = 'Stop'

$auditLog        = Join-Path $BaseDir 'audit_log.jsonl'
$logSidecarJson  = Join-Path $BaseDir 'audit_log.jsonl.sha256.json'
$finalAuditJson  = Join-Path $BaseDir 'ifng_claims_pilot_v2_final.audit.sha256.json'
$integrityScript = Join-Path $BaseDir 'Test-AuditLogIntegrity.ps1'

$failures = New-Object System.Collections.Generic.List[string]
$summary  = New-Object System.Collections.Generic.List[object]

# 1. Test-AuditLogIntegrity
$logOk         = $true
$validEntries  = 0
$malformedJson = 0
$nullArtifacts = 0

if (Test-Path -LiteralPath $integrityScript) {
    & powershell.exe -NoProfile -NonInteractive -File $integrityScript
    if ($LASTEXITCODE -ne 0) {
        $logOk = $false
        $failures.Add("Test-AuditLogIntegrity.ps1 exited with code $LASTEXITCODE") | Out-Null
    }
}
elseif (-not (Test-Path -LiteralPath $auditLog)) {
    $logOk = $false
    $failures.Add("Missing audit log: $auditLog") | Out-Null
}
else {
    $lineNum = 0
    foreach ($rawLine in (Get-Content -LiteralPath $auditLog)) {
        $lineNum += 1
        $trimmed = $rawLine.Trim()
        if ([string]::IsNullOrWhiteSpace($trimmed)) { continue }

        $obj = $null
        try {
            $obj = $trimmed | ConvertFrom-Json
        }
        catch {
            $malformedJson += 1
            $failures.Add("audit_log.jsonl line ${lineNum}: malformed JSON") | Out-Null
            continue
        }

        $artifacts = @($obj.artifacts)
        $hasNullOrEmpty = ($artifacts.Count -eq 0) -or (@($artifacts | Where-Object { $null -eq $_ }).Count -gt 0)
        if ($hasNullOrEmpty) {
            $nullArtifacts += 1
            $failures.Add("audit_log.jsonl line ${lineNum}: null or empty artifacts") | Out-Null
            continue
        }

        $validEntries += 1
    }
    if (($malformedJson + $nullArtifacts) -gt 0) { $logOk = $false }
}

$summary.Add([PSCustomObject]@{
    Gate   = 'Test-AuditLogIntegrity'
    Passed = $logOk
    Detail = if (Test-Path -LiteralPath $integrityScript) { 'script_gate' } else { "valid=$validEntries, malformed=$malformedJson, null_artifacts=$nullArtifacts" }
}) | Out-Null

# 2. Verify audit_log.jsonl against audit_log.jsonl.sha256.json
$logHashOk = $false
$logDetail = ''
if (-not (Test-Path -LiteralPath $logSidecarJson)) {
    $logDetail = 'missing sidecar'
    $failures.Add("Missing log sidecar: $logSidecarJson") | Out-Null
}
else {
    $sidecar  = Get-Content -LiteralPath $logSidecarJson -Raw | ConvertFrom-Json
    $artifact = $sidecar.artifact
    $logPath  = if ($null -ne $artifact -and -not [string]::IsNullOrWhiteSpace([string]$artifact.file)) {
        Join-Path $BaseDir ([string]$artifact.file)
    } else { $null }

    if ($null -eq $artifact -or [string]::IsNullOrWhiteSpace($logPath) -or -not (Test-Path -LiteralPath $logPath)) {
        $logDetail = 'missing target file'
        $failures.Add("Missing target file from sidecar: $logPath") | Out-Null
    }
    else {
        $info          = Get-Item -LiteralPath $logPath
        $actualHash    = (Get-FileHash -LiteralPath $info.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        $expectedHash  = ([string]$artifact.sha256).ToLowerInvariant()
        $actualBytes   = [int64]$info.Length
        $expectedBytes = [int64]$artifact.bytes

        $hashMatch  = ($actualHash -eq $expectedHash)
        $bytesMatch = ($actualBytes -eq $expectedBytes)
        $logHashOk  = ($hashMatch -and $bytesMatch)
        $logDetail  = "$($info.Name) hash=$hashMatch bytes=$bytesMatch"
        if (-not $logHashOk) {
            $failures.Add("audit_log.jsonl sidecar mismatch (hash=$hashMatch, bytes=$bytesMatch)") | Out-Null
        }
    }
}

$summary.Add([PSCustomObject]@{
    Gate   = 'audit_log.jsonl.sha256.json'
    Passed = $logHashOk
    Detail = $logDetail
}) | Out-Null

# 3. Verify final CSV & queue against ifng_claims_pilot_v2_final.audit.sha256.json
$finalAuditOk = $false
$finalDetail  = ''
if (-not (Test-Path -LiteralPath $finalAuditJson)) {
    $finalDetail = 'missing audit JSON'
    $failures.Add("Missing final audit JSON: $finalAuditJson") | Out-Null
}
else {
    $audit    = Get-Content -LiteralPath $finalAuditJson -Raw | ConvertFrom-Json
    $entries  = @($audit.artifacts | Where-Object { $null -ne $_ })
    $required = @('ifng_claims_pilot_v2_final.csv', 'adjudication_queue_v2.csv')
    $names    = @($entries | ForEach-Object { ([string]$_.file).ToLowerInvariant() })
    $missing  = @($required | Where-Object { $names -notcontains $_.ToLowerInvariant() })

    $allMatch = ($entries.Count -gt 0) -and ($missing.Count -eq 0)
    foreach ($entry in $entries) {
        $p = Join-Path $BaseDir ([string]$entry.file)
        if (-not (Test-Path -LiteralPath $p)) {
            $allMatch = $false
            $failures.Add("Final audit missing file: $($entry.file)") | Out-Null
            continue
        }
        $info         = Get-Item -LiteralPath $p
        $actualHash   = (Get-FileHash -LiteralPath $info.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        $expectedHash = ([string]$entry.sha256).ToLowerInvariant()
        if (($actualHash -ne $expectedHash) -or ([int64]$info.Length -ne [int64]$entry.bytes)) {
            $allMatch = $false
            $failures.Add("Final audit mismatch for $($entry.file)") | Out-Null
        }
    }

    $finalAuditOk = $allMatch
    $finalDetail  = "entries=$($entries.Count), missing_required=$($missing.Count)"
}

$summary.Add([PSCustomObject]@{
    Gate   = 'final.audit.sha256.json'
    Passed = $finalAuditOk
    Detail = $finalDetail
}) | Out-Null

$summary | Format-Table -AutoSize

if ($failures.Count -gt 0) {
    throw ("Pre-commit audit gate failed:`n - " + ($failures -join "`n - "))
}
