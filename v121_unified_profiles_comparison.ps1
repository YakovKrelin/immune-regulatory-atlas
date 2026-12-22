Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Get-QuestionProfileWeightsV121 {
    param([string]$ProfileName)
    switch ($ProfileName.ToLowerInvariant()) {
        "mechanism"                { return @{ a = 0.50; b = 0.25; c = 0.25 } }
        "translational"            { return @{ a = 0.25; b = 0.50; c = 0.25 } }
        "replication_or_measurement" { return @{ a = 0.25; b = 0.25; c = 0.50 } }
        "balanced"                 { return @{ a = 0.34; b = 0.33; c = 0.33 } }
        default                    { throw "Unsupported question_profile '$ProfileName'." }
    }
}

function Get-ScoreWithCustomExponentsV121 {
    param([object[]]$StudyAssessments, [object[]]$EvidenceUnits, [hashtable]$Exponents)
    $a = [double]$Exponents.a; $b = [double]$Exponents.b; $c = [double]$Exponents.c

    $scored = @(
        foreach ($st in @($StudyAssessments)) {
            $cVal = [double]$st.axes.C; $rVal = [double]$st.axes.R; $mVal = [double]$st.axes.M
            $w = if ($cVal -le 0 -or $rVal -le 0 -or $mVal -le 0) {
                0.0
            } else {
                [Math]::Round(
                    10.0 *
                    ([Math]::Pow($cVal / 4.0, $a)) *
                    ([Math]::Pow($rVal / 4.0, $b)) *
                    ([Math]::Pow($mVal / 4.0, $c)),
                    4
                )
            }
            [PSCustomObject][ordered]@{
                study_id         = [string]$st.study_id
                evidence_unit_id = [string]$st.evidence_unit_id
                weight_w_0_10    = $w
            }
        }
    )

    $unitMap = @{}
    foreach ($u in @($EvidenceUnits)) {
        $uid = [string]$u.evidence_unit_id
        if ([string]::IsNullOrWhiteSpace($uid)) {
            throw "MISSING EVIDENCE UNIT ID."
        }
        if ($unitMap.ContainsKey($uid)) {
            throw "DUPLICATE UNIT IN SCORE MAP: '$uid'"
        }
        $members = @($scored | Where-Object { $_.evidence_unit_id -eq $uid })
        $unitMap[$uid] = if ($members.Count -gt 0) {
            [Math]::Round(
                (($members | ForEach-Object { [double]$_.weight_w_0_10 } |
                    Measure-Object -Maximum).Maximum),
                4
            )
        } else {
            0.0
        }
    }

    return $unitMap
}

function Get-SideWeightClassificationV121 {
    param([double]$WeightA, [double]$WeightB)
    $delta = [Math]::Round([Math]::Abs($WeightA - $WeightB), 4)
    $band = if ($delta -lt 1.5) {
        "unresolved"
    } elseif ($delta -lt 4.0) {
        "leaning"
    } else {
        "dominated"
    }
    return [PSCustomObject][ordered]@{
        side_weight_a = [Math]::Round($WeightA, 4)
        side_weight_b = [Math]::Round($WeightB, 4)
        weight_delta  = $delta
        weight_band   = $band
    }
}

function Invoke-CaseProfileAuditV121 {
    param(
        [object]$Config,
        [string]$UnitAId,
        [string]$UnitBId,
        [string]$ProfileName
    )
    $baseExp = Get-QuestionProfileWeightsV121 -ProfileName $ProfileName

    $baseMap = Get-ScoreWithCustomExponentsV121 `
        -StudyAssessments $Config.study_assessments `
        -EvidenceUnits $Config.evidence_units `
        -Exponents $baseExp

    $baseW = Get-SideWeightClassificationV121 `
        -WeightA ([double]$baseMap[$UnitAId]) `
        -WeightB ([double]$baseMap[$UnitBId])
    $baseBand = $baseW.weight_band
    $runs = @()
    $categoryChanges = @()
    $winnerChanges = @()
    $rankingChanges = @()

    # Baseline ranking of evidence units.
    $baseRanking = @(
        $baseMap.Keys |
            ForEach-Object {
                [PSCustomObject]@{
                    evidence_unit_id = [string]$_
                    score = [double]$baseMap[$_]
                }
            } |
            Sort-Object -Property @{ Expression = "score"; Descending = $true },
                                  @{ Expression = "evidence_unit_id"; Descending = $false }
    )

    $baseWinner = if ($baseRanking.Count -gt 0) {
        $baseRanking[0].evidence_unit_id
    } else {
        $null
    }

    $baseRankingSignature = ($baseRanking |
        ForEach-Object { $_.evidence_unit_id }) -join "|"

    function Get-RunStabilityV121 {
        param(
            [hashtable]$ScoreMap,
            [string]$BaselineWinner,
            [string]$BaselineRankingSignature,
            [string]$BaselineBand,
            [string]$UnitA,
            [string]$UnitB
        )

        $ranking = @(
            $ScoreMap.Keys |
                ForEach-Object {
                    [PSCustomObject]@{
                        evidence_unit_id = [string]$_
                        score = [double]$ScoreMap[$_]
                    }
                } |
                Sort-Object -Property @{ Expression = "score"; Descending = $true },
                                      @{ Expression = "evidence_unit_id"; Descending = $false }
        )

        $winner = if ($ranking.Count -gt 0) {
            $ranking[0].evidence_unit_id
        } else {
            $null
        }

        $signature = ($ranking |
            ForEach-Object { $_.evidence_unit_id }) -join "|"

        $band = (Get-SideWeightClassificationV121 `
            -WeightA ([double]$ScoreMap[$UnitA]) `
            -WeightB ([double]$ScoreMap[$UnitB])).weight_band

        return [PSCustomObject]@{
            category_unchanged = ($band -eq $BaselineBand)
            winner_unchanged = ($null -ne $winner -and $winner -eq $BaselineWinner)
            ranking_unchanged = ($signature -eq $BaselineRankingSignature)
            winner = $winner
            ranking_signature = $signature
        }
    }


    # A. Single-axis perturbations.
    foreach ($st in @($Config.study_assessments)) {
        $sid = [string]$st.study_id
        foreach ($ax in @("C", "R", "M")) {
            foreach ($delta in @(-1, 1)) {
                $curVal = [int]$st.axes.$ax
                $newVal = $curVal + $delta

                if ($newVal -lt 0 -or $newVal -gt 4) {
                    continue
                }

                $cloned = @(
                    foreach ($s in @($Config.study_assessments)) {
                        $cCopy = [int]$s.axes.C
                        $rCopy = [int]$s.axes.R
                        $mCopy = [int]$s.axes.M

                        if ([string]$s.study_id -eq $sid) {
                            switch ($ax) {
                                "C" { $cCopy = $newVal }
                                "R" { $rCopy = $newVal }
                                "M" { $mCopy = $newVal }
                            }
                        }

                        [PSCustomObject][ordered]@{
                            study_id = [string]$s.study_id
                            evidence_unit_id = [string]$s.evidence_unit_id
                            axes = [PSCustomObject][ordered]@{
                                C = $cCopy
                                R = $rCopy
                                M = $mCopy
                            }
                        }
                    }
                )

                $uMap = Get-ScoreWithCustomExponentsV121 `
                    -StudyAssessments $cloned `
                    -EvidenceUnits $Config.evidence_units `
                    -Exponents $baseExp

                $result = Get-RunStabilityV121 `
                    -ScoreMap $uMap `
                    -BaselineWinner $baseWinner `
                    -BaselineRankingSignature $baseRankingSignature `
                    -BaselineBand $baseBand `
                    -UnitA $UnitAId `
                    -UnitB $UnitBId

                $runs += $result
            }
        }
    }

    
# B. Profile exponent perturbations.
    foreach ($wAx in @("A", "B", "C")) {
        foreach ($factor in @(0.8, 1.2)) {
            $a = [double]$baseExp.a
            $b = [double]$baseExp.b
            $c = [double]$baseExp.c

            switch ($wAx) {
                "A" { $a *= $factor }
                "B" { $b *= $factor }
                "C" { $c *= $factor }
            }

            $sum = $a + $b + $c

            $renorm = @{
                a = ($a / $sum)
                b = ($b / $sum)
                c = ($c / $sum)
            }

            $uMap = Get-ScoreWithCustomExponentsV121 `
                -StudyAssessments $Config.study_assessments `
                -EvidenceUnits $Config.evidence_units `
                -Exponents $renorm

            $result = Get-RunStabilityV121 `
                -ScoreMap $uMap `
                -BaselineWinner $baseWinner `
                -BaselineRankingSignature $baseRankingSignature `
                -BaselineBand $baseBand `
                -UnitA $UnitAId `
                -UnitB $UnitBId

            $runs += $result
        }
    }

    # C. Leave-one-study-out.
    foreach ($st in @($Config.study_assessments)) {
        $sid = [string]$st.study_id

        $rem = @(
            $Config.study_assessments |
                Where-Object { [string]$_.study_id -ne $sid }
        )

        $uMap = Get-ScoreWithCustomExponentsV121 `
            -StudyAssessments $rem `
            -EvidenceUnits $Config.evidence_units `
            -Exponents $baseExp

        $result = Get-RunStabilityV121 `
            -ScoreMap $uMap `
            -BaselineWinner $baseWinner `
            -BaselineRankingSignature $baseRankingSignature `
            -BaselineBand $baseBand `
            -UnitA $UnitAId `
            -UnitB $UnitBId

        if (-not $result.category_unchanged) {
            $categoryChanges += $sid
        }

        if (-not $result.winner_unchanged) {
            $winnerChanges += $sid
        }

        if (-not $result.ranking_unchanged) {
            $rankingChanges += $sid
        }

        $runs += $result
    }

    # D. Calculate separate stability measures.
    $total = @($runs).Count

    if ($total -gt 0) {
        $categoryKept = @(
            $runs | Where-Object { $_.category_unchanged }
        ).Count

        $winnerKept = @(
            $runs | Where-Object { $_.winner_unchanged }
        ).Count

        $rankingKept = @(
            $runs | Where-Object { $_.ranking_unchanged }
        ).Count

        $categoryStability = [Math]::Round($categoryKept / $total, 4)
        $winnerStability = [Math]::Round($winnerKept / $total, 4)
        $rankingStability = [Math]::Round($rankingKept / $total, 4)
    }
    else {
        $categoryStability = $null
        $winnerStability = $null
        $rankingStability = $null
    }

    $stabClass = if (
        $null -ne $categoryStability -and
        $categoryStability -ge 0.90 -and
        $categoryChanges.Count -eq 0
    ) {
        "Stable"
    }
    elseif ($null -eq $categoryStability) {
        "NotEvaluated"
    }
    elseif ($categoryStability -ge 0.70) {
        "Fragile"
    }
    else {
        "Unstable"
    }

    return [PSCustomObject][ordered]@{
        short_case      = [string]$Config.short_case
        profile         = $ProfileName
        side_a_w        = $baseW.side_weight_a
        side_b_w        = $baseW.side_weight_b
        delta           = $baseW.weight_delta
        weight_band     = $baseW.weight_band
        category_stability_rate     = $categoryStability
        winner_stability_p       = $winnerStability
        ranking_stability_p      = $rankingStability
        category_stability_class = $stabClass
        category_change_scenarios   = if ($categoryChanges.Count -gt 0) {
            $categoryChanges -join ", "
        } else {
            "none"
        }
        winner_changes_loso      = if ($winnerChanges.Count -gt 0) {
            $winnerChanges -join ", "
        } else {
            "none"
        }
        ranking_changes_loso     = if ($rankingChanges.Count -gt 0) {
            $rankingChanges -join ", "
        } else {
            "none"
        }
        baseline_winner          = $baseWinner
    }
}

$covidExpandedV121 = [PSCustomObject][ordered]@{
    short_case = "COVID_EXPANDED"
    evidence_units = @(
        [PSCustomObject][ordered]@{ evidence_unit_id = "EU_EARLY_ANTIVIRAL"; label = "Early antiviral unit" },
        [PSCustomObject][ordered]@{ evidence_unit_id = "EU_LATE_CYTOKINE_STORM"; label = "Late cytokine storm unit" }
    )
    study_assessments = @(
        [PSCustomObject][ordered]@{ study_id = "STUDY_COVID_EARLY_01"; evidence_unit_id = "EU_EARLY_ANTIVIRAL"; axes = [PSCustomObject][ordered]@{ C = 3; R = 3; M = 3 } },
        [PSCustomObject][ordered]@{ study_id = "STUDY_COVID_EARLY_02"; evidence_unit_id = "EU_EARLY_ANTIVIRAL"; axes = [PSCustomObject][ordered]@{ C = 3; R = 4; M = 3 } },
        [PSCustomObject][ordered]@{ study_id = "STUDY_COVID_LATE_01";  evidence_unit_id = "EU_LATE_CYTOKINE_STORM"; axes = [PSCustomObject][ordered]@{ C = 2; R = 4; M = 3 } },
        [PSCustomObject][ordered]@{ study_id = "STUDY_COVID_LATE_02";  evidence_unit_id = "EU_LATE_CYTOKINE_STORM"; axes = [PSCustomObject][ordered]@{ C = 3; R = 3; M = 4 } }
    )
}

$tnfConfigV121 = [PSCustomObject][ordered]@{
    short_case = "TNF_CONFLICT"
    evidence_units = @(
        [PSCustomObject][ordered]@{ evidence_unit_id = "EU_TNF_TNFR1_INFLAMMATION"; label = "TNFR1 injury unit" },
        [PSCustomObject][ordered]@{ evidence_unit_id = "EU_TNF_TNFR2_REGULATORY"; label = "TNFR2 regulatory unit" }
    )
    study_assessments = @(
        [PSCustomObject][ordered]@{ study_id = "STUDY_TNF_TNFR1_01"; evidence_unit_id = "EU_TNF_TNFR1_INFLAMMATION"; axes = [PSCustomObject][ordered]@{ C = 3; R = 4; M = 3 } },
        [PSCustomObject][ordered]@{ study_id = "STUDY_TNF_TNFR1_02"; evidence_unit_id = "EU_TNF_TNFR1_INFLAMMATION"; axes = [PSCustomObject][ordered]@{ C = 3; R = 3; M = 4 } },
        [PSCustomObject][ordered]@{ study_id = "STUDY_TNF_TNFR2_01"; evidence_unit_id = "EU_TNF_TNFR2_REGULATORY";   axes = [PSCustomObject][ordered]@{ C = 3; R = 3; M = 3 } },
        [PSCustomObject][ordered]@{ study_id = "STUDY_TNF_TNFR2_02"; evidence_unit_id = "EU_TNF_TNFR2_REGULATORY";   axes = [PSCustomObject][ordered]@{ C = 2; R = 4; M = 3 } }
    )
}

$profiles = @("mechanism", "translational", "replication_or_measurement", "balanced")
$allRows = @(
    foreach ($p in $profiles) {
        Invoke-CaseProfileAuditV121 -Config $covidExpandedV121 -UnitAId "EU_EARLY_ANTIVIRAL" -UnitBId "EU_LATE_CYTOKINE_STORM" -ProfileName $p
        Invoke-CaseProfileAuditV121 -Config $tnfConfigV121 -UnitAId "EU_TNF_TNFR1_INFLAMMATION" -UnitBId "EU_TNF_TNFR2_REGULATORY" -ProfileName $p
    }
)

foreach ($row in $allRows) {
    Write-Output ("{0,-15} | {1,-26} | A={2,6} | B={3,6} | delta={4,6} ({5,-10}) | {6,-12} (category_stability={7,6}; category_changes={8})" -f `
        $row.short_case, $row.profile, $row.side_a_w, $row.side_b_w, $row.delta, $row.weight_band, $row.category_stability_class, $row.category_stability_rate, $row.category_change_scenarios)
}


# ============================================================
# IFNG V121 - LOAD FOUR VALIDATED PROFILE WEIGHTS
# ============================================================

$ifngCaseId = "CASE_IFNG_ANTIVIRAL_VS_TISSUE_IMMUNOPATHOLOGY_V121"

$ifngProfilesRoot = Join-Path $PSScriptRoot (
    "runs\${ifngCaseId}_PROFILES"
)

$ifngUnitA = "EU_IFNG_PATHOGEN_CONTROL"
$ifngUnitB = "EU_IFNG_IMMUNOPATHOLOGY"

function Get-IfngProfileComparisonV121 {
    param(
        [Parameter(Mandatory)]
        [string]$ProfileName,

        [Parameter(Mandatory)]
        [string]$ProfileRoot,

        [Parameter(Mandatory)]
        [string]$UnitAId,

        [Parameter(Mandatory)]
        [string]$UnitBId
    )

    $file = Join-Path $ProfileRoot (
        "${ifngCaseId}_${ProfileName}\weights.json"
    )

    if (-not (Test-Path -LiteralPath $file)) {
        throw "Missing IFNG profile file: $file"
    }

    $rawJson = [System.IO.File]::ReadAllText($file, [System.Text.Encoding]::UTF8).TrimStart([char]0xFEFF)
    $data = $rawJson | ConvertFrom-Json

        $expectedWithProfile = "${ifngCaseId}_${ProfileName}"
    if ([string]$data.case_id -notin @($ifngCaseId, $expectedWithProfile)) {
        throw "Unexpected case_id '$($data.case_id)' in $file"
    }

    $units = @($data.units)

    $unitA = @($units | Where-Object {
        $_.evidence_unit_id -eq $UnitAId
    })

    $unitB = @($units | Where-Object {
        $_.evidence_unit_id -eq $UnitBId
    })

    if ($unitA.Length -ne 1 -or $unitB.Length -ne 1) {
        throw "Expected exactly one record for each IFNG evidence unit in $file"
    }

    $a = [double]$unitA[0].unit_weight_w
    $b = [double]$unitB[0].unit_weight_w

    if (
        [double]::IsNaN($a) -or
        [double]::IsNaN($b) -or
        [double]::IsInfinity($a) -or
        [double]::IsInfinity($b)
    ) {
        throw "Invalid unit weight in $file"

    if (
        $a -lt 0.0 -or $a -gt 10.0 -or
        $b -lt 0.0 -or $b -gt 10.0
    ) {
        throw "Unit weight outside valid 0-10 range in $file (A=$a; B=$b)"
    }
    }

    $delta = [Math]::Round([Math]::Abs($a - $b), 4)

    if ($delta -lt 1.5) {
        $band = "unresolved"
        $winner = "none"
    }
    elseif ($delta -lt 4.0) {
        $band = "leaning"
        $winner = if ($a -gt $b) { $UnitAId } else { $UnitBId }
    }
    else {
        $band = "dominated"
        $winner = if ($a -gt $b) { $UnitAId } else { $UnitBId }
    }

    [PSCustomObject]@{
        CaseId         = $ifngCaseId
        Profile        = $ProfileName
        UnitA           = $UnitAId
        UnitAWeight     = $a
        UnitB           = $UnitBId
        UnitBWeight     = $b
        Delta           = $delta
        WeightBand      = $band
        LeadingUnit     = $winner
        SourceFile      = $file
    }
}

$ifngRows = @(
    foreach ($profile in $profiles) {
        Get-IfngProfileComparisonV121 `
            -ProfileName $profile.ToUpperInvariant() `
            -ProfileRoot $ifngProfilesRoot `
            -UnitAId $ifngUnitA `
            -UnitBId $ifngUnitB
    }
)

Write-Host "`n========== IFNG CROSS-PROFILE COMPARISON (4 DECIMALS) ==========" -ForegroundColor Cyan
$inv = [System.Globalization.CultureInfo]::InvariantCulture
$srcRows = @($ifngRows)
if ($srcRows.Count -ne 4) { throw "IFNG CROSS-PROFILE VALIDATION FAILED: expected 4 profiles, found $($srcRows.Count)." }
$expectedProfiles = @("MECHANISM", "TRANSLATIONAL", "REPLICATION_OR_MEASUREMENT", "BALANCED")
$actualProfiles = @($srcRows | ForEach-Object { [string]$_.Profile })
foreach ($expected in $expectedProfiles) {
    $count = @($actualProfiles | Where-Object { $_ -eq $expected }).Count
    if ($count -ne 1) { throw "IFNG CROSS-PROFILE VALIDATION FAILED: profile '$expected' occurs $count times." }
}
$crossWithDirection = @(
    foreach ($r in $srcRows) {
        $pA = $r.PSObject.Properties["A"]; $pB = $r.PSObject.Properties["B"]
        $pWA = $r.PSObject.Properties["UnitAWeight"]; $pWB = $r.PSObject.Properties["UnitBWeight"]
        $rawA = if ($null -ne $pA) { [string]$pA.Value } elseif ($null -ne $pWA) { [string]$pWA.Value } else { "0" }
        $rawB = if ($null -ne $pB) { [string]$pB.Value } elseif ($null -ne $pWB) { [string]$pWB.Value } else { "0" }
        $wA = [double]::Parse($rawA.Replace(',', '.'), $inv)
        $wB = [double]::Parse($rawB.Replace(',', '.'), $inv)
        $pDl = $r.PSObject.Properties["Delta"]
        $dl = if ($null -ne $pDl) { [double]::Parse(([string]$pDl.Value).Replace(',', '.'), $inv) } else { [Math]::Round([Math]::Abs($wA - $wB), 4) }
        $numUnit = if ($wA -gt $wB) { "A" } elseif ($wB -gt $wA) { "B" } else { "TIE" }
        $pCl = $r.PSObject.Properties["Classification"]; $pWb = $r.PSObject.Properties["WeightBand"]
        $clsVal = if ($null -ne $pCl) { [string]$pCl.Value } elseif ($null -ne $pWb) { [string]$pWb.Value } else { "unresolved" }
        $pDw = $r.PSObject.Properties["DecisiveWinner"]; $pLu = $r.PSObject.Properties["LeadingUnit"]
        $decWin = if ($clsVal -eq "unresolved") { "NONE" } elseif ($null -ne $pDw -and [string]$pDw.Value) { [string]$pDw.Value } elseif ($null -ne $pLu -and [string]$pLu.Value) { [string]$pLu.Value } else { "NONE" }
        $pPr = $r.PSObject.Properties["Profile"]
        $profName = if ($null -ne $pPr) { [string]$pPr.Value } else { "" }
        [PSCustomObject]@{ Profile = $profName; UnitAWeight = $wA.ToString("0.0000", $inv); UnitBWeight = $wB.ToString("0.0000", $inv); Delta = $dl.ToString("0.0000", $inv); NumericallyHigherUnit = $numUnit; DecisiveWinner = $decWin; Classification = $clsVal }
    }
)
foreach ($dr in @($crossWithDirection)) {
    $aNum = [double]::Parse([string]$dr.UnitAWeight, $inv); $bNum = [double]::Parse([string]$dr.UnitBWeight, $inv)
    $expNum = if ($aNum -gt $bNum) { "A" } elseif ($bNum -gt $aNum) { "B" } else { "TIE" }
    if ($dr.NumericallyHigherUnit -ne $expNum) { throw "Numerical direction mismatch: $($dr.Profile) (got $($dr.NumericallyHigherUnit), expected $expNum)" }
}
@($crossWithDirection) | Format-Table Profile, UnitAWeight, UnitBWeight, Delta, NumericallyHigherUnit, DecisiveWinner, Classification -AutoSize

if (-not (Get-Variable -Name "threshText" -Scope Local -ErrorAction SilentlyContinue)) { $threshText = "not specified" }
Write-Host ("Supplementary stability rule: StabilityRate is the proportion of scenarios preserving the baseline outcome. Threshold rule in script: {0}" -f $threshText)

Write-Host "`n========== IFNG BASELINE WEIGHT REPRODUCTION VALIDATION ==========" -ForegroundColor Cyan
$ifngValidationRows = @()
$pRoot = if (Get-Variable -Name "ifngProfilesRoot" -ErrorAction SilentlyContinue) { [string]$ifngProfilesRoot } else { Join-Path $PSScriptRoot "profiles" }
$cId = if (Get-Variable -Name "ifngCaseId" -ErrorAction SilentlyContinue) { [string]$ifngCaseId } else { "CASE_IFNG_ANTIVIRAL_VS_TISSUE_IMMUNOPATHOLOGY_V121" }
$uA = if (Get-Variable -Name "ifngUnitA" -ErrorAction SilentlyContinue) { [string]$ifngUnitA } else { "EU_IFNG_PATHOGEN_CONTROL" }
$uB = if (Get-Variable -Name "ifngUnitB" -ErrorAction SilentlyContinue) { [string]$ifngUnitB } else { "EU_IFNG_IMMUNOPATHOLOGY" }
$expectedStudyIds = @(
    "STUDY_IFNG_DEFENSE_01",
    "STUDY_IFNG_DEFENSE_02",
    "STUDY_IFNG_PATHOLOGY_01",
    "STUDY_IFNG_PATHOLOGY_02"
)
$expectedUnitIds = @($uA, $uB)
$pipeRows = if (Get-Variable -Name "ifngSummary" -ErrorAction SilentlyContinue) { @($ifngSummary) } elseif (Get-Variable -Name "ifngRows" -ErrorAction SilentlyContinue) { @($ifngRows) } else { @() }
foreach ($prof in @("MECHANISM", "TRANSLATIONAL", "REPLICATION_OR_MEASUREMENT", "BALANCED")) {
    $exp = switch ($prof) { "MECHANISM" { @{a=0.50;b=0.25;c=0.25} } "TRANSLATIONAL" { @{a=0.25;b=0.50;c=0.25} } "REPLICATION_OR_MEASUREMENT" { @{a=0.25;b=0.25;c=0.50} } "BALANCED" { @{a=0.34;b=0.33;c=0.33} } }
    $exp = [PSCustomObject]$exp
    $wFile = Join-Path $pRoot "${cId}_${prof}\weights.json"
    if (-not (Test-Path -LiteralPath $wFile -PathType Leaf)) { $wFile = Join-Path $PSScriptRoot "${cId}_${prof}\weights.json" }
    $doc = ([System.IO.File]::ReadAllText($wFile, [System.Text.Encoding]::UTF8).TrimStart([char]0xFEFF).Trim()) | ConvertFrom-Json
    $sList = @($doc.studies); $uList = @($doc.units)
    $sIds = @($sList | ForEach-Object { [string]$_.study_id })
    $uIds = @($uList | ForEach-Object { [string]$_.evidence_unit_id })
    $nonEmptySIds = @($sIds | Where-Object { -not [string]::IsNullOrWhiteSpace($_) })
    $uniqueSIds = @($nonEmptySIds | Sort-Object -Unique)
    $expectedSorted = @($expectedStudyIds | Sort-Object -Unique)
    $missingStudies = @($expectedSorted | Where-Object { $uniqueSIds -notcontains $_ })
    $unexpectedStudies = @($uniqueSIds | Where-Object { $expectedSorted -notcontains $_ })
    if ($sList.Count -ne $expectedSorted.Count -or $nonEmptySIds.Count -ne $sList.Count -or $uniqueSIds.Count -ne $expectedSorted.Count -or $missingStudies.Count -gt 0 -or $unexpectedStudies.Count -gt 0) {
        throw "STUDY ID MISMATCH: $prof (count=$($sList.Count), unique=$($uniqueSIds.Count), missing=$($missingStudies -join ','), unexpected=$($unexpectedStudies -join ','))"
    }
    $uListArr = @($uList)
    $uIdsArr = @($uIds | Where-Object { -not [string]::IsNullOrWhiteSpace($_) })
    $uUniqueArr = @($uIdsArr | Sort-Object -Unique)
    $expUnitArr = @($expectedUnitIds)
    $missingUnits = @($expUnitArr | Where-Object { $uIdsArr -notcontains $_ })
    if ($uListArr.Count -ne $expUnitArr.Count -or $uIdsArr.Count -ne $uListArr.Count -or $uUniqueArr.Count -ne $uListArr.Count -or $missingUnits.Count -gt 0) {
        throw "UNIT ID / UNIQUENESS MISMATCH: $prof (units=$($uListArr.Count), unique=$($uUniqueArr.Count), missing=$($missingUnits -join ','))"
    }
    foreach ($stCheck in $sList) {
        $stUnit = [string]$stCheck.evidence_unit_id

        if ([string]::IsNullOrWhiteSpace($stUnit)) {
            throw "MISSING EVIDENCE UNIT ON STUDY: $prof / $($stCheck.study_id)"
        }
        if ($expectedUnitIds -notcontains $stUnit) {
            throw "UNKNOWN EVIDENCE UNIT ON STUDY: $prof / $($stCheck.study_id) -> $stUnit"
        }
    }
    $sMap = @{}
    foreach ($exponentName in @("a", "b", "c")) {
        if ($null -eq $exp.PSObject.Properties[$exponentName]) {
            throw "MISSING EXPONENT: $prof / $exponentName"
        }
    }


    foreach ($exponentName in @("a", "b", "c")) {
        $exponentValue = [double]$exp.$exponentName

        if (
            [double]::IsNaN($exponentValue) -or
            [double]::IsInfinity($exponentValue) -or
            $exponentValue -lt 0.0
        ) {
            throw "INVALID EXPONENT: $prof / $exponentName / $exponentValue"
        }
    }

    $exponentSum = [double]$exp.a + [double]$exp.b + [double]$exp.c

    if ([Math]::Abs($exponentSum - 1.0) -gt 0.0001) {
        throw "EXPONENTS MUST SUM TO 1: $prof / sum=$exponentSum"
    }
    foreach ($st in $sList) {
        $sid = [string]$st.study_id
        if ([string]::IsNullOrWhiteSpace($sid)) {
            throw "MISSING STUDY ID: $prof"
        }

        $axisSource = if ($st.PSObject.Properties["axes"] -and $null -ne $st.axes) {
            $st.axes
        } else {
            $st
        }

        foreach ($axisName in @("C", "R", "M")) {
            $axisProperty = $axisSource.PSObject.Properties[$axisName]

            if (
                $null -eq $axisProperty -or
                [string]::IsNullOrWhiteSpace([string]$axisProperty.Value)
            ) {
                throw "MISSING AXIS VALUE: $prof / $sid / $axisName"
            }
        }

        $cV = [double]::Parse(([string]$axisSource.C).Replace(',', '.'), $inv)
        $rV = [double]::Parse(([string]$axisSource.R).Replace(',', '.'), $inv)
        $mV = [double]::Parse(([string]$axisSource.M).Replace(',', '.'), $inv)

        foreach ($axisEntry in @(
            @{ Name = "C"; Value = $cV }
            @{ Name = "R"; Value = $rV }
            @{ Name = "M"; Value = $mV }
        )) {
            $axisValue = [double]$axisEntry.Value

            if (
                [double]::IsNaN($axisValue) -or
                [double]::IsInfinity($axisValue) -or
                $axisValue -lt 0.0 -or
                $axisValue -gt 4.0
            ) {
                throw "INVALID AXIS VALUE: $prof / $sid / $($axisEntry.Name) / $axisValue"
            }
        }

        $calcS = [Math]::Round(
            10.0 *
            [Math]::Pow($cV / 4.0, [double]$exp.a) *
            [Math]::Pow($rV / 4.0, [double]$exp.b) *
            [Math]::Pow($mV / 4.0, [double]$exp.c),
            4
        )

        $storS = [Math]::Round(
            [double]::Parse(([string]$st.weight_w_0_10).Replace(',', '.'), $inv),
            4
        )

        if ([Math]::Abs($calcS - $storS) -gt 0.0001) {
            throw "STUDY SCORE MISMATCH: $prof / $sid"
        }

        if ($sMap.ContainsKey($sid)) {
            throw "DUPLICATE STUDY ID: $prof / $sid"
        }

        $sMap[$sid] = $calcS
    }


    $uMap = @{}

    foreach ($un in $uList) {
        $uid = [string]$un.evidence_unit_id

        if ([string]::IsNullOrWhiteSpace($uid)) {
            throw "MISSING EVIDENCE UNIT ID: $prof"
        }

        $members = @(
            $sList | Where-Object {
                [string]$_.evidence_unit_id -eq $uid
            }
        )

        if ($members.Count -eq 0) {
            throw "NO MEMBER STUDIES FOR UNIT: $prof / $uid"
        }

        $mVals = @(
            $members | ForEach-Object {
                $memberId = [string]$_.study_id

                if (-not $sMap.ContainsKey($memberId)) {
                    throw "MISSING SCORED STUDY: $prof / $uid / $memberId"
                }

                [double]$sMap[$memberId]
            }
        )

        $calcMax = [Math]::Round(
            [double](($mVals | Measure-Object -Maximum).Maximum), 4
        )

        $calcSum = [Math]::Round(
            [double](($mVals | Measure-Object -Sum).Sum), 4
        )

        $storedMax = [Math]::Round(
            [double]::Parse(([string]$un.unit_weight_w).Replace(',', '.'), $inv),
            4
        )

        if ([Math]::Abs($calcMax - $storedMax) -gt 0.0001) {
            throw "UNIT MAX MISMATCH: $prof / $uid / calculated=$calcMax / stored=$storedMax"
        }

        if ($null -eq $un.PSObject.Properties['unit_sum_w']) {
            throw "MISSING unit_sum_w: $prof / $uid"
        }

        $storedSum = [Math]::Round(
            [double]::Parse(([string]$un.unit_sum_w).Replace(',', '.'), $inv),
            4
        )

        if ([Math]::Abs($calcSum - $storedSum) -gt 0.0001) {
            throw "UNIT SUM MISMATCH: $prof / $uid / calculated=$calcSum / stored=$storedSum"
        }

        if ($null -eq $un.PSObject.Properties['member_count']) {
            throw "MISSING member_count: $prof / $uid"
        }

        $storedMemberCount = 0

        if (
            -not [int]::TryParse(
                [string]$un.member_count,
                [ref]$storedMemberCount
            ) -or
            $storedMemberCount -lt 1
        ) {
            throw "INVALID member_count: $prof / $uid / $($un.member_count)"
        }

        if ($storedMemberCount -ne $members.Count) {
            throw "MEMBER COUNT MISMATCH: $prof / $uid / calculated=$($members.Count) / stored=$storedMemberCount"
        }

        $uMap[$uid] = $calcMax
    }

    if (
        -not $uMap.ContainsKey([string]$uA) -or
        -not $uMap.ContainsKey([string]$uB)
    ) {
        throw "COMPARISON UNIT MISSING FROM SCORE MAP: $prof / A=$uA / B=$uB"
    }
    $bDel = [Math]::Round(
        [Math]::Abs([double]$uMap[$uA] - [double]$uMap[$uB]), 4
    )

    $bBnd = if ($bDel -lt 1.5) {
        "unresolved"
    } elseif ($bDel -lt 4.0) {
        "leaning"
    } else {
        "dominated"
    }

    $matchingRows = @(
        $pipeRows | Where-Object {
            [string]$_.Profile -eq $prof
        }
    )

    if ($matchingRows.Count -ne 1) {
        throw "BASELINE ROW COUNT MISMATCH: $prof / expected=1 / found=$($matchingRows.Count)"
    }

    $matchRow = $matchingRows[0]
    $rawPA = $matchRow.UnitAWeight
    if ($matchRow.PSObject.Properties["A"]) { $rawPA = $matchRow.A }
    $rawPB = $matchRow.UnitBWeight
    if ($matchRow.PSObject.Properties["B"]) { $rawPB = $matchRow.B }
    $rawPBnd = $matchRow.WeightBand
    if ($matchRow.PSObject.Properties["Classification"]) { $rawPBnd = $matchRow.Classification }
    $pA = [Math]::Round([double]::Parse(([string]$rawPA).Replace(',', '.'), $inv), 4)
    $pB = [Math]::Round([double]::Parse(([string]$rawPB).Replace(',', '.'), $inv), 4)
    $pDel = [Math]::Round([double]::Parse(([string]$matchRow.Delta).Replace(',', '.'), $inv), 4)
    $pBnd = [string]$rawPBnd
    if ([Math]::Abs($uMap[$uA] - $pA) -gt 0.0001 -or [Math]::Abs($uMap[$uB] - $pB) -gt 0.0001 -or [Math]::Abs($bDel - $pDel) -gt 0.0001 -or $bBnd -ne $pBnd) {
        throw "BASELINE PIPELINE PARITY MISMATCH: $prof"
    }
$ifngValidationRows += [PSCustomObject]@{
    Profile          = $prof
    StudiesValidated = "$($sList.Count)/$($expectedStudyIds.Count)"
    UnitsValidated   = "$($uList.Count)/$($expectedUnitIds.Count)"
    BaselineDelta    = $bDel
    BaselineBand     = $bBnd
    Status           = "PASSED"
}
}
$summaryResults = @()
$ifngCsvPath = Join-Path $PSScriptRoot "ifng_v121_audit_scenarios.csv"
$csvVerified = $false
if (Test-Path -LiteralPath $ifngCsvPath -PathType Leaf) {
$cRows = @(Import-Csv -LiteralPath $ifngCsvPath)

if ($cRows.Count -eq 0) {
    throw "CSV EMPTY: $ifngCsvPath"
}

# Validate CSV headers.
$propNames = @($cRows[0].PSObject.Properties.Name)

$requiredColumns = @(
    "Profile",
    "PerturbationType",
    "Scenario",
    "UnitAWeight",
    "UnitBWeight",
    "Delta",
    "Band",
    "BaselineBand",
    "Winner",
    "BaselineWinner",
    "Ranking",
    "BaselineRanking",
    "OutcomeTransitionType"
)

foreach ($requiredCol in $requiredColumns) {
    if ($propNames -notcontains $requiredCol) {
        throw "CSV VALIDATION FAILED: missing column '$requiredCol'."
    }
}

# Validate scenario identity and uniqueness.
$scenarioKeys = @(
    foreach ($cr in $cRows) {
        $profile  = ([string]$cr.Profile).Trim()
        $type     = ([string]$cr.PerturbationType).Trim()
        $scenario = ([string]$cr.Scenario).Trim()

        if (
            [string]::IsNullOrWhiteSpace($profile) -or
            [string]::IsNullOrWhiteSpace($type) -or
            [string]::IsNullOrWhiteSpace($scenario)
        ) {
            throw "CSV IDENTITY VALIDATION FAILED: empty identity field."
        }

        "$profile|$type|$scenario"
    }
)

$uniqueScenarioKeys = @($scenarioKeys | Sort-Object -Unique)

if ($cRows.Count -ne 124) {
    throw "CSV ROW COUNT FAILED: expected 124, found $($cRows.Count)."
}

if ($uniqueScenarioKeys.Count -ne $scenarioKeys.Count) {
    throw "CSV IDENTITY VALIDATION FAILED: duplicate composite keys."
}

Write-Host "CSV scenario identity validated: $($scenarioKeys.Count) unique keys." -ForegroundColor Green

# Validate every numerical row.
$aCol = "UnitAWeight"
$bCol = "UnitBWeight"
$dCol = "Delta"

$inv = [System.Globalization.CultureInfo]::InvariantCulture

foreach ($cr in $cRows) {
    $aVal = [double]::Parse(([string]$cr.$aCol).Replace(',', '.'), $inv)
    $bVal = [double]::Parse(([string]$cr.$bCol).Replace(',', '.'), $inv)
    $dVal = [double]::Parse(([string]$cr.$dCol).Replace(',', '.'), $inv)

    if (
        [double]::IsNaN($aVal) -or [double]::IsInfinity($aVal) -or
        [double]::IsNaN($bVal) -or [double]::IsInfinity($bVal) -or
        [double]::IsNaN($dVal) -or [double]::IsInfinity($dVal)
    ) {
        throw "CSV NUMERIC VALIDATION FAILED: non-finite value."
    }

    if (
        $aVal -lt 0.0 -or $aVal -gt 10.0 -or
        $bVal -lt 0.0 -or $bVal -gt 10.0 -or
        $dVal -lt 0.0 -or $dVal -gt 10.0
    ) {
        throw "CSV NUMERIC VALIDATION FAILED: value outside 0-10 range."
    }

    if ([Math]::Abs([Math]::Abs($aVal - $bVal) - $dVal) -gt 0.0002) {
        throw "CSV DELTA MISMATCH: $($cr.Profile) / $($cr.PerturbationType) / $($cr.Scenario)"
    }

    $winner = ([string]$cr.Winner).Trim()
    $baselineWinner = ([string]$cr.BaselineWinner).Trim()
    $transition = ([string]$cr.OutcomeTransitionType).Trim()

    $validWinnerIds = @(
        "EU_IFNG_PATHOGEN_CONTROL",
        "EU_IFNG_IMMUNOPATHOLOGY",
        "TIE"
    )

    $validBaselineWinnerIds = @(
        "EU_IFNG_PATHOGEN_CONTROL",
        "EU_IFNG_IMMUNOPATHOLOGY"
    )

    if ($winner -notin $validWinnerIds) {
        throw "CSV WINNER VALIDATION FAILED: $($cr.Profile) / $($cr.Scenario) / Winner=$winner"
    }

    if ($baselineWinner -notin $validBaselineWinnerIds) {
        throw "CSV BASELINE WINNER VALIDATION FAILED: $($cr.Profile) / $($cr.Scenario) / BaselineWinner=$baselineWinner"
    }

    $expectedTransition = if ($winner -eq "TIE") {
        "TIE_TRANSITION"
    } elseif ($winner -eq $baselineWinner) {
        "PRESERVED"
    } else {
        "WINNER_REVERSAL"
    }
    if ($transition -ne $expectedTransition) {
        throw "CSV TRANSITION MISMATCH: $($cr.Profile) / $($cr.Scenario) / expected=$expectedTransition / found=$transition"
    }
}

# Validate all 12 groups and their exact scenario counts.
$expectedProfs = @(
    "MECHANISM",
    "TRANSLATIONAL",
    "REPLICATION_OR_MEASUREMENT",
    "BALANCED"
)

$expectedCats = @("Axis", "Exponent", "LOSO")

$groupCount = 0

$summaryResults = @()

foreach ($prof in $expectedProfs) {
    foreach ($cat in $expectedCats) {

        $sub = @(
            $cRows | Where-Object {
                [string]$_.Profile -eq $prof -and
                [string]$_.PerturbationType -eq $cat
            }
        )

        $n = $sub.Count

        $expectedN = switch ($cat) {
            "Axis"     { 21 }
            "Exponent" { 6 }
            "LOSO"     { 4 }
            default    { throw "Unknown perturbation type: $cat" }
        }

        if ($n -ne $expectedN) {
            throw "CSV GROUP SIZE MISMATCH: $prof / $cat (found $n, expected $expectedN)."
        }

        $groupCount++

        $catSame = @(
            $sub | Where-Object { $_.Band -eq $_.BaselineBand }
        ).Count

        $winSame = @(
            $sub | Where-Object { $_.Winner -ne "TIE" -and $_.Winner -eq $_.BaselineWinner }
        ).Count

        $rnkSame = @(
            $sub | Where-Object { $_.Ranking -eq $_.BaselineRanking }
        ).Count

        $preserved = @(
            $sub | Where-Object {
                $_.Winner -ne "TIE" -and $_.Winner -eq $_.BaselineWinner
            }
        ).Count

        $revC = @(
            $sub | Where-Object {
                $_.OutcomeTransitionType -eq "WINNER_REVERSAL"
            }
        ).Count

        $tieT = @(
            $sub | Where-Object {
                $_.OutcomeTransitionType -eq "TIE_TRANSITION"
            }
        ).Count

        $preservedLabel = @(
            $sub | Where-Object {
                $_.OutcomeTransitionType -eq "PRESERVED"
            }
        ).Count

        if ($preserved -ne $preservedLabel) {
            throw "CSV PRESERVED COUNT MISMATCH: $prof / $cat / winners=$preserved / labels=$preservedLabel"
        }

        if (($revC + $tieT + $preservedLabel) -ne $n) {
            throw "CSV TRANSITION COUNT MISMATCH: $prof / $cat"
        }

        $summaryResults += [PSCustomObject]@{
            Profile                    = $prof
            PerturbationType           = $cat
            ScenarioCount              = $n
            CategoryStabilityRate      = [Math]::Round($catSame / $n, 4)
            WinnerStabilityRate        = [Math]::Round($winSame / $n, 4)
            RankingStabilityRate       = [Math]::Round($rnkSame / $n, 4)
            WinnerPreservedCount       = $preserved
            WinnerReversalCount        = $revC
            TieTransitionCount         = $tieT
            PreservedOutcomeCount = $preservedLabel
        }
    }
}

if ($groupCount -ne 12) {
    throw "EXPECTED 12 GROUPS, FOUND $groupCount."
}

if (($summaryResults | Measure-Object).Count -ne 12) {
    throw "SUMMARY VALIDATION FAILED: expected 12 summary rows."
}

$csvVerified = $true
}
foreach ($v in @($ifngValidationRows)) {
    Write-Host ("{0} | studies={1} | units={2} | delta={3} | band={4} | {5}" -f `
        $v.Profile, $v.StudiesValidated, $v.UnitsValidated,
        $v.BaselineDelta, $v.BaselineBand, $v.Status)
}

Write-Host "`n========== IFNG 12-GROUP STABILITY SUMMARY (SCENARIO PROPORTIONS) ==========" -ForegroundColor Cyan

@($summaryResults) |
    Select-Object Profile, PerturbationType,
        @{N='N';E={$_.ScenarioCount}},
        @{N='CatRate';E={$_.CategoryStabilityRate}},
        @{N='WinRate';E={$_.WinnerStabilityRate}},
        @{N='RnkRate';E={$_.RankingStabilityRate}},
        @{N='WinPres';E={$_.WinnerPreservedCount}},
        @{N='Rev';E={$_.WinnerReversalCount}},
        @{N='TieTr';E={$_.TieTransitionCount}},
        @{N='Preserved';E={$_.PreservedOutcomeCount}} |
    Format-Table -AutoSize

if ($csvVerified -ne $true) {
    throw "CSV VALIDATION FAILED: success flag was not set."
}

Write-Host ("CSV verified (124 unique scenarios, numerical validation, 12 exact-size groups): {0}" -f $ifngCsvPath) -ForegroundColor Green


