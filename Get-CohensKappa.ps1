# Calculate Cohen's kappa, asymptotic standard error, and confidence interval
# for paired blind ratings (e.g., rater_a_label vs rater_b_label).
function Get-CohensKappa {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [AllowEmptyCollection()]
        [AllowEmptyString()]
        [string[]]$RaterA,

        [Parameter(Mandatory)]
        [AllowEmptyCollection()]
        [AllowEmptyString()]
        [string[]]$RaterB,

        [double]$ConfidenceLevel = 0.95
    )

    if ($RaterA.Count -ne $RaterB.Count) {
        throw "RaterA and RaterB must have the same length (got $($RaterA.Count) and $($RaterB.Count))."
    }

    # Keep only pairs where both raters supplied non-empty labels.
    $pairsA = New-Object System.Collections.Generic.List[string]
    $pairsB = New-Object System.Collections.Generic.List[string]
    $labelsSet = New-Object System.Collections.Generic.HashSet[string]

    for ($i = 0; $i -lt $RaterA.Count; $i++) {
        $a = if ($null -eq $RaterA[$i]) { '' } else { $RaterA[$i].Trim() }
        $b = if ($null -eq $RaterB[$i]) { '' } else { $RaterB[$i].Trim() }

        if (-not [string]::IsNullOrWhiteSpace($a) -and -not [string]::IsNullOrWhiteSpace($b)) {
            $pairsA.Add($a) | Out-Null
            $pairsB.Add($b) | Out-Null
            $labelsSet.Add($a) | Out-Null
            $labelsSet.Add($b) | Out-Null
        }
    }

    $n = $pairsA.Count
    if ($n -eq 0) {
        return [PSCustomObject]@{
            RatedPairsCount = 0
            CategoriesCount = 0
            ObservedAgree   = [double]::NaN
            ExpectedAgree   = [double]::NaN
            Kappa           = [double]::NaN
            StdError        = [double]::NaN
            CiLower         = [double]::NaN
            CiUpper         = [double]::NaN
            ConfidenceLevel = $ConfidenceLevel
            MeetsThreshold  = $false
        }
    }

    $categories = @($labelsSet) | Sort-Object
    $k = $categories.Count
    $idxMap = @{}
    for ($i = 0; $i -lt $k; $i++) {
        $idxMap[$categories[$i]] = $i
    }

    # Build k x k confusion matrix.
    $matrix = New-Object 'double[,]' $k, $k
    for ($i = 0; $i -lt $n; $i++) {
        $r = $idxMap[$pairsA[$i]]
        $c = $idxMap[$pairsB[$i]]
        $matrix[$r, $c] += 1.0
    }

    $rowSums = New-Object 'double[]' $k
    $colSums = New-Object 'double[]' $k
    $diagSum = 0.0

    for ($i = 0; $i -lt $k; $i++) {
        for ($j = 0; $j -lt $k; $j++) {
            $val = $matrix[$i, $j]
            $rowSums[$i] += $val
            $colSums[$j] += $val
            if ($i -eq $j) {
                $diagSum += $val
            }
        }
    }

    $po = $diagSum / [double]$n
    $pe = 0.0
    for ($i = 0; $i -lt $k; $i++) {
        $pe += ($rowSums[$i] * $colSums[$i]) / ([double]$n * [double]$n)
    }

    $denom = 1.0 - $pe
    $kappa = if ([math]::Abs($denom) -lt 1e-12) { [double]::NaN } else { ($po - $pe) / $denom }

    # Fleiss-Cohen-Everitt asymptotic variance for unweighted kappa.
    $term1 = 0.0
    $term2 = 0.0
    for ($i = 0; $i -lt $k; $i++) {
        $pDiag = $matrix[$i, $i] / [double]$n
        $pRow = $rowSums[$i] / [double]$n
        $pCol = $colSums[$i] / [double]$n
        $w = 1.0 - ($pRow + $pCol)
        $term1 += $pDiag * ($w * $w)

        for ($j = 0; $j -lt $k; $j++) {
            if ($i -ne $j) {
                $pCell = $matrix[$i, $j] / [double]$n
                $pSum = $pRow + $pCol
                $term2 += $pCell * ($pSum * $pSum)
            }
        }
    }

    $varKappa = [double]::NaN
    $seKappa = [double]::NaN
    $ciLow = [double]::NaN
    $ciHigh = [double]::NaN

    if (-not [double]::IsNaN($kappa) -and [math]::Abs($denom) -ge 1e-12 -and $n -gt 1) {
        $varKappa = (($term1 + $term2) - ($pe * $pe) * ((3.0 - 2.0 * $po) - $pe * (1.0 - $po))) / ([double]$n * ($denom * $denom))
        if ($varKappa -lt 0.0) {
            $varKappa = ($po * (1.0 - $po)) / ([double]$n * ($denom * $denom))
        }
        $seKappa = [math]::Sqrt([math]::Max(0.0, $varKappa))

        $z = switch ([math]::Round($ConfidenceLevel, 4)) {
            0.90 { 1.6448536269514722 }
            0.95 { 1.959963984540054 }
            0.99 { 2.5758293035489004 }
            default { 1.959963984540054 }
        }

        $ciLow = [math]::Max(-1.0, $kappa - $z * $seKappa)
        $ciHigh = [math]::Min(1.0, $kappa + $z * $seKappa)
    }

    [PSCustomObject]@{
        RatedPairsCount = $n
        CategoriesCount = $k
        ObservedAgree   = [math]::Round($po, 4)
        ExpectedAgree   = [math]::Round($pe, 4)
        Kappa           = if ([double]::IsNaN($kappa)) { [double]::NaN } else { [math]::Round($kappa, 4) }
        StdError        = if ([double]::IsNaN($seKappa)) { [double]::NaN } else { [math]::Round($seKappa, 4) }
        CiLower         = if ([double]::IsNaN($ciLow)) { [double]::NaN } else { [math]::Round($ciLow, 4) }
        CiUpper         = if ([double]::IsNaN($ciHigh)) { [double]::NaN } else { [math]::Round($ciHigh, 4) }
        ConfidenceLevel = $ConfidenceLevel
        MeetsThreshold  = (-not [double]::IsNaN($kappa) -and $kappa -ge 0.6)
    }
}
