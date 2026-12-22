# Run a synthetic end-to-end merge dry run on blinded_pilot_v2 using temporary
# stripped rater sheets (claim_id removed) and verify the strict JSON report.
function Invoke-BlindedPilotV2DryRun {
    [CmdletBinding()]
    param(
        [string]$BaseDir = (Get-Location).Path,
        [int]$Seed = 2026
    )

    $pilotCsv     = Join-Path $BaseDir 'ifng_claims_pilot_v2.csv'
    $blindedDir   = Join-Path $BaseDir 'blinded_pilot_v2'
    $manifestPath = Join-Path $BaseDir 'blinded_pilot_v2.sha256.json'
    $raterASrc    = Join-Path $blindedDir 'blinded_rater_a.csv'
    $raterBSrc    = Join-Path $blindedDir 'blinded_rater_b.csv'
    $keyCsv       = Join-Path $blindedDir 'blinded_key_adjudicator_only.csv'

    # 1. Verify the locked manifest before touching temp scoring sheets.
    $manifestCheck = Test-Sha256Manifest -TargetDir $blindedDir -ManifestPath $manifestPath
    if (-not $manifestCheck.ManifestOk) {
        throw "blinded_pilot_v2 manifest check failed: $($manifestCheck.Mismatches -join '; ')"
    }

    # 2. Create temporary stripped rater sheets in a scratch folder (never mutating blinded_pilot_v2).
    $scratchDir = Join-Path ([System.IO.Path]::GetTempPath()) ('ifng_e2e_v2_' + [Guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $scratchDir -Force | Out-Null

    try {
        $labels = @('supported', 'conditionally_supported', 'contradicted', 'inconclusive')
        $rng = New-Object System.Random($Seed)

        $buildStrippedSheet = {
            param([string]$SourceCsv, [string]$OutCsv, [double]$AgreementRate)

            $rows = @(Import-Csv -LiteralPath $SourceCsv)
            $stripped = foreach ($r in $rows) {
                $idxA = $rng.Next($labels.Count)
                $lblA = $labels[$idxA]
                $lblB = if ($AgreementRate -eq 1.0) {
                    $lblA
                }
                else {
                    if ($rng.NextDouble() -lt $AgreementRate) { $lblA }
                    else { $labels[($idxA + 1) % $labels.Count] }
                }

                [PSCustomObject]@{
                    blind_id     = $r.blind_id
                    rating_label = if ($SourceCsv -eq $raterASrc) { $lblA } else { $lblB }
                    rater_notes  = 'synthetic_e2e'
                }
            }

            $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
            $csvText = (($stripped | ConvertTo-Csv -NoTypeInformation) -join "`n") + "`n"
            [System.IO.File]::WriteAllText($OutCsv, $csvText, $utf8NoBom)
        }

        # Generate independent synthetic labels per claim using blinded_key_adjudicator_only.csv.
        $keyRows = @(Import-Csv -LiteralPath $keyCsv)
        $claimLabels = @{}
        foreach ($k in $keyRows) {
            $idxA = $rng.Next($labels.Count)
            $lblA = $labels[$idxA]
            # ~80% agreement, ~20% controlled conflict for adjudication testing.
            $lblB = if ($rng.NextDouble() -lt 0.80) { $lblA } else { $labels[($idxA + 1) % $labels.Count] }
            $claimLabels[[string]$k.claim_id] = @{ A = $lblA; B = $lblB }
        }

        $writeStrippedForKeyCol = {
            param([string]$SourceCsv, [string]$KeyCol, [string]$RaterKey, [string]$OutCsv)

            $keyLookup = @{}
            foreach ($k in $keyRows) {
                $keyLookup[[string]$k.$KeyCol] = [string]$k.claim_id
            }

            $rows = @(Import-Csv -LiteralPath $SourceCsv)
            $stripped = foreach ($r in $rows) {
                $bid = [string]$r.blind_id
                $cid = $keyLookup[$bid]
                [PSCustomObject]@{
                    blind_id     = $bid
                    rating_label = $claimLabels[$cid][$RaterKey]
                    rater_notes  = 'synthetic_e2e'
                }
            }

            $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
            $csvText = (($stripped | ConvertTo-Csv -NoTypeInformation) -join "`n") + "`n"
            [System.IO.File]::WriteAllText($OutCsv, $csvText, $utf8NoBom)
        }

        $tempRaterA = Join-Path $scratchDir 'stripped_rater_a.csv'
        $tempRaterB = Join-Path $scratchDir 'stripped_rater_b.csv'
        $tempMerged = Join-Path $scratchDir 'merged_v2_e2e.csv'
        $tempReport = Join-Path $scratchDir 'report_v2_e2e.json'

        & $writeStrippedForKeyCol $raterASrc 'rater_a_blind' 'A' $tempRaterA
        & $writeStrippedForKeyCol $raterBSrc 'rater_b_blind' 'B' $tempRaterB

        # Confirm claim_id was truly stripped from both temp sheets.
        $colsA = (Import-Csv -LiteralPath $tempRaterA | Select-Object -First 1).PSObject.Properties.Name
        $colsB = (Import-Csv -LiteralPath $tempRaterB | Select-Object -First 1).PSObject.Properties.Name
        if ($colsA -contains 'claim_id' -or $colsB -contains 'claim_id') {
            throw 'Temporary rater sheets still contain claim_id.'
        }

        # 3. Merge via KeyCsvPath and run Get-CohensKappa.
        $mergeRes = Merge-BlindedRatings `
            -PilotCsvPath   $pilotCsv `
            -RaterACsvPath  $tempRaterA `
            -RaterBCsvPath  $tempRaterB `
            -KeyCsvPath     $keyCsv `
            -OutputCsvPath  $tempMerged `
            -ReportJsonPath $tempReport

        # 4. Verify JSON report schema, strict RFC 8259 (no NaN/Infinity), and merged row count.
        $rawJson = Get-Content -LiteralPath $tempReport -Raw
        if ($rawJson -match '\b(NaN|Infinity|-Infinity)\b') {
            throw "JSON report contains non-RFC-8259 token: $rawJson"
        }
        $report = $rawJson | ConvertFrom-Json
        $mergedRows = @(Import-Csv -LiteralPath $tempMerged)

        $agreedCount   = @($mergedRows | Where-Object { $_.notes_status -eq 'agreed' }).Count
        $conflictCount = @($mergedRows | Where-Object { $_.notes_status -eq 'needs_adjudication' }).Count

        if ($report.pilot_claims_count -ne $mergedRows.Count) {
            throw "Report pilot_claims_count ($($report.pilot_claims_count)) != merged count ($($mergedRows.Count))."
        }
        if ($report.conflicts_count -ne $conflictCount) {
            throw "Report conflicts_count ($($report.conflicts_count)) != needs_adjudication rows ($conflictCount)."
        }

        [PSCustomObject]@{
            ManifestOk        = $manifestCheck.ManifestOk
            ScratchDir        = $scratchDir
            UsedKeyMapping    = $report.used_key_mapping
            PilotClaimsCount  = $report.pilot_claims_count
            RatedPairsCount   = $report.kappa_summary.rated_pairs_count
            CategoriesCount   = $report.kappa_summary.categories_count
            AgreedCount       = $agreedCount
            ConflictsCount    = $report.conflicts_count
            ObservedAgree     = $report.kappa_summary.observed_agree
            ExpectedAgree     = $report.kappa_summary.expected_agree
            Kappa             = $report.kappa_summary.kappa
            CiLower           = $report.kappa_summary.ci_lower
            CiUpper           = $report.kappa_summary.ci_upper
            MeetsThreshold    = $report.kappa_summary.meets_threshold
            JsonRfc8259Valid  = $true
        }
    }
    finally {
        if (Test-Path -LiteralPath $scratchDir) {
            Remove-Item -LiteralPath $scratchDir -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}
