Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Get-PropOrDefaultV121 {
    param(
        [object]$Object,
        [Parameter(Mandatory = $true)][string]$Name,
        [object]$Default = $null
    )

    if ($null -eq $Object) { return $Default }
    if ($Object -is [System.Collections.IDictionary]) {
        if ($Object.Contains($Name)) { return $Object[$Name] }
        return $Default
    }
    $prop = $Object.PSObject.Properties[$Name]
    if ($null -eq $prop) { return $Default }
    return $prop.Value
}

function Assert-ValidNumberV121 {
    param(
        [object]$Value,
        [Parameter(Mandatory = $true)][string]$FieldName,
        [string]$ContextLabel = "audit"
    )

    if ($null -eq $Value -or [string]::IsNullOrWhiteSpace([string]$Value)) {
        throw "[$ContextLabel] Missing numeric value for '$FieldName'."
    }
    $num = 0.0
    if (-not [double]::TryParse([string]$Value, [System.Globalization.NumberStyles]::Float, [System.Globalization.CultureInfo]::InvariantCulture, [ref]$num)) {
        throw "[$ContextLabel] Non-numeric value '$Value' for '$FieldName'."
    }
    if ([double]::IsNaN($num) -or [double]::IsInfinity($num)) {
        throw "[$ContextLabel] Non-finite number for '$FieldName'."
    }
    return $num
}

function Assert-EvidenceUnitSelectionV121 {
    param(
        [Parameter(Mandatory = $true)][hashtable]$UnitMap,
        [string[]]$EvidenceUnitIds = @(),
        [Parameter(Mandatory = $true)][string]$UnitAId,
        [Parameter(Mandatory = $true)][string]$UnitBId,
        [string]$ContextLabel = "baseline"
    )

    if ([string]::IsNullOrWhiteSpace($UnitAId) -or [string]::IsNullOrWhiteSpace($UnitBId)) {
        throw "[$ContextLabel] Both UnitAId and UnitBId must be non-empty."
    }
    if ($UnitAId -ceq $UnitBId) {
        throw "[$ContextLabel] UnitAId and UnitBId must be unique (got '$UnitAId')."
    }

    $idsArr = @($EvidenceUnitIds | Where-Object { -not [string]::IsNullOrWhiteSpace([string]$_) })
    if (($idsArr | Measure-Object).Count -gt 0) {
        $uniqueIds = @($idsArr | ForEach-Object { [string]$_ } | Select-Object -Unique)
        if ((($uniqueIds | Measure-Object).Count) -lt 2) {
            throw "[$ContextLabel] At least two unique evidence units are required."
        }
    }

    if (-not $UnitMap.ContainsKey($UnitAId)) {
        throw "[$ContextLabel] Evidence unit '$UnitAId' is missing from unit_map."
    }
    if (-not $UnitMap.ContainsKey($UnitBId)) {
        throw "[$ContextLabel] Evidence unit '$UnitBId' is missing from unit_map."
    }

    $wA = Assert-ValidNumberV121 -Value $UnitMap[$UnitAId] -FieldName "unit_map[$UnitAId]" -ContextLabel $ContextLabel
    $wB = Assert-ValidNumberV121 -Value $UnitMap[$UnitBId] -FieldName "unit_map[$UnitBId]" -ContextLabel $ContextLabel

    return $true
}

function Get-SideWeightClassificationV121 {
    param(
        [Parameter(Mandatory = $true)][double]$WeightA,
        [Parameter(Mandatory = $true)][double]$WeightB,
        [double]$MarginThreshold = 0.25
    )

    $wA = Assert-ValidNumberV121 -Value $WeightA -FieldName "WeightA" -ContextLabel "side_weight_classification"
    $wB = Assert-ValidNumberV121 -Value $WeightB -FieldName "WeightB" -ContextLabel "side_weight_classification"

    $delta = [Math]::Abs($wA - $wB)
    $t1 = 1.5
    $t2 = 4.0

    $band = if ($delta -lt $t1) {
        "unresolved"
    } elseif ($delta -lt $t2) {
        "leaning"
    } else {
        "dominated"
    }

    $d1 = [Math]::Abs($delta - $t1)
    $d2 = [Math]::Abs($delta - $t2)
    $nearestThreshold = if ($d1 -le $d2) { $t1 } else { $t2 }
    $nearestMargin    = [Math]::Round([Math]::Min($d1, $d2), 6)

    return [PSCustomObject]@{
        side_a_weight          = [Math]::Round($wA, 6)
        side_b_weight          = [Math]::Round($wB, 6)
        weight_delta           = [Math]::Round($delta, 6)
        weight_band            = $band
        nearest_threshold      = $nearestThreshold
        nearest_margin         = $nearestMargin
        nearest_threshold_margin = $nearestMargin
        within_margin_band     = ($nearestMargin -le $MarginThreshold)
    }
}

function Get-QuestionProfileWeightsV121 {
    param(
        [Parameter(Mandatory = $true)]
        [string]$ProfileName
    )

    if ([string]::IsNullOrWhiteSpace($ProfileName)) {
        throw "question_profile cannot be null or empty."
    }

    $normalizedName = $ProfileName.Trim().ToLowerInvariant()

    switch ($normalizedName) {

        "root_mechanism" {
            return [PSCustomObject]@{
                profile = "root_mechanism"
                C = 1.0
                R = 1.0
                M = 1.0
            }
        }

        "balanced" {
            return [PSCustomObject]@{
                profile = "balanced"
                C = 1.0
                R = 1.0
                M = 1.0
            }
        }

        { $_ -eq "sub_mechanism" -or $_ -eq "mechanism" } {
            return [PSCustomObject]@{
                profile = "sub_mechanism"
                C = 1.25
                R = 1.0
                M = 1.0
            }
        }

        "replication_or_measurement" {
            return [PSCustomObject]@{
                profile = "replication_or_measurement"
                C = 0.85
                R = 1.35
                M = 1.2
            }
        }

        "translational" {
            return [PSCustomObject]@{
                profile = "translational"
                C = 0.9
                R = 1.25
                M = 1.35
            }
        }

        default {
            throw "Unsupported question_profile '$ProfileName'."
        }
    }
}
function Get-StrictSafeValueV121 {
    param(
        [object]$Source,
        [string]$Key,
        [object]$Fallback = $null
    )
    if ($null -eq $Source) { return $Fallback }
    if ($Source -is [System.Collections.IDictionary]) {
        if ($Source.Contains($Key) -and $null -ne $Source[$Key]) { return $Source[$Key] }
        return $Fallback
    }
    $prop = $Source.PSObject.Properties[$Key]
    if ($null -ne $prop -and $null -ne $prop.Value) { return $prop.Value }
    return $Fallback
}

function Resolve-ExponentValueV121 {
    param(
        [object]$Exponents,
        [string]$PrimaryKey,
        [string]$FallbackKey,
        [double]$DefaultValue
    )

    $v1 = Get-StrictSafeValueV121 -Source $Exponents -Key $PrimaryKey -Fallback $null
    if ($null -ne $v1 -and -not [string]::IsNullOrWhiteSpace([string]$v1)) {
        return (Assert-ValidNumberV121 -Value $v1 -FieldName "Exponents.$PrimaryKey" -ContextLabel "exponents")
    }

    $v2 = Get-StrictSafeValueV121 -Source $Exponents -Key $FallbackKey -Fallback $null
    if ($null -ne $v2 -and -not [string]::IsNullOrWhiteSpace([string]$v2)) {
        return (Assert-ValidNumberV121 -Value $v2 -FieldName "Exponents.$FallbackKey" -ContextLabel "exponents")
    }

    return $DefaultValue
}

function Get-ScoreWithCustomExponentsV121 {
    param(
        [object]$StudyAssessments = @{},
        [object]$EvidenceUnits = @{},
        [object]$Exponents = $null,
        [string]$QuestionProfile = "root_mechanism"
    )

    $prof    = Get-QuestionProfileWeightsV121 -ProfileName $QuestionProfile
    $profC   = [double](Get-StrictSafeValueV121 -Source $prof -Key "C" -Fallback 1.0)
    $profR   = [double](Get-StrictSafeValueV121 -Source $prof -Key "R" -Fallback 1.0)
    $profM   = [double](Get-StrictSafeValueV121 -Source $prof -Key "M" -Fallback 1.0)
    $profKey = [string](Get-StrictSafeValueV121 -Source $prof -Key "profile" -Fallback $QuestionProfile)

    $expA = Resolve-ExponentValueV121 -Exponents $Exponents -PrimaryKey "a" -FallbackKey "C" -DefaultValue $profC
    $expB = Resolve-ExponentValueV121 -Exponents $Exponents -PrimaryKey "b" -FallbackKey "R" -DefaultValue $profR
    $expC = Resolve-ExponentValueV121 -Exponents $Exponents -PrimaryKey "c" -FallbackKey "M" -DefaultValue $profM

    $studyScores = @{}
    $entries = @()
    if ($StudyAssessments -is [System.Collections.IDictionary]) {
        foreach ($k in $StudyAssessments.Keys) {
            $entries += @{ id = [string]$k; val = $StudyAssessments[$k] }
        }
    } elseif ($null -ne $StudyAssessments) {
        foreach ($p in $StudyAssessments.PSObject.Properties) {
            $entries += @{ id = [string]$p.Name; val = $p.Value }
        }
    }

    foreach ($e in $entries) {
        $sid  = $e.id
        $st   = $e.val
        $axes = Get-StrictSafeValueV121 -Source $st -Key "axes" -Fallback $null

        $cRaw = Get-StrictSafeValueV121 -Source $axes -Key "C" -Fallback (Get-StrictSafeValueV121 -Source $st -Key "C" -Fallback 0.0)
        $rRaw = Get-StrictSafeValueV121 -Source $axes -Key "R" -Fallback (Get-StrictSafeValueV121 -Source $st -Key "R" -Fallback 0.0)
        $mRaw = Get-StrictSafeValueV121 -Source $axes -Key "M" -Fallback (Get-StrictSafeValueV121 -Source $st -Key "M" -Fallback 0.0)

        $cVal = Assert-ValidNumberV121 -Value $cRaw -FieldName "$sid.C" -ContextLabel "study_score"
        $rVal = Assert-ValidNumberV121 -Value $rRaw -FieldName "$sid.R" -ContextLabel "study_score"
        $mVal = Assert-ValidNumberV121 -Value $mRaw -FieldName "$sid.M" -ContextLabel "study_score"

        $score = [Math]::Pow([Math]::Max(0.0, $cVal), $expA) *
                 [Math]::Pow([Math]::Max(0.0, $rVal), $expB) *
                 [Math]::Pow([Math]::Max(0.0, $mVal), $expC)
        $studyScores[$sid] = [Math]::Round($score, 6)
    }

    $unitMap = @{}
    $unitEntries = @()
    if ($EvidenceUnits -is [System.Collections.IDictionary]) {
        foreach ($k in $EvidenceUnits.Keys) {
            $unitEntries += @{ id = [string]$k; val = $EvidenceUnits[$k] }
        }
    } elseif ($null -ne $EvidenceUnits) {
        foreach ($p in $EvidenceUnits.PSObject.Properties) {
            $unitEntries += @{ id = [string]$p.Name; val = $p.Value }
        }
    }

    foreach ($ue in $unitEntries) {
        $uid  = $ue.id
        $uDef = $ue.val
        $sIds = @((Get-StrictSafeValueV121 -Source $uDef -Key "study_ids" -Fallback @()))
        $sumW = 0.0
        foreach ($sid in $sIds) {
            $sKey = [string]$sid
            if ($studyScores.ContainsKey($sKey)) {
                $sumW += [double]$studyScores[$sKey]
            }
        }
        $unitMap[$uid] = [Math]::Round($sumW, 6)
    }

    return [PSCustomObject]@{
        question_profile = $profKey
        exponents        = [PSCustomObject]@{ a = $expA; b = $expB; c = $expC }
        study_scores     = $studyScores
        unit_map         = $unitMap
    }
}
function Get-ValidatedIdentifiabilityClassV121 {
    param([object]$Answers = @{})

    $permitted = @("yes", "no", "partial", "unknown")
    if ($null -eq $Answers) {
        return [PSCustomObject]@{
            status                = "not_assessable"
            identifiability_class = "not_assessable"
            tier_order            = 90
            validation_error      = "Answers map is null."
        }
    }

    $answerMap = @{}
    if ($Answers -is [System.Collections.IDictionary]) {
        foreach ($k in $Answers.Keys) { $answerMap[[string]$k] = $Answers[$k] }
    } else {
        foreach ($p in $Answers.PSObject.Properties) { $answerMap[[string]$p.Name] = $p.Value }
    }

    $qKeys = @("q1", "q2", "q3", "q4", "q5", "q6", "q7")
    $presentCount = 0
    foreach ($qk in $qKeys) {
        if (-not $answerMap.ContainsKey($qk)) { continue }
        $rawVal = $answerMap[$qk]
        if ($null -eq $rawVal -or [string]::IsNullOrWhiteSpace([string]$rawVal)) { continue }
        $norm = ([string]$rawVal).Trim().ToLowerInvariant()
        if ($norm -notin $permitted) {
            throw "Invalid identifiability answer for '$qk': '$rawVal'. Permitted values: yes, no, partial, unknown."
        }
        $answerMap[$qk] = $norm
        $presentCount++
    }

    if ($presentCount -eq 0) {
        $explicitClass = Get-PropOrDefaultV121 -Object $Answers -Name "identifiability_class" -Default $null
        if ($null -ne $explicitClass -and -not [string]::IsNullOrWhiteSpace([string]$explicitClass)) {
            $clsNorm = ([string]$explicitClass).Trim().ToLowerInvariant()
            if ($clsNorm -eq "partially_discriminative") {
                $clsNorm = "moderately_discriminative"
            }
            $allowedCls = @("highly_discriminative", "moderately_discriminative", "weakly_discriminative", "non_discriminative", "not_assessable")
            if ($clsNorm -notin $allowedCls) {
                throw "Invalid identifiability_class '$explicitClass'."
            }
            $tier = switch ($clsNorm) {
                "highly_discriminative"    { 1 }
                "moderately_discriminative" { 2 }
                "weakly_discriminative"     { 3 }
                "non_discriminative"        { 4 }
                default                     { 90 }
            }
            return [PSCustomObject]@{
                status                = if ($clsNorm -eq "not_assessable") { "not_assessable" } else { "valid" }
                identifiability_class = $clsNorm
                tier_order            = $tier
                validation_error      = $null
            }
        }

        return [PSCustomObject]@{
            status                = "not_assessable"
            identifiability_class = "not_assessable"
            tier_order            = 90
            validation_error      = "No Q1-Q7 identifiability answers provided."
        }
    }

    foreach ($qk in $qKeys) {
        if (-not $answerMap.ContainsKey($qk) -or [string]::IsNullOrWhiteSpace([string]$answerMap[$qk])) {
            return [PSCustomObject]@{
                status                = "not_assessable"
                identifiability_class = "not_assessable"
                tier_order            = 90
                validation_error      = "Missing required answer for '$qk'."
            }
        }
    }

    $coreYes = ($answerMap["q1"] -eq "yes") -and ($answerMap["q2"] -eq "yes") -and ($answerMap["q3"] -eq "yes")
    $q4to7AllYes = ($answerMap["q4"] -eq "yes") -and ($answerMap["q5"] -eq "yes") -and ($answerMap["q6"] -eq "yes") -and ($answerMap["q7"] -eq "yes")
    $anyNo = (@($qKeys | Where-Object { $answerMap[$_] -eq "no" }).Count) -gt 0

    if ($coreYes -and $q4to7AllYes) {
        return [PSCustomObject]@{ status = "valid"; identifiability_class = "highly_discriminative"; tier_order = 1; validation_error = $null }
    }
    if ($coreYes -and (-not $anyNo)) {
        return [PSCustomObject]@{ status = "valid"; identifiability_class = "moderately_discriminative"; tier_order = 2; validation_error = $null }
    }
    if (-not $anyNo) {
        return [PSCustomObject]@{ status = "valid"; identifiability_class = "weakly_discriminative"; tier_order = 3; validation_error = $null }
    }
    return [PSCustomObject]@{ status = "valid"; identifiability_class = "non_discriminative"; tier_order = 4; validation_error = $null }
}

function Invoke-IdentifiabilityAndRankingV121 {
    param(
        [object[]]$FalsificationMatrix = @(),
        [hashtable]$AssessmentsByExpId = @{},
        [object]$Config = $null
    )

    $rows = [System.Collections.Generic.List[object]]::new()

    foreach ($expId in ($AssessmentsByExpId.Keys | Sort-Object)) {
        $meta = $AssessmentsByExpId[$expId]
        if ($null -eq $meta) { continue }

        $answers  = Get-PropOrDefaultV121 -Object $meta -Name "answers" -Default @{}
        $idEval   = Get-ValidatedIdentifiabilityClassV121 -Answers $answers
        $feasible = [bool](Get-PropOrDefaultV121 -Object $meta -Name "feasible" -Default $true)
        $infoVal  = Assert-ValidNumberV121 -Value (Get-PropOrDefaultV121 -Object $meta -Name "heuristic_eig_per_cost" -Default 0.0) -FieldName "$expId.heuristic_eig_per_cost" -ContextLabel "ranking"
        $decRel   = Assert-ValidNumberV121 -Value (Get-PropOrDefaultV121 -Object $meta -Name "decision_relevance" -Default 0.0) -FieldName "$expId.decision_relevance" -ContextLabel "ranking"
        $tier     = if ($feasible) { [int]$idEval.tier_order } else { 99 }

        $rows.Add([PSCustomObject]@{
            experiment_id          = [string]$expId
            identifiability_class  = [string]$idEval.identifiability_class
            identifiability_status = [string]$idEval.status
            feasible               = $feasible
            tier_order             = $tier
            information_value      = [Math]::Round($infoVal, 6)
            decision_relevance     = [Math]::Round($decRel, 6)
        })
    }

    $sorted = @(
        $rows | Sort-Object -Property `
            @{ Expression = "tier_order"; Descending = $false }, `
            @{ Expression = "information_value"; Descending = $true }, `
            @{ Expression = "decision_relevance"; Descending = $true }, `
            @{ Expression = "experiment_id"; Descending = $false }
    )

    $ranked = @()
    $rankNum = 1
    foreach ($item in $sorted) {
        $ranked += [PSCustomObject]@{
            rank                   = $rankNum
            experiment_id          = $item.experiment_id
            identifiability_class  = $item.identifiability_class
            identifiability_status = $item.identifiability_status
            feasible               = $item.feasible
            tier_order             = $item.tier_order
            information_value      = $item.information_value
            decision_relevance     = $item.decision_relevance
        }
        $rankNum++
    }

    $topExpId = if ($ranked.Count -gt 0) { [string]$ranked[0].experiment_id } else { "" }

    return [PSCustomObject]@{
        ranking_mode                = "metadata_independent_v121"
        depends_on_evidence_weights = $false
        baseline_top_exp_id         = $topExpId
        ranked_experiments          = $ranked
    }
}

function Get-WeightBandSubsetSummaryV121 {
    param([object[]]$Items)

    $arr   = @($Items)
    $total = ($arr | Measure-Object).Count
    if ($total -eq 0) {
        return [PSCustomObject]@{
            status    = "not_tested"
            total     = 0
            unchanged = 0
            fraction  = $null
        }
    }

    $kept = @($arr | Where-Object { $null -ne $_ -and [bool]$_.weight_band_unchanged }).Count
    return [PSCustomObject]@{
        status    = "evaluated"
        total     = $total
        unchanged = $kept
        fraction  = [Math]::Round(([double]$kept / [double]$total), 4)
    }
}

function Invoke-SensitivityAuditV121 {
    param(
        [Parameter(Mandatory = $true)][object]$Config,
        [Parameter(Mandatory = $true)][hashtable]$BaseUnitMap,
        [Parameter(Mandatory = $true)][string]$UnitAId,
        [Parameter(Mandatory = $true)][string]$UnitBId,
        [string[]]$EvidenceUnitIds = @(),
        [object[]]$PerturbationRuns = @(),
        [object[]]$LosoRuns = @(),
        [object]$RankingSummary = $null,
        [object]$DualRaterRatings = @(),
        [string]$WeightSensitivityStatus = "completed"
    )

    $profName = [string](Get-PropOrDefaultV121 -Object $Config -Name "question_profile" -Default "root_mechanism")
    $basePair = Assert-EvidenceUnitSelectionV121 -UnitMap $BaseUnitMap -EvidenceUnitIds $EvidenceUnitIds -UnitAId $UnitAId -UnitBId $UnitBId -ContextLabel "baseline"
    $baseCls  = Get-SideWeightClassificationV121 -WeightA $basePair.weight_a -WeightB $basePair.weight_b -MarginThreshold 0.25
    $baseBand = [string]$baseCls.weight_band

    $runsList = [System.Collections.Generic.List[object]]::new()
    $bandChangingStudies = [System.Collections.Generic.List[string]]::new()

    foreach ($p in @($PerturbationRuns)) {
        if ($null -eq $p) { continue }
        $pType = [string](Get-PropOrDefaultV121 -Object $p -Name "perturbation_type" -Default "study_axis_step")
        $tId   = [string](Get-PropOrDefaultV121 -Object $p -Name "target_id" -Default "")
        $wA    = Assert-ValidNumberV121 -Value (Get-PropOrDefaultV121 -Object $p -Name "side_a_w" -Default $null) -FieldName "side_a_w" -ContextLabel "perturbation:$tId"
        $wB    = Assert-ValidNumberV121 -Value (Get-PropOrDefaultV121 -Object $p -Name "side_b_w" -Default $null) -FieldName "side_b_w" -ContextLabel "perturbation:$tId"
        $pCls  = Get-SideWeightClassificationV121 -WeightA $wA -WeightB $wB -MarginThreshold 0.25

        $bandUnch = ([string]$pCls.weight_band -eq $baseBand)
        $crossed  = (-not $bandUnch)
        $wDelta   = [Math]::Round([Math]::Abs($wA - $wB), 6)
        $dShift   = [Math]::Round(($wDelta - [double]$baseCls.weight_delta), 6)

        $runsList.Add([PSCustomObject]@{
            perturbation_type        = $pType
            target_id                = $tId
            side_a_w                 = $pCls.side_a_weight
            side_b_w                 = $pCls.side_b_weight
            weight_delta             = $wDelta
            delta_shift              = $dShift
            weight_band              = [string]$pCls.weight_band
            weight_band_unchanged    = $bandUnch
            unchanged                = $bandUnch
            threshold_crossed        = $crossed
            nearest_threshold        = [double]$pCls.nearest_threshold
            nearest_margin           = [double]$pCls.nearest_margin
            nearest_threshold_margin = [double]$pCls.nearest_threshold_margin
        })
    }

    foreach ($l in @($LosoRuns)) {
        if ($null -eq $l) { continue }
        $dropId = [string](Get-PropOrDefaultV121 -Object $l -Name "dropped_study_id" -Default (Get-PropOrDefaultV121 -Object $l -Name "target_id" -Default ""))
        $wA     = Assert-ValidNumberV121 -Value (Get-PropOrDefaultV121 -Object $l -Name "side_a_w" -Default $null) -FieldName "side_a_w" -ContextLabel "loso:$dropId"
        $wB     = Assert-ValidNumberV121 -Value (Get-PropOrDefaultV121 -Object $l -Name "side_b_w" -Default $null) -FieldName "side_b_w" -ContextLabel "loso:$dropId"
        $lCls   = Get-SideWeightClassificationV121 -WeightA $wA -WeightB $wB -MarginThreshold 0.25

        $bandUnch = ([string]$lCls.weight_band -eq $baseBand)
        $crossed  = (-not $bandUnch)
        $wDelta   = [Math]::Round([Math]::Abs($wA - $wB), 6)
        $dShift   = [Math]::Round(($wDelta - [double]$baseCls.weight_delta), 6)

        if ($crossed -and -not [string]::IsNullOrWhiteSpace($dropId) -and (-not $bandChangingStudies.Contains($dropId))) {
            $bandChangingStudies.Add($dropId)
        }

        $runsList.Add([PSCustomObject]@{
            perturbation_type        = "leave_one_study_out"
            target_id                = $dropId
            dropped_study_id         = $dropId
            side_a_w                 = $lCls.side_a_weight
            side_b_w                 = $lCls.side_b_weight
            weight_delta             = $wDelta
            delta_shift              = $dShift
            weight_band              = [string]$lCls.weight_band
            weight_band_unchanged    = $bandUnch
            unchanged                = $bandUnch
            threshold_crossed        = $crossed
            nearest_threshold        = [double]$lCls.nearest_threshold
            nearest_margin           = [double]$lCls.nearest_margin
            nearest_threshold_margin = [double]$lCls.nearest_threshold_margin
        })
    }

    $runsArr   = @($runsList.ToArray())
    $totalRuns = ($runsArr | Measure-Object).Count
    $keptRuns  = @($runsArr | Where-Object { [bool]$_.weight_band_unchanged }).Count

    $overallFraction = if ($totalRuns -gt 0) {
        [Math]::Round(([double]$keptRuns / [double]$totalRuns), 4)
    } else {
        $null
    }

    $axisSummary     = Get-WeightBandSubsetSummaryV121 -Items @($runsArr | Where-Object { $_.perturbation_type -eq "study_axis_step" })
    $exponentSummary = Get-WeightBandSubsetSummaryV121 -Items @($runsArr | Where-Object { $_.perturbation_type -eq "profile_exponent_scale" })
    $losoSummary     = Get-WeightBandSubsetSummaryV121 -Items @($runsArr | Where-Object { $_.perturbation_type -eq "leave_one_study_out" })

    $marginCandidates = [System.Collections.Generic.List[object]]::new()
    $marginCandidates.Add([PSCustomObject]@{
        source                   = "baseline"
        perturbation_type        = "baseline"
        target_id                = ""
        nearest_threshold        = [double]$baseCls.nearest_threshold
        nearest_margin           = [double]$baseCls.nearest_margin
        nearest_threshold_margin = [double]$baseCls.nearest_threshold_margin
    })

    foreach ($r in $runsArr) {
        $marginCandidates.Add([PSCustomObject]@{
            source                   = "perturbation"
            perturbation_type        = [string]$r.perturbation_type
            target_id                = [string]$r.target_id
            nearest_threshold        = [double]$r.nearest_threshold
            nearest_margin           = [double]$r.nearest_margin
            nearest_threshold_margin = [double]$r.nearest_threshold_margin
        })
    }

    $closestCandidate = $marginCandidates |
        Sort-Object -Property @{ Expression = "nearest_margin"; Descending = $false } |
        Select-Object -First 1

    $topExpId = if ($null -ne $RankingSummary) {
        [string](Get-PropOrDefaultV121 -Object $RankingSummary -Name "baseline_top_exp_id" -Default "")
    } else {
        ""
    }

    $raterCount = (@($DualRaterRatings) | Measure-Object).Count
    $irrObj = [PSCustomObject]@{
        sample_size    = $raterCount
        kappa_eligible = ($raterCount -ge 10)
        kappa_value    = $null
        kappa_status   = "not_calculated"
        interpretation = "Cohen's kappa is not calculated in V121.2.2 regardless of sample size."
    }

    return [PSCustomObject]@{
        schema_version                   = "1.2.2"
        question_profile                 = $profName
        audit_scope                      = [PSCustomObject]@{
            study_axis_step        = $true
            profile_exponent_scale = $true
            leave_one_study_out    = $true
            experiment_selection   = $false
        }
        baseline                         = [PSCustomObject]@{
            top_exp_id               = $topExpId
            side_a_weight            = [double]$baseCls.side_a_weight
            side_b_weight            = [double]$baseCls.side_b_weight
            weight_delta             = [double]$baseCls.weight_delta
            weight_band              = $baseBand
            nearest_threshold        = [double]$baseCls.nearest_threshold
            nearest_margin           = [double]$baseCls.nearest_margin
            nearest_threshold_margin = [double]$baseCls.nearest_threshold_margin
        }
        baseline_top_exp_id              = $topExpId
        baseline_weight_band             = $baseBand
        baseline_nearest_margin          = [double]$baseCls.nearest_margin
        total_weight_band_runs           = $totalRuns
        weight_band_stability_fraction   = $overallFraction
        stability_fraction_p             = $overallFraction
        weight_band_stability_by_type    = [PSCustomObject]@{
            study_axis_step        = $axisSummary
            profile_exponent_scale = $exponentSummary
            leave_one_study_out    = $losoSummary
        }
        closest_to_flip_margin           = [double]$closestCandidate.nearest_margin
        closest_to_flip_source           = [PSCustomObject]@{
            source                   = [string]$closestCandidate.source
            perturbation_type        = [string]$closestCandidate.perturbation_type
            target_id                = [string]$closestCandidate.target_id
            nearest_threshold        = [double]$closestCandidate.nearest_threshold
            nearest_threshold_margin = [double]$closestCandidate.nearest_threshold_margin
        }
        band_changing_studies            = @($bandChangingStudies.ToArray())
        dominant_study_risk              = @($bandChangingStudies.ToArray())
        weight_sensitivity_status        = $WeightSensitivityStatus
        experiment_selection_sensitivity = [PSCustomObject]@{
            status              = "not_applicable"
            baseline_top_exp_id = $topExpId
            reason              = "The experiment-ranking function does not depend on study evidence weights or profile exponents."
        }
        dual_rater_reliability           = $irrObj
        runs                             = $runsArr
    }
}
