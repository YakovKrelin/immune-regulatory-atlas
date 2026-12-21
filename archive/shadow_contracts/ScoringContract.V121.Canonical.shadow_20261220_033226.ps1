Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Get-CanonicalScoringContractId { "V121_CANONICAL_NORMALIZED_MAX_V1" }

function Get-ScoreWithCustomExponentsV121 {
    param(
        [object[]]$StudyAssessments,
        [object[]]$EvidenceUnits,
        [hashtable]$Exponents
    )
    $a = [double]$Exponents.a; $b = [double]$Exponents.b; $c = [double]$Exponents.c
    $scored = @(
        foreach ($st in @($StudyAssessments)) {
            $cVal = [double]$st.axes.C; $rVal = [double]$st.axes.R; $mVal = [double]$st.axes.M
            $w = if ($cVal -le 0 -or $rVal -le 0 -or $mVal -le 0) {
                0.0
            } else {
                [Math]::Round(10.0 * ([Math]::Pow($cVal / 4.0, $a)) * ([Math]::Pow($rVal / 4.0, $b)) * ([Math]::Pow($mVal / 4.0, $c)), 4)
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
        if ([string]::IsNullOrWhiteSpace($uid)) { throw "MISSING EVIDENCE UNIT ID" }
        if ($unitMap.ContainsKey($uid)) { throw "DUPLICATE UNIT IN SCORE MAP: $uid" }
        $members = @($scored | Where-Object { $_.evidence_unit_id -eq $uid })
        $unitMap[$uid] = if ($members.Count -gt 0) {
            [Math]::Round((($members | ForEach-Object { [double]$_.weight_w_0_10 } | Measure-Object -Maximum).Maximum), 4)
        } else { 0.0 }
    }
    return $unitMap
}
