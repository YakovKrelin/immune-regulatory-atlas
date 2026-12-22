function Merge-BlindedRatings {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string]$PilotCsvPath,

        [Parameter(Mandatory)]
        [string]$RaterACsvPath,

        [Parameter(Mandatory)]
        [string]$RaterBCsvPath,

        [string]$KeyCsvPath,

        [Parameter(Mandatory)]
        [string]$OutputCsvPath,

        [Parameter(Mandatory)]
        [string]$ReportJsonPath,

        [double]$ConfidenceLevel = 0.95
    )

    $pilotRows  = @(Import-Csv -LiteralPath $PilotCsvPath)
    $raterARows = @(Import-Csv -LiteralPath $RaterACsvPath)
    $raterBRows = @(Import-Csv -LiteralPath $RaterBCsvPath)

    $keyMapA = @{}
    $keyMapB = @{}
    if (-not [string]::IsNullOrWhiteSpace($KeyCsvPath)) {
        if (-not (Test-Path -LiteralPath $KeyCsvPath)) {
            throw "Adjudicator key CSV not found: $KeyCsvPath"
        }
        $keyRows = @(Import-Csv -LiteralPath $KeyCsvPath)
        foreach ($k in $keyRows) {
            $cid = [string]$k.claim_id
            if ([string]::IsNullOrWhiteSpace($cid)) { continue }

            $propA      = $k.PSObject.Properties['rater_a_blind']
            $propB      = $k.PSObject.Properties['rater_b_blind']
            $propLegacy = $k.PSObject.Properties['blind_id']

            if ($propA -and -not [string]::IsNullOrWhiteSpace([string]$propA.Value)) {
                $keyMapA[[string]$propA.Value.Trim()] = $cid
            }
            if ($propB -and -not [string]::IsNullOrWhiteSpace([string]$propB.Value)) {
                $keyMapB[[string]$propB.Value.Trim()] = $cid
            }
            if ($propLegacy -and -not [string]::IsNullOrWhiteSpace([string]$propLegacy.Value)) {
                $bid = [string]$propLegacy.Value.Trim()
                if (-not $keyMapA.ContainsKey($bid)) { $keyMapA[$bid] = $cid }
                if (-not $keyMapB.ContainsKey($bid)) { $keyMapB[$bid] = $cid }
            }
        }
    }

    $buildRatingMap = {
        param([object[]]$Rows, [hashtable]$BlindToClaimMap)

        $map = @{}
        $unresolved = New-Object System.Collections.Generic.List[string]

        foreach ($r in $Rows) {
            $claimProp = $r.PSObject.Properties['claim_id']
            $blindProp = $r.PSObject.Properties['blind_id']

            $cid = if ($claimProp -and -not [string]::IsNullOrWhiteSpace([string]$claimProp.Value)) {
                [string]$claimProp.Value.Trim()
            }
            else {
                ''
            }

            if ([string]::IsNullOrWhiteSpace($cid) -and $blindProp -and -not [string]::IsNullOrWhiteSpace([string]$blindProp.Value)) {
                $bid = [string]$blindProp.Value.Trim()
                if ($BlindToClaimMap.ContainsKey($bid)) {
                    $cid = $BlindToClaimMap[$bid]
                }
                else {
                    $unresolved.Add($bid) | Out-Null
                }
            }

            if (-not [string]::IsNullOrWhiteSpace($cid)) {
                $map[$cid] = $r
            }
        }

        [PSCustomObject]@{
            Map        = $map
            Unresolved = @($unresolved)
        }
    }

    $resA = & $buildRatingMap $raterARows $keyMapA
    $resB = & $buildRatingMap $raterBRows $keyMapB

    $mapA = $resA.Map
    $mapB = $resB.Map
    $unresolvedBlindIds = @($resA.Unresolved + $resB.Unresolved | Select-Object -Unique)

    if ($unresolvedBlindIds.Count -gt 0) {
        throw "Unresolved blind_id values (missing from KeyCsvPath): $($unresolvedBlindIds -join ', ')"
    }

    $conflicts = New-Object System.Collections.Generic.List[string]
    $mergedRows = foreach ($row in $pilotRows) {
        $id = [string]$row.claim_id
        $labelA = if ($mapA.ContainsKey($id)) { [string]$mapA[$id].rating_label } else { [string]$row.rater_a_label }
        $labelB = if ($mapB.ContainsKey($id)) { [string]$mapB[$id].rating_label } else { [string]$row.rater_b_label }

        $trimA = $labelA.Trim()
        $trimB = $labelB.Trim()

        $notesStatus = [string]$row.notes_status
        if (-not [string]::IsNullOrWhiteSpace($trimA) -and -not [string]::IsNullOrWhiteSpace($trimB) -and ($trimA -ne $trimB)) {
            $conflicts.Add($id) | Out-Null
            $notesStatus = 'needs_adjudication'
        }
        elseif (-not [string]::IsNullOrWhiteSpace($trimA) -and -not [string]::IsNullOrWhiteSpace($trimB) -and ($trimA -eq $trimB)) {
            $notesStatus = 'agreed'
        }

        [PSCustomObject]@{
            claim_id              = $row.claim_id
            problem_id            = $row.problem_id
            problem_label         = $row.problem_label
            axis_8plus8_primary   = $row.axis_8plus8_primary
            axis_8plus8_secondary = $row.axis_8plus8_secondary
            exposure              = $row.exposure
            readout               = $row.readout
            direction             = $row.direction
            context_species       = $row.context_species
            context_tissue        = $row.context_tissue
            context_cell_type     = $row.context_cell_type
            context_condition     = $row.context_condition
            evidence_cutoff       = $row.evidence_cutoff
            cohort_id             = $row.cohort_id
            dataset_accession     = $row.dataset_accession
            source_ref            = $row.source_ref
            independence_group    = $row.independence_group
            evidence_tier         = $row.evidence_tier
            status_label          = $row.status_label
            rater_a_label         = $trimA
            rater_b_label         = $trimB
            adjudicator_label     = [string]$row.adjudicator_label
            notes_status          = $notesStatus
        }
    }

    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    $mergedArr = @($mergedRows)
    $csvText = ($mergedArr | ConvertTo-Csv -NoTypeInformation) -join "`n"
    [System.IO.File]::WriteAllText($OutputCsvPath, $csvText + "`n", $utf8NoBom)

    $kappaStats = Get-CohensKappa `
        -RaterA @($mergedArr.rater_a_label) `
        -RaterB @($mergedArr.rater_b_label) `
        -ConfidenceLevel $ConfidenceLevel

    $normalizeDouble = {
        param([double]$v)
        if ([double]::IsNaN($v) -or [double]::IsInfinity($v)) { $null } else { $v }
    }

    $report = [ordered]@{
        generated_utc      = [DateTime]::UtcNow.ToString('o')
        pilot_claims_count = $mergedArr.Count
        used_key_mapping   = (-not [string]::IsNullOrWhiteSpace($KeyCsvPath))
        conflicts_count    = $conflicts.Count
        conflict_claim_ids = @($conflicts)
        kappa_summary      = [ordered]@{
            rated_pairs_count = $kappaStats.RatedPairsCount
            categories_count  = $kappaStats.CategoriesCount
            observed_agree    = & $normalizeDouble $kappaStats.ObservedAgree
            expected_agree    = & $normalizeDouble $kappaStats.ExpectedAgree
            kappa             = & $normalizeDouble $kappaStats.Kappa
            std_error         = & $normalizeDouble $kappaStats.StdError
            ci_lower          = & $normalizeDouble $kappaStats.CiLower
            ci_upper          = & $normalizeDouble $kappaStats.CiUpper
            confidence_level  = $kappaStats.ConfidenceLevel
            meets_threshold   = $kappaStats.MeetsThreshold
        }
    }

    $jsonText = (($report | ConvertTo-Json -Depth 6) -replace "`r`n", "`n") + "`n"
    [System.IO.File]::WriteAllText($ReportJsonPath, $jsonText, $utf8NoBom)

    [PSCustomObject]@{
        MergedCsvPath   = $OutputCsvPath
        ReportJsonPath  = $ReportJsonPath
        ConflictsCount  = $conflicts.Count
        RatedPairsCount = $kappaStats.RatedPairsCount
        MeetsThreshold  = $kappaStats.MeetsThreshold
    }
}
