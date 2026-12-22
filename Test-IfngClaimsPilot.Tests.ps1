$here = Split-Path -Parent $MyInvocation.MyCommand.Path
. (Join-Path $here 'Test-IfngClaimsPilot.ps1')

Describe 'Test-IfngClaimsPilot' {
    $header = 'claim_id,problem_id,problem_label,axis_8plus8_primary,axis_8plus8_secondary,exposure,readout,direction,context_species,context_tissue,context_cell_type,context_condition,evidence_cutoff,cohort_id,dataset_accession,source_ref,independence_group,evidence_tier,status_label,rater_a_label,rater_b_label,adjudicator_label,notes_status'

    It 'fails on an empty CSV' {
        $path = Join-Path $TestDrive 'empty.csv'
        Set-Content -LiteralPath $path -Value $header -Encoding UTF8

        $res = Test-IfngClaimsPilot -CsvPath $path -MinClaims 1 -MaxClaims 60
        $res.ScientificIntegrityOk | Should Be $false
        ($res.Errors -join '; ') | Should Match 'ClaimsEmpty'
    }

    It 'detects PLACEHOLDER values even in long fields' {
        $path = Join-Path $TestDrive 'placeholder.csv'
        $row  = 'IFNG_P01_C01,P01,sig,PRIMARY_01,SECONDARY_01,IFNG,STAT1_pY701,increase,human,blood,monocyte,baseline,2026-06-01,COH_01,GSE_PLACEHOLDER_LONG_ACCESSION,doi:10.0000/test,IG_01,mechanistic,candidate,,,,ok'
        Set-Content -LiteralPath $path -Value ($header, $row) -Encoding UTF8

        $res = Test-IfngClaimsPilot -CsvPath $path -MinClaims 1 -MaxClaims 60
        $res.ScientificIntegrityOk | Should Be $false
        ($res.Errors -join '; ') | Should Match 'PlaceholderDetected'
    }

    It 'detects duplicate claim_id values' {
        $path = Join-Path $TestDrive 'dup.csv'
        $row1 = 'IFNG_P01_C01,P01,sig,PRIMARY_01,SECONDARY_01,IFNG,STAT1_pY701,increase,human,blood,monocyte,baseline,2026-06-01,COH_01,GSE100,doi:10.0000/1,IG_01,mechanistic,candidate,,,,ok'
        $row2 = 'IFNG_P01_C01,P02,sig,PRIMARY_01,SECONDARY_02,IFNG,HLA_DR,increase,human,blood,macrophage,baseline,2026-06-01,COH_02,GSE101,doi:10.0000/2,IG_02,mechanistic,candidate,,,,ok'
        Set-Content -LiteralPath $path -Value ($header, $row1, $row2) -Encoding UTF8

        $res = Test-IfngClaimsPilot -CsvPath $path -MinClaims 1 -MaxClaims 60
        $res.ScientificIntegrityOk | Should Be $false
        ($res.Errors -join '; ') | Should Match 'DuplicateClaimId: IFNG_P01_C01'
    }

    It 'passes a valid minimal fixture when placeholders are allowed' {
        $path = Join-Path $TestDrive 'valid.csv'
        $row  = 'IFNG_P01_C01,P01,sig,PRIMARY_01,SECONDARY_01,IFNG,STAT1_pY701,increase,human,blood,monocyte,baseline,2026-06-01,COH_01,GSE100,doi:10.0000/1,IG_01,mechanistic,candidate,,,,ok'
        Set-Content -LiteralPath $path -Value ($header, $row) -Encoding UTF8

        $res = Test-IfngClaimsPilot -CsvPath $path -MinClaims 1 -MaxClaims 60 -AllowPlaceholders
        $res.ScientificIntegrityOk | Should Be $true
        $res.UniqueIndependenceGrp | Should Be 1
    }
}
