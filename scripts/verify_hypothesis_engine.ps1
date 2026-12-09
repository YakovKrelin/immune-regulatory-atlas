param(
    [int]$MinCoverage = 90,
    [switch]$InstallCoverageIfMissing,
    [switch]$InstallPackageIfMissing
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$rootScript = Join-Path $repoRoot "verify_hypothesis_engine.ps1"

& $rootScript `
    -MinCoverage $MinCoverage `
    -InstallCoverageIfMissing:$InstallCoverageIfMissing `
    -InstallPackageIfMissing:$InstallPackageIfMissing

exit $LASTEXITCODE
