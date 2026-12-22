Set-StrictMode -Version Latest

$script:V121Profiles = @{
    MECHANISM                  = @{ ExpA = 0.50; ExpB = 0.25; ExpC = 0.25 }
    TRANSLATIONAL                = @{ ExpA = 0.25; ExpB = 0.50; ExpC = 0.25 }
    REPLICATION_OR_MEASUREMENT = @{ ExpA = 0.25; ExpB = 0.25; ExpC = 0.50 }
    BALANCED                   = @{ ExpA = 0.34; ExpB = 0.33; ExpC = 0.33 }
}
$script:V121ExponentSumTolerance = 1e-9

function Test-V121FiniteNumber {
    param($Value)
    if ($null -eq $Value -or ($Value -is [bool]) -or ($Value -is [string])) { return $false }
    if ($Value -isnot [ValueType] -and $Value -isnot [double] -and $Value -isnot [decimal] -and $Value -isnot [int] -and $Value -isnot [long]) {
        return $false
    }
    $d = [double]$Value
    return (-not [double]::IsNaN($d)) -and (-not [double]::IsInfinity($d))
}

function Get-RoundedWeightV121 {
    param($Value)
    if (-not (Test-V121FiniteNumber $Value)) { throw "V121.WEIGHT_TYPE" }
    $dec = [decimal]::Parse(([double]$Value).ToString('G17', [System.Globalization.CultureInfo]::InvariantCulture), [System.Globalization.NumberStyles]::Float, [System.Globalization.CultureInfo]::InvariantCulture)
    return [double][math]::Round($dec, 4, [MidpointRounding]::AwayFromZero)
}

function Get-QuestionProfileWeightsV121 {
    param($Profile)
    $profiles = New-Object 'System.Collections.Generic.Dictionary[string,object]' ([System.StringComparer]::Ordinal)
    $profiles['MECHANISM']                  = @{ ExpA = 0.50; ExpB = 0.25; ExpC = 0.25 }
    $profiles['TRANSLATIONAL']                = @{ ExpA = 0.25; ExpB = 0.50; ExpC = 0.25 }
    $profiles['REPLICATION_OR_MEASUREMENT'] = @{ ExpA = 0.25; ExpB = 0.25; ExpC = 0.50 }
    $profiles['BALANCED']                   = @{ ExpA = 0.34; ExpB = 0.33; ExpC = 0.33 }
    if ($null -eq $Profile -or ($Profile -isnot [string]) -or (-not $profiles.ContainsKey($Profile))) {
        throw "V121.PROFILE_UNKNOWN"
    }
    $p = $profiles[$Profile]
    return [pscustomobject]@{ ExpA = $p.ExpA; ExpB = $p.ExpB; ExpC = $p.ExpC }
}

function Get-ScoreWithCustomExponentsV121 {
    param($AxisC, $AxisR, $AxisM, $ExpA, $ExpB, $ExpC)

    foreach ($ax in @($AxisC, $AxisR, $AxisM)) {
        if (-not (Test-V121FiniteNumber $ax)) { throw "V121.AXIS_TYPE" }
        $d = [double]$ax
        if ([math]::Floor($d) -ne $d) { throw "V121.AXIS_TYPE" }
        if ($d -lt 0 -or $d -gt 4) { throw "V121.AXIS_RANGE" }
    }

    foreach ($ex in @($ExpA, $ExpB, $ExpC)) {
        if (-not (Test-V121FiniteNumber $ex)) { throw "V121.EXPONENT_TYPE" }
        $e = [double]$ex
        if ($e -le 0 -or $e -gt 1) { throw "V121.EXPONENT_RANGE" }
    }

    $sum = [double]$ExpA + [double]$ExpB + [double]$ExpC
    $tol = if (Test-Path variable:script:V121ExponentSumTolerance) { [double]$script:V121ExponentSumTolerance } else { 1e-9 }; if ([math]::Abs($sum - 1.0) -gt $tol) {
        throw "V121.EXPONENT_SUM"
    }

    $c = [double]$AxisC; $r = [double]$AxisR; $m = [double]$AxisM
    if ($c -eq 0 -or $r -eq 0 -or $m -eq 0) { return [double]0.0 }

    $raw = 10.0 * [math]::Pow($c / 4.0, [double]$ExpA) * [math]::Pow($r / 4.0, [double]$ExpB) * [math]::Pow($m / 4.0, [double]$ExpC)
    return Get-RoundedWeightV121 -Value $raw
}

function Get-UnitWeightV121 {
    param($StudyWeights)
    if ($null -eq $StudyWeights -or @($StudyWeights).Count -eq 0) { throw "V121.EMPTY_UNIT" }
    $maxW = [double]-1.0
    foreach ($w in @($StudyWeights)) {
        if (-not (Test-V121FiniteNumber $w)) { throw "V121.WEIGHT_TYPE" }
        $d = [double]$w
        if ($d -lt 0 -or $d -gt 10.0) { throw "V121.WEIGHT_RANGE" }
        if ($d -gt $maxW) { $maxW = $d }
    }
    return [double]$maxW
}

function Get-SideWeightV121 {
    param($Studies)
    if ($null -eq $Studies -or @($Studies).Count -eq 0) { return [double]0.0 }
    $units = @{}
    foreach ($s in @($Studies)) {
        $uid = $s.UnitId
        if ($null -eq $uid -or ($uid -isnot [string]) -or [string]::IsNullOrEmpty($uid)) {
            throw "V121.UNIT_ID"
        }
        if (-not (Test-V121FiniteNumber $s.W)) { throw "V121.WEIGHT_TYPE" }
        $w = [double]$s.W
        if ($w -lt 0 -or $w -gt 10.0) { throw "V121.WEIGHT_RANGE" }
        if (-not $units.ContainsKey($uid)) { $units[$uid] = New-Object System.Collections.ArrayList }
        [void]$units[$uid].Add($w)
    }
    $sum = [decimal]0
    foreach ($uid in $units.Keys) {
        $uw = Get-UnitWeightV121 -StudyWeights $units[$uid].ToArray()
        $sum += [decimal]::Parse($uw.ToString('G17', [System.Globalization.CultureInfo]::InvariantCulture), [System.Globalization.NumberStyles]::Float, [System.Globalization.CultureInfo]::InvariantCulture)
    }
    return [double][math]::Round($sum, 4, [MidpointRounding]::AwayFromZero)
}

function Get-SideWeightClassificationV121 {
    param($SideA, $SideB)
    foreach ($s in @($SideA, $SideB)) {
        if (-not (Test-V121FiniteNumber $s)) { throw "V121.WEIGHT_TYPE" }
        if ([double]$s -lt 0) { throw "V121.WEIGHT_RANGE" }
    }
    $a = [decimal]::Parse(([double]$SideA).ToString('G17', [System.Globalization.CultureInfo]::InvariantCulture), [System.Globalization.NumberStyles]::Float, [System.Globalization.CultureInfo]::InvariantCulture)
    $b = [decimal]::Parse(([double]$SideB).ToString('G17', [System.Globalization.CultureInfo]::InvariantCulture), [System.Globalization.NumberStyles]::Float, [System.Globalization.CultureInfo]::InvariantCulture)
    $deltaDec = [math]::Round([math]::Abs($a - $b), 4, [MidpointRounding]::AwayFromZero)
    $delta = [double]$deltaDec
    $band = if ($delta -lt 1.5) { 'unresolved' } elseif ($delta -lt 4.0) { 'leaning' } else { 'dominated' }
    $leader = if ($delta -eq 0.0) { 'none' } elseif ([double]$SideA -gt [double]$SideB) { 'A' } else { 'B' }
    return [pscustomobject]@{ Band = $band; Delta = $delta; Leader = $leader }
}



