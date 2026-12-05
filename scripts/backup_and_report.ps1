<#
.SYNOPSIS
    Creates a verified Git bundle with rotation and writes the daily JSON report
    for the Immune Regulatory Atlas repository.

.PARAMETER KeepBundles
    Number of most recent .bundle files to retain in the backup directory. Default is 5.

.PARAMETER SkipVerify
    Skips running `git bundle verify` after creating the bundle.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $false)]
    [ValidateRange(1, 100)]
    [int]$KeepBundles = 5,

    [Parameter(Mandatory = $false)]
    [switch]$SkipVerify
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = "C:\Users\Yakov Krelin\Documents\Immune Regulatory Atlas"
$bundleDir = Join-Path -Path $env:USERPROFILE -ChildPath "Backups\ImmuneRegulatoryAtlas"
$reportDir = Join-Path -Path $repoRoot -ChildPath "reports"

$nowLocal = Get-Date
$dateStamp = $nowLocal.ToString("yyyy-MM-dd")
$timestamp = $nowLocal.ToString("yyyyMMdd_HHmmss")

$bundleName = "immune_regulatory_atlas_${timestamp}.bundle"
$bundlePath = Join-Path -Path $bundleDir -ChildPath $bundleName
$reportPath = Join-Path -Path $reportDir -ChildPath "daily_report_${dateStamp}.json"

if (-not (Test-Path -LiteralPath (Join-Path -Path $repoRoot -ChildPath ".git"))) {
    throw "Git repository not found at: $repoRoot"
}

New-Item -ItemType Directory -Path $bundleDir -Force | Out-Null
New-Item -ItemType Directory -Path $reportDir -Force | Out-Null

Push-Location -LiteralPath $repoRoot
try {
    & git bundle create $bundlePath --all
    if ($LASTEXITCODE -ne 0) {
        throw "git bundle create failed with exit code $LASTEXITCODE."
    }

    $verified = $false
    if (-not $SkipVerify) {
        & git bundle verify $bundlePath
        if ($LASTEXITCODE -ne 0) {
            throw "git bundle verify failed with exit code $LASTEXITCODE."
        }
        $verified = $true
    }

    $existingBundles = @(
        Get-ChildItem -LiteralPath $bundleDir -Filter "immune_regulatory_atlas_*.bundle" -File |
            Sort-Object -Property LastWriteTime -Descending
    )

    $rotatedBundles = @()
    if ($existingBundles.Count -gt $KeepBundles) {
        $toRemove = @($existingBundles | Select-Object -Skip $KeepBundles)
        foreach ($oldBundle in $toRemove) {
            Remove-Item -LiteralPath $oldBundle.FullName -Force
            $rotatedBundles += $oldBundle.Name
            Write-Output "Rotated old bundle: $($oldBundle.Name)"
        }
    }

    $retainedBundles = @(
        Get-ChildItem -LiteralPath $bundleDir -Filter "immune_regulatory_atlas_*.bundle" -File |
            Sort-Object -Property LastWriteTime -Descending |
            Select-Object -ExpandProperty Name
    )

    $branchName = (& git rev-parse --abbrev-ref HEAD).Trim()
    $headHash = (& git rev-parse HEAD).Trim()
    $headSubject = (& git log -1 --pretty=%s).Trim()
    $statusPorcelain = @(& git status --porcelain)
    $bundleItem = Get-Item -LiteralPath $bundlePath

    $reportObj = [ordered]@{
        generated_at_utc  = $nowLocal.ToUniversalTime().ToString("o")
        generated_local   = $nowLocal.ToString("o")
        date              = $dateStamp
        repository        = "Immune Regulatory Atlas"
        repo_root         = $repoRoot
        branch            = $branchName
        head_commit       = $headHash
        head_subject      = $headSubject
        dirty_tree        = ($statusPorcelain.Count -gt 0)
        dirty_files       = $statusPorcelain
        bundle_created    = $bundlePath
        bundle_verified   = $verified
        bundle_size_bytes = $bundleItem.Length
        keep_bundles      = $KeepBundles
        rotated_bundles   = $rotatedBundles
        retained_bundles  = $retainedBundles
    }

    $reportObj | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $reportPath -Encoding UTF8
    Write-Output "Created bundle: $bundlePath ($($bundleItem.Length) bytes)"
    Write-Output "Wrote daily JSON report: $reportPath"
}
finally {
    Pop-Location
}
