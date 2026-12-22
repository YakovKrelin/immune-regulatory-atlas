# scripts/verify_v121_contract.ps1
# Verify V121 golden scoring contract (reference_scoring.py), AST parse health,
# and single-source consolidation of Get-ScoreWithCustomExponentsV121.

[CmdletBinding()]
param(
    [string]$ProjectRoot = (Get-Location).Path,
    [string[]]$ExtraScriptPaths = @(),
    [string[]]$AllowedDefinitionPaths = @(
        'v121_contract/ScoringContract.V121.Canonical.ps1'
        'v121_core_engine.ps1'
        'v121_unified_profiles_comparison.ps1'
    ),
    [string[]]$AllowedDefinitionPrefixes = @(
        'archive/'
    )
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$resolvedRoot = (Resolve-Path -LiteralPath $ProjectRoot).Path
$venvPy = Join-Path $resolvedRoot '.venv\Scripts\python.exe'
$pyExe = if (Test-Path -LiteralPath $venvPy) { $venvPy } else { 'python' }
$refScript = Join-Path $resolvedRoot 'v121_contract\reference_scoring.py'

if (-not (Test-Path -LiteralPath $refScript)) {
    throw "Missing V121 reference scoring script at '$refScript'."
}

Write-Host "=== Verify V121 golden scoring contract ==="
& $pyExe $refScript
if ($LASTEXITCODE -ne 0) {
    throw "V121 reference_scoring.py contract check failed with exit code $LASTEXITCODE."
}

$v121Scripts = @(
    'RUN_V121_FULL_AUDIT.ps1'
    'v121_core_engine.ps1'
    'v121_unified_profiles_comparison.ps1'
    'v121_ifng_experiment.ps1'
    'v121_il1b_export_run.ps1'
    'v121_il1b_factorial_and_matrix.ps1'
    'v121_sensitivity_audit.ps1'
    'v121_tnf_conflict_run.ps1'
    'v121_write_unified_md.ps1'
    'v121_contract\ScoringContract.V121.Canonical.ps1'
    'v121_contract\Invoke-V121ReleaseGate.ps1'
) + $ExtraScriptPaths

$parseFailures = New-Object System.Collections.Generic.List[string]
$missingScripts = New-Object System.Collections.Generic.List[string]

Write-Host "=== Verify V121 PowerShell AST parse errors ==="
foreach ($rel in $v121Scripts) {
    $fullPath = if ([System.IO.Path]::IsPathRooted($rel)) { $rel } else { Join-Path $resolvedRoot $rel }
    if (-not (Test-Path -LiteralPath $fullPath)) {
        $missingScripts.Add($rel)
        Write-Warning "Missing script (skipped): $rel"
        continue
    }

    $tokens = $null
    $errors = $null
    [System.Management.Automation.Language.Parser]::ParseFile($fullPath, [ref]$tokens, [ref]$errors) | Out-Null

    if ($errors.Count -gt 0) {
        Write-Host "FAIL: $rel ($($errors.Count) parse error(s))"
        foreach ($err in $errors) {
            $msg = "{0}:{1}:{2} - {3}" -f $rel, $err.Extent.StartLineNumber, $err.Extent.StartColumnNumber, $err.Message
            Write-Host "  $msg"
            $parseFailures.Add($msg)
        }
    } else {
        Write-Host "PASS: $rel (0 parse errors)"
    }
}

if ($parseFailures.Count -gt 0) {
    throw ("V121 AST parse verification failed:`n" + ($parseFailures -join "`n"))
}

Write-Host "=== Verify Get-ScoreWithCustomExponentsV121 AST consolidation ==="
$normalizedAllowed = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
foreach ($p in $AllowedDefinitionPaths) {
    [void]$normalizedAllowed.Add(($p -replace '\\', '/').TrimStart('./'))
}
$normalizedPrefixes = @(
    foreach ($pfx in $AllowedDefinitionPrefixes) {
        ($pfx -replace '\\', '/').TrimStart('./')
    }
)

$psFiles = Get-ChildItem -Path $resolvedRoot -Recurse -Filter '*.ps1' -File -Force -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -notmatch '\\\.git\\|\\\.venv\\|__pycache__|\\\.pytest_cache\\' }

$disallowedDefs = New-Object System.Collections.Generic.List[string]
$allowedDefsFound = 0

foreach ($f in $psFiles) {
    $tokens = $null
    $errors = $null
    $ast = [System.Management.Automation.Language.Parser]::ParseFile($f.FullName, [ref]$tokens, [ref]$errors)
    if ($errors.Count -gt 0) { continue }

    $fns = $ast.FindAll({
        param($n)
        $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and
        $n.Name -eq 'Get-ScoreWithCustomExponentsV121'
    }, $true)

    foreach ($fn in $fns) {
        $rel = ($f.FullName.Substring($resolvedRoot.Length).TrimStart('\', '/')) -replace '\\', '/'
        $isAllowed = $normalizedAllowed.Contains($rel)
        if (-not $isAllowed) {
            foreach ($pfx in $normalizedPrefixes) {
                if ($rel.StartsWith($pfx, [System.StringComparison]::OrdinalIgnoreCase)) {
                    $isAllowed = $true
                    break
                }
            }
        }

        if ($isAllowed) {
            $allowedDefsFound++
            Write-Host ("ALLOW: {0}:{1}" -f $rel, $fn.Extent.StartLineNumber)
        } else {
            $entry = "{0}:{1}" -f $rel, $fn.Extent.StartLineNumber
            Write-Host "FAIL: Disallowed Get-ScoreWithCustomExponentsV121 definition at $entry"
            $disallowedDefs.Add($entry)
        }
    }
}

if ($disallowedDefs.Count -gt 0) {
    throw ("Found disallowed Get-ScoreWithCustomExponentsV121 definition(s):`n" + ($disallowedDefs -join "`n"))
}

Write-Host "PASS: AST consolidation check succeeded ($allowedDefsFound allowed definition(s), 0 disallowed)."

if ($missingScripts.Count -gt 0) {
    Write-Host ("Completed with {0} missing optional V121 script(s)." -f $missingScripts.Count)
} else {
    Write-Host "PASS: All V121 contract and AST checks succeeded."
}
