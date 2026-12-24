Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$myDocs        = [Environment]::GetFolderPath('MyDocuments')
$freezeDir     = Join-Path $myDocs 'AuditArchives\ImmuneRegulatoryAtlas\_registry_freeze'
$reconciledCsv = Join-Path $freezeDir 'ifng_pilot_30_60_claims.reconciled.csv'
$blindCsv      = Join-Path $freezeDir 'ifng_pilot_30_60_claims.scored_blind.csv'
$sumPath       = Join-Path $freezeDir 'SHA256SUMS_reconciled.txt'

Describe 'Reconciled Pilot Registry Invariants (Pester 3.4.0)' {
    Context 'Encoding, checksum, and row integrity' {
        It 'Writes ifng_pilot_30_60_claims.reconciled.csv as UTF-8 no-BOM with LF only' {
            Test-Path -LiteralPath $reconciledCsv -PathType Leaf | Should Be $true
            $bytes  = [System.IO.File]::ReadAllBytes($reconciledCsv)
            $hasBom = ($bytes.Length -ge 3 -and $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF)
            $hasCr  = ($bytes -contains 0x0D)
            $hasBom | Should Be $false
            $hasCr  | Should Be $false
        }

        It 'Matches SHA256SUMS_reconciled.txt when manifest is present' {
            if (Test-Path -LiteralPath $sumPath -PathType Leaf) {
                $firstLine    = (Get-Content -LiteralPath $sumPath | Select-Object -First 1).Trim()
                $expectedHash = ($firstLine -split '\s+')[0].ToLowerInvariant()
                $actualHash   = (Get-FileHash -LiteralPath $reconciledCsv -Algorithm SHA256).Hash.ToLowerInvariant()
                $actualHash | Should Be $expectedHash
            }
        }

        It 'Contains 30-60 rows with unique non-empty claim_id values' {
            $rows = @(Import-Csv -LiteralPath $reconciledCsv)
            ($rows.Count -ge 30 -and $rows.Count -le 60) | Should Be $true
            $ids = @($rows | ForEach-Object { ([string]$_.claim_id).Trim() })
            (@($ids | Where-Object { [string]::IsNullOrWhiteSpace($_) }).Count) | Should Be 0
            (@($ids | Select-Object -Unique).Count) | Should Be $rows.Count
        }
    }

    Context 'Arbiter reconciliation and vocabulary invariants' {
        $rows = @(Import-Csv -LiteralPath $reconciledCsv)
        $allowedLabels = @('supported','conditionally_supported','contradicted','inconclusive')

        It 'Matches validation_status to arbiter_label whenever arbiter_label is populated' {
            foreach ($r in $rows) {
                $arb = ([string]$r.arbiter_label).Trim().ToLowerInvariant()
                $val = ([string]$r.validation_status).Trim().ToLowerInvariant()
                if (-not [string]::IsNullOrWhiteSpace($arb)) {
                    ($allowedLabels -contains $arb) | Should Be $true
                    $val | Should Be $arb
                }
            }
        }

        It 'Rejects NaN, Inf, and pending_fill values in any cell' {
            foreach ($r in $rows) {
                foreach ($prop in $r.PSObject.Properties) {
                    $s = ([string]$prop.Value).Trim()
                    ($s -match '^(?i)(nan|inf|-inf|\+inf|pending_fill)$') | Should Be $false
                }
            }
        }

        It 'Preserves row parity with scored_blind.csv and un-arbitrated rows' {
            if (Test-Path -LiteralPath $blindCsv -PathType Leaf) {
                $blindRows = @(Import-Csv -LiteralPath $blindCsv)
                $rows.Count | Should Be $blindRows.Count

                $blindById = @{}
                foreach ($br in $blindRows) {
                    $blindById[([string]$br.claim_id).Trim()] = $br
                }

                foreach ($r in $rows) {
                    $cid = ([string]$r.claim_id).Trim()
                    $blindById.ContainsKey($cid) | Should Be $true
                    $br  = $blindById[$cid]
                    $arb = ([string]$r.arbiter_label).Trim().ToLowerInvariant()
                    $val = ([string]$r.validation_status).Trim().ToLowerInvariant()
                    if ([string]::IsNullOrWhiteSpace($arb)) {
                        $val | Should Be (([string]$br.validation_status).Trim().ToLowerInvariant())
                    }
                }
            }
        }
    }

    Context 'Gate locks' {
        $rows = @(Import-Csv -LiteralPath $reconciledCsv)

        It 'Locks calibration_allowed to false across all reconciled rows' {
            foreach ($r in $rows) {
                ([string]$r.calibration_allowed).Trim().ToLowerInvariant() | Should Be 'false'
            }
        }

        It 'Keeps release_diff_status unknown when diff_evidence_ref is NONE_ATTACHED' {
            foreach ($r in $rows) {
                $ref = ([string]$r.diff_evidence_ref).Trim()
                $st  = ([string]$r.release_diff_status).Trim()
                if ([string]::IsNullOrWhiteSpace($ref) -or $ref -eq 'NONE_ATTACHED') {
                    $st | Should Be 'unknown'
                }
            }
        }
    }
}
