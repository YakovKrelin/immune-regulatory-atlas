$here = Split-Path -Parent $MyInvocation.MyCommand.Path
. (Join-Path $here 'Get-CohensKappa.ps1')
Remove-Item Function:\Merge-BlindedRatings -ErrorAction SilentlyContinue
. (Join-Path $here 'Merge-BlindedRatings.ps1')

Describe 'Merge-BlindedRatings' {
    $pilotHeader = 'claim_id,problem_id,problem_label,axis_8plus8_primary,axis_8plus8_secondary,exposure,readout,direction,context_species,context_tissue,context_cell_type,context_condition,evidence_cutoff,cohort_id,dataset_accession,source_ref,independence_group,evidence_tier,status_label,rater_a_label,rater_b_label,adjudicator_label,notes_status'
    $pilotRow1   = 'IFNG_P01_C01,P01,sig,PRIMARY_01,SECONDARY_01,IFNG,STAT1_pY701,increase,human,blood,monocyte,baseline,2026-06-01,COH_001,GSE900001,pmid:40000001,IG_001,mechanistic,candidate,,,,scaffold_pending_review'
    $pilotRow2   = 'IFNG_P02_C02,P02,sig,PRIMARY_01,SECONDARY_02,IFNG,HLA_DR,bidirectional,human,blood,macrophage,baseline,2026-06-01,COH_002,GSE900002,pmid:40000002,IG_002,observational,candidate,,,,scaffold_pending_review'

    It 'resolves stripped claim_id sheets via blinded_key_adjudicator_only.csv and flags conflicts' {
        $pilotPath = Join-Path $TestDrive 'pilot.csv'
        $keyPath   = Join-Path $TestDrive 'blinded_key_adjudicator_only.csv'
        $raterAPath = Join-Path $TestDrive 'blinded_rater_a.csv'
        $raterBPath = Join-Path $TestDrive 'blinded_rater_b.csv'
        $outCsvPath = Join-Path $TestDrive 'merged.csv'
        $reportPath = Join-Path $TestDrive 'report.json'

        Set-Content -LiteralPath $pilotPath -Value ($pilotHeader, $pilotRow1, $pilotRow2) -Encoding UTF8

        Set-Content -LiteralPath $keyPath -Value @(
            'claim_id,problem_id,rater_a_blind,rater_b_blind'
            'IFNG_P01_C01,P01,RA_002,RB_001'
            'IFNG_P02_C02,P02,RA_001,RB_002'
        ) -Encoding UTF8

        Set-Content -LiteralPath $raterAPath -Value @(
            'blind_id,rating_label,rater_notes'
            'RA_001,contradicted,note_a1'
            'RA_002,supported,note_a2'
        ) -Encoding UTF8

        Set-Content -LiteralPath $raterBPath -Value @(
            'blind_id,rating_label,rater_notes'
            'RB_001,supported,note_b1'
            'RB_002,supported,note_b2'
        ) -Encoding UTF8

        $res = Merge-BlindedRatings `
            -PilotCsvPath   $pilotPath `
            -RaterACsvPath  $raterAPath `
            -RaterBCsvPath  $raterBPath `
            -KeyCsvPath     $keyPath `
            -OutputCsvPath  $outCsvPath `
            -ReportJsonPath $reportPath

        $res.ConflictsCount | Should Be 1
        $res.RatedPairsCount | Should Be 2

        $merged = @(Import-Csv -LiteralPath $outCsvPath)
        $row1 = ($merged | Where-Object { $_.claim_id -eq 'IFNG_P01_C01' })
        $row2 = ($merged | Where-Object { $_.claim_id -eq 'IFNG_P02_C02' })

        $row1.rater_a_label | Should Be 'supported'
        $row1.rater_b_label | Should Be 'supported'
        $row1.notes_status  | Should Be 'agreed'

        $row2.rater_a_label | Should Be 'contradicted'
        $row2.rater_b_label | Should Be 'supported'
        $row2.notes_status  | Should Be 'needs_adjudication'

        $rawJson = Get-Content -LiteralPath $reportPath -Raw
        ($rawJson -match '\bNaN\b') | Should Be $false
        $report = $rawJson | ConvertFrom-Json
        $report.used_key_mapping | Should Be $true
        $report.conflicts_count | Should Be 1
    }

    It 'throws when a rater sheet contains an unresolved blind_id' {
        $pilotPath  = Join-Path $TestDrive 'pilot.csv'
        $keyPath    = Join-Path $TestDrive 'blinded_key_adjudicator_only.csv'
        $raterAPath = Join-Path $TestDrive 'blinded_rater_a.csv'
        $raterBPath = Join-Path $TestDrive 'blinded_rater_b.csv'
        $outCsvPath = Join-Path $TestDrive 'merged.csv'
        $reportPath = Join-Path $TestDrive 'report.json'

        Set-Content -LiteralPath $pilotPath -Value ($pilotHeader, $pilotRow1) -Encoding UTF8
        Set-Content -LiteralPath $keyPath -Value @(
            'claim_id,problem_id,rater_a_blind,rater_b_blind'
            'IFNG_P01_C01,P01,RA_001,RB_001'
        ) -Encoding UTF8
        Set-Content -LiteralPath $raterAPath -Value @(
            'blind_id,rating_label,rater_notes'
            'RA_999,supported,'
        ) -Encoding UTF8
        Set-Content -LiteralPath $raterBPath -Value @(
            'blind_id,rating_label,rater_notes'
            'RB_001,supported,'
        ) -Encoding UTF8

        {
            Merge-BlindedRatings `
                -PilotCsvPath   $pilotPath `
                -RaterACsvPath  $raterAPath `
                -RaterBCsvPath  $raterBPath `
                -KeyCsvPath     $keyPath `
                -OutputCsvPath  $outCsvPath `
                -ReportJsonPath $reportPath
        } | Should Throw
    }

    It 'supports legacy sheets with claim_id when KeyCsvPath is omitted' {
        $pilotPath  = Join-Path $TestDrive 'pilot.csv'
        $raterAPath = Join-Path $TestDrive 'blinded_rater_a.csv'
        $raterBPath = Join-Path $TestDrive 'blinded_rater_b.csv'
        $outCsvPath = Join-Path $TestDrive 'merged.csv'
        $reportPath = Join-Path $TestDrive 'report.json'

        Set-Content -LiteralPath $pilotPath -Value ($pilotHeader, $pilotRow1) -Encoding UTF8
        Set-Content -LiteralPath $raterAPath -Value @(
            'claim_id,rating_label,rater_notes'
            'IFNG_P01_C01,inconclusive,'
        ) -Encoding UTF8
        Set-Content -LiteralPath $raterBPath -Value @(
            'claim_id,rating_label,rater_notes'
            'IFNG_P01_C01,inconclusive,'
        ) -Encoding UTF8

        $res = Merge-BlindedRatings `
            -PilotCsvPath   $pilotPath `
            -RaterACsvPath  $raterAPath `
            -RaterBCsvPath  $raterBPath `
            -OutputCsvPath  $outCsvPath `
            -ReportJsonPath $reportPath

        $res.ConflictsCount | Should Be 0
        $res.RatedPairsCount | Should Be 1
        $merged = @(Import-Csv -LiteralPath $outCsvPath)
        $merged[0].notes_status | Should Be 'agreed'
    }
}
