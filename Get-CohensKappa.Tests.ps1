$here = Split-Path -Parent $MyInvocation.MyCommand.Path
. (Join-Path $here 'Get-CohensKappa.ps1')

Describe 'Get-CohensKappa' {
    It 'returns Kappa = 1.0 for perfect agreement' {
        $a = @('supported', 'supported', 'contradicted', 'inconclusive', 'supported', 'contradicted')
        $b = @('supported', 'supported', 'contradicted', 'inconclusive', 'supported', 'contradicted')

        $res = Get-CohensKappa -RaterA $a -RaterB $b -ConfidenceLevel 0.95
        $res.RatedPairsCount | Should Be 6
        $res.ObservedAgree   | Should Be 1.0
        $res.Kappa           | Should Be 1.0
        $res.MeetsThreshold  | Should Be $true
    }

    It 'returns Kappa = 0.0 for exact chance agreement' {
        $a = @('supported', 'supported', 'contradicted', 'contradicted')
        $b = @('supported', 'contradicted', 'supported', 'contradicted')

        $res = Get-CohensKappa -RaterA $a -RaterB $b
        $res.RatedPairsCount | Should Be 4
        $res.ObservedAgree   | Should Be 0.5
        $res.ExpectedAgree   | Should Be 0.5
        $res.Kappa           | Should Be 0.0
        $res.MeetsThreshold  | Should Be $false
    }

    It 'skips pairs where either rater label is blank' {
        $a = @('supported', '', 'contradicted', '   ')
        $b = @('supported', 'contradicted', 'contradicted', '')

        $res = Get-CohensKappa -RaterA $a -RaterB $b
        $res.RatedPairsCount | Should Be 2
        $res.Kappa           | Should Be 1.0
    }

    It 'returns RatedPairsCount = 0 and NaN when all labels are blank' {
        $a = @('', '')
        $b = @('', '')

        $res = Get-CohensKappa -RaterA $a -RaterB $b
        $res.RatedPairsCount | Should Be 0
        ([double]::IsNaN($res.Kappa)) | Should Be $true
        $res.MeetsThreshold | Should Be $false
    }

    It 'throws when RaterA and RaterB have different lengths' {
        { Get-CohensKappa -RaterA @('supported') -RaterB @('supported', 'contradicted') } | Should Throw
    }
}
