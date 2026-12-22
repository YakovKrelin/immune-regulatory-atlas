function New-BlindedRatingSheet {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string]$InputCsvPath,

        [Parameter(Mandatory)]
        [string]$OutputDir,

        [int]$Seed = 42,

        [int]$SeedA,

        [int]$SeedB,

        [switch]$WriteManifest,

        [string]$ManifestPath
    )

    if (-not $PSBoundParameters.ContainsKey('SeedA')) {
        $SeedA = $Seed
    }
    if (-not $PSBoundParameters.ContainsKey('SeedB')) {
        $SeedB = $Seed + 10007
    }

    $rows = @(Import-Csv -LiteralPath $InputCsvPath)
    if ($rows.Count -eq 0) {
        throw "Input CSV contains 0 rows: $InputCsvPath"
    }

    if (-not (Test-Path -LiteralPath $OutputDir)) {
        New-Item -ItemType Directory -Path $OutputDir -Force | Out-Null
    }

    $buildBlindedRows = {
        param([object[]]$SourceRows, [int]$RngSeed, [string]$Prefix)

        $rng = New-Object System.Random($RngSeed)
        $shuffled = $SourceRows | Sort-Object { $rng.Next() }

        for ($i = 0; $i -lt $shuffled.Count; $i++) {
            $r = $shuffled[$i]
            [PSCustomObject]@{
                blind_id          = ('{0}_{1:D3}' -f $Prefix, ($i + 1))
                claim_id          = $r.claim_id
                problem_id        = $r.problem_id
                exposure          = $r.exposure
                readout           = $r.readout
                direction         = $r.direction
                context_species   = $r.context_species
                context_tissue    = $r.context_tissue
                context_cell_type = $r.context_cell_type
                context_condition = $r.context_condition
                evidence_cutoff   = $r.evidence_cutoff
                source_ref        = $r.source_ref
                rating_label      = ''
                rater_notes       = ''
            }
        }
    }

    $blindedA = @(& $buildBlindedRows $rows $SeedA 'RA')
    $blindedB = @(& $buildBlindedRows $rows $SeedB 'RB')

    $mapBByClaim = @{}
    foreach ($rb in $blindedB) {
        $mapBByClaim[[string]$rb.claim_id] = $rb.blind_id
    }

    $keyRows = foreach ($ra in $blindedA) {
        $cid = [string]$ra.claim_id
        [PSCustomObject]@{
            claim_id      = $cid
            problem_id    = $ra.problem_id
            rater_a_blind = $ra.blind_id
            rater_b_blind = $mapBByClaim[$cid]
        }
    }

    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    $writeCsvLf = {
        param([object[]]$Data, [string]$Path)
        $csvText = ($Data | ConvertTo-Csv -NoTypeInformation) -join "`n"
        [System.IO.File]::WriteAllText($Path, $csvText + "`n", $utf8NoBom)
    }

    $raterAPath = Join-Path $OutputDir 'blinded_rater_a.csv'
    $raterBPath = Join-Path $OutputDir 'blinded_rater_b.csv'
    $keyPath    = Join-Path $OutputDir 'blinded_key_adjudicator_only.csv'

    & $writeCsvLf $blindedA $raterAPath
    & $writeCsvLf $blindedB $raterBPath
    & $writeCsvLf $keyRows $keyPath

    $manifestResult = $null
    if ($WriteManifest) {
        if (-not (Get-Command -Name New-Sha256Manifest -ErrorAction SilentlyContinue)) {
            throw "WriteManifest requested, but New-Sha256Manifest is not loaded. Dot-source New-ManifestAndVerify.ps1 first."
        }
        $resolvedManifest = if ([string]::IsNullOrWhiteSpace($ManifestPath)) {
            (Resolve-Path -LiteralPath $OutputDir).Path + '.sha256.json'
        }
        else {
            $ManifestPath
        }
        $manifestResult = New-Sha256Manifest -TargetDir $OutputDir -ManifestPath $resolvedManifest
    }

    [PSCustomObject]@{
        RowsCount    = $rows.Count
        RaterAPath   = $raterAPath
        RaterBPath   = $raterBPath
        KeyPath      = $keyPath
        SeedA        = $SeedA
        SeedB        = $SeedB
        ManifestPath = if ($manifestResult) { $manifestResult.ManifestPath } else { $null }
    }
}
