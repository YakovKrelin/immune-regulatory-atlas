function Export-AdjudicationQueue {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string]$MergedCsvPath,

        [Parameter(Mandatory)]
        [string]$QueueCsvPath
    )

    $rows = @(Import-Csv -LiteralPath $MergedCsvPath)
    $queueRows = @(
        $rows |
            Where-Object { ([string]$_.notes_status).Trim() -eq 'needs_adjudication' } |
            ForEach-Object {
                $notesProp = $_.PSObject.Properties['adjudicator_notes']
                $existingNotes = if ($notesProp) { [string]$notesProp.Value } else { '' }

                [PSCustomObject]@{
                    claim_id           = [string]$_.claim_id
                    problem_id         = [string]$_.problem_id
                    exposure           = [string]$_.exposure
                    readout            = [string]$_.readout
                    direction          = [string]$_.direction
                    evidence_cutoff    = [string]$_.evidence_cutoff
                    source_ref         = [string]$_.source_ref
                    independence_group = [string]$_.independence_group
                    rater_a_label      = [string]$_.rater_a_label
                    rater_b_label      = [string]$_.rater_b_label
                    adjudicator_label  = [string]$_.adjudicator_label
                    adjudicator_notes  = $existingNotes
                }
            }
    )

    $parentDir = Split-Path -Parent $QueueCsvPath
    if (-not [string]::IsNullOrWhiteSpace($parentDir) -and -not (Test-Path -LiteralPath $parentDir)) {
        New-Item -ItemType Directory -Path $parentDir -Force | Out-Null
    }

    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    if ($queueRows.Count -gt 0) {
        $csvText = (($queueRows | ConvertTo-Csv -NoTypeInformation) -join "`n") + "`n"
    }
    else {
        $header = 'claim_id,problem_id,exposure,readout,direction,evidence_cutoff,source_ref,independence_group,rater_a_label,rater_b_label,adjudicator_label,adjudicator_notes'
        $csvText = $header + "`n"
    }
    [System.IO.File]::WriteAllText($QueueCsvPath, $csvText, $utf8NoBom)

    [PSCustomObject]@{
        QueueCsvPath   = $QueueCsvPath
        ConflictsCount = $queueRows.Count
    }
}

function Import-AdjudicationResolution {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string]$MergedCsvPath,

        [Parameter(Mandatory)]
        [string]$QueueCsvPath,

        [Parameter(Mandatory)]
        [string]$OutputCsvPath,

        [string[]]$AllowedLabels = @('supported', 'conditionally_supported', 'contradicted', 'inconclusive'),

        [switch]$StrictAllowedLabels,

        [switch]$UpdateStatusLabel
    )

    $mergedRows = @(Import-Csv -LiteralPath $MergedCsvPath)
    $queueRows  = @(Import-Csv -LiteralPath $QueueCsvPath)

    $resolutionMap = @{}
    $notesMap      = @{}
    $invalidLabels = New-Object System.Collections.Generic.List[string]

    foreach ($q in $queueRows) {
        $cid = ([string]$q.claim_id).Trim()
        if ([string]::IsNullOrWhiteSpace($cid)) { continue }

        $adj = ([string]$q.adjudicator_label).Trim()
        if (-not [string]::IsNullOrWhiteSpace($adj)) {
            if ($StrictAllowedLabels -and ($AllowedLabels -notcontains $adj)) {
                $invalidLabels.Add("$cid -> $adj") | Out-Null
                continue
            }
            $resolutionMap[$cid] = $adj
        }

        $notesProp = $q.PSObject.Properties['adjudicator_notes']
        if ($notesProp) {
            $notesMap[$cid] = ([string]$notesProp.Value).Trim()
        }
    }

    if ($invalidLabels.Count -gt 0) {
        throw "Invalid adjudicator_label values: $($invalidLabels -join '; ')"
    }

    $appliedCount   = 0
    $remainingQueue = 0
    $agreedCount    = 0

    $finalRows = foreach ($row in $mergedRows) {
        $cid       = ([string]$row.claim_id).Trim()
        $raterA    = ([string]$row.rater_a_label).Trim()
        $raterB    = ([string]$row.rater_b_label).Trim()
        $adjLabel  = ([string]$row.adjudicator_label).Trim()
        $notesStat = ([string]$row.notes_status).Trim()
        $statusLbl = [string]$row.status_label

        if ($resolutionMap.ContainsKey($cid)) {
            $adjLabel = $resolutionMap[$cid]
            $notesStat = 'adjudicated'
            $appliedCount += 1
            if ($UpdateStatusLabel) {
                $statusLbl = $adjLabel
            }
        }
        elseif (-not [string]::IsNullOrWhiteSpace($adjLabel)) {
            $notesStat = 'adjudicated'
            if ($UpdateStatusLabel) {
                $statusLbl = $adjLabel
            }
        }
        elseif ($notesStat -eq 'needs_adjudication') {
            $remainingQueue += 1
        }
        elseif (-not [string]::IsNullOrWhiteSpace($raterA) -and -not [string]::IsNullOrWhiteSpace($raterB) -and ($raterA -eq $raterB)) {
            $agreedCount += 1
        }

        $existingNotesProp = $row.PSObject.Properties['adjudicator_notes']
        $adjNotes = if ($notesMap.ContainsKey($cid)) {
            $notesMap[$cid]
        }
        elseif ($existingNotesProp) {
            [string]$existingNotesProp.Value
        }
        else {
            ''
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
            status_label          = $statusLbl
            rater_a_label         = $raterA
            rater_b_label         = $raterB
            adjudicator_label     = $adjLabel
            adjudicator_notes     = $adjNotes
            notes_status          = $notesStat
        }
    }

    $parentDir = Split-Path -Parent $OutputCsvPath
    if (-not [string]::IsNullOrWhiteSpace($parentDir) -and -not (Test-Path -LiteralPath $parentDir)) {
        New-Item -ItemType Directory -Path $parentDir -Force | Out-Null
    }

    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    $finalArr  = @($finalRows)
    $csvText   = (($finalArr | ConvertTo-Csv -NoTypeInformation) -join "`n") + "`n"
    [System.IO.File]::WriteAllText($OutputCsvPath, $csvText, $utf8NoBom)

    $finalAdjudicated = @($finalArr | Where-Object { $_.notes_status -eq 'adjudicated' }).Count
    $finalPending     = @($finalArr | Where-Object { $_.notes_status -eq 'needs_adjudication' }).Count

    [PSCustomObject]@{
        OutputCsvPath     = $OutputCsvPath
        TotalClaims       = $finalArr.Count
        AgreedClaims      = $agreedCount
        AppliedFromQueue  = $appliedCount
        AdjudicatedClaims = $finalAdjudicated
        RemainingQueue    = $finalPending
    }
}
