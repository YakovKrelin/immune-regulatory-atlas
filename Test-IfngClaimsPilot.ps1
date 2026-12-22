# Validate an IFN-gamma pilot claims CSV against structural, provenance, and placeholder gates.
function Test-IfngClaimsPilot {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string]$CsvPath,
        [int]$MinClaims = 30,
        [int]$MaxClaims = 60,
        [switch]$AllowPlaceholders,
        [switch]$RequireAllProblems
    )

    # Read CSV rows safely as an array even when 0 or 1 row is present.
    $rows = @(Import-Csv -LiteralPath $CsvPath)
    $errors = New-Object System.Collections.Generic.List[string]

    # Enforce non-empty and range invariants (empty set must never pass).
    if ($rows.Count -eq 0) {
        $errors.Add('ClaimsEmpty: CSV contains 0 rows')
    }
    if ($rows.Count -lt $MinClaims -or $rows.Count -gt $MaxClaims) {
        $errors.Add("ClaimsCountOutOfRange: got $($rows.Count), expected $MinClaims..$MaxClaims")
    }

    $validProblems = @('P01', 'P02', 'P03', 'P04', 'P05', 'P06', 'P07', 'P08')
    $validDirections = @('increase', 'decrease', 'bidirectional', 'null_effect', 'indeterminate')
    $seenIds = @{}
    $seenProblems = @{}

    foreach ($row in $rows) {
        $claimId = [string]$row.claim_id
        $problemId = [string]$row.problem_id
        $direction = [string]$row.direction
        $cohortId = [string]$row.cohort_id
        $independenceGroup = [string]$row.independence_group
        $evidenceCutoff = [string]$row.evidence_cutoff

        if ([string]::IsNullOrWhiteSpace($claimId)) {
            $errors.Add('MissingClaimId')
        }
        elseif ($seenIds.ContainsKey($claimId)) {
            $errors.Add("DuplicateClaimId: $claimId")
        }
        else {
            $seenIds[$claimId] = $true
        }

        if ($validProblems -notcontains $problemId) {
            $errors.Add("InvalidProblemId: $claimId -> $problemId")
        }
        else {
            $seenProblems[$problemId] = $true
        }

        if ($validDirections -notcontains $direction) {
            $errors.Add("InvalidDirection: $claimId -> $direction")
        }

        if ([string]::IsNullOrWhiteSpace($cohortId) -or [string]::IsNullOrWhiteSpace($independenceGroup)) {
            $errors.Add("MissingProvenanceOrIndependence: $claimId")
        }

        if ([string]::IsNullOrWhiteSpace($evidenceCutoff)) {
            $errors.Add("MissingEvidenceCutoff: $claimId")
        }

        # Inspect every property value directly instead of Out-String (avoids PS 5.1 truncation).
        if (-not $AllowPlaceholders) {
            $hasPlaceholder = $false
            foreach ($prop in $row.PSObject.Properties) {
                $val = [string]$prop.Value
                if ($val -match 'TODO_|PLACEHOLDER') {
                    $hasPlaceholder = $true
                    break
                }
            }
            if ($hasPlaceholder) {
                $errors.Add("PlaceholderDetected: $claimId")
            }
        }
    }

    if ($RequireAllProblems) {
        foreach ($p in $validProblems) {
            if (-not $seenProblems.ContainsKey($p)) {
                $errors.Add("MissingProblemCoverage: $p")
            }
        }
    }

    $uniqueIndependenceGroups = @(
        $rows |
            ForEach-Object { $_.independence_group } |
            Where-Object { -not [string]::IsNullOrWhiteSpace($_) } |
            Select-Object -Unique
    ).Count

    [PSCustomObject]@{
        ScientificIntegrityOk = ($errors.Count -eq 0)
        ClaimsCount           = $rows.Count
        CheckedClaimsCount    = $rows.Count
        UniqueIndependenceGrp = $uniqueIndependenceGroups
        Errors                = @($errors)
    }
}
