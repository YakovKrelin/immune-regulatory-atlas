Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$myDocs    = [Environment]::GetFolderPath('MyDocuments')
$freezeDir = Join-Path $myDocs 'AuditArchives\ImmuneRegulatoryAtlas\_registry_freeze'
$pilotCsv  = Join-Path $freezeDir 'ifng_pilot_30_60_claims.template.csv'

Describe '30-60 Claim Exploratory Pilot Scoring Invariants (Pester 3.4.0)' {
    Context 'File encoding, bounds, and ID uniqueness' {
        It 'Exists as UTF-8 no-BOM with LF only and 30-60 rows' {
            Test-Path -LiteralPath $pilotCsv -PathType Leaf | Should Be $true
            $bytes  = [System.IO.File]::ReadAllBytes($pilotCsv)
            $hasBom = ($bytes.Length -ge 3 -and $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF)
            $hasCr  = ($bytes -contains 0x0D)
            $hasBom | Should Be $false
            $hasCr  | Should Be $false

            $rows = @(Import-Csv -LiteralPath $pilotCsv)
            ($rows.Count -ge 30 -and $rows.Count -le 60) | Should Be $true

            $ids = @($rows | ForEach-Object { ([string]$_.claim_id).Trim() })
            (@($ids | Where-Object { [string]::IsNullOrWhiteSpace($_) }).Count) | Should Be 0
            (@($ids | Select-Object -Unique).Count) | Should Be $rows.Count
        }
    }

    Context 'P1-P8 and SC1-SC8 stratification' {
        $rows = @(Import-Csv -LiteralPath $pilotCsv)

        It 'Covers all primary axes P1 through P8' {
            $presentPrimary = @(
                $rows | ForEach-Object { ([string]$_.primary_axis).Trim() } |
                Where-Object { $_ -match '^P[1-8]$' } |
                Select-Object -Unique
            )
            foreach ($p in 1..8) {
                $target = "P$p"
                ($presentPrimary -contains $target) | Should Be $true
            }
        }

        It 'Includes explicit cross-axis conflict rows for SC1 through SC8' {
            $conflicts = @($rows | ForEach-Object { ([string]$_.secondary_axis_conflict).Trim() })
            foreach ($s in 1..8) {
                $pattern = "\bSC${s}\b"
                $matched = @($conflicts | Where-Object { $_ -match $pattern })
                ($matched.Count -ge 1) | Should Be $true
            }
        }
    }

    Context 'Coupling group consistency and provenance' {
        $rows = @(Import-Csv -LiteralPath $pilotCsv)

        It 'Assigns non-empty coupling_group_id and valid pmid_status to every row' {
            foreach ($r in $rows) {
                ([string]::IsNullOrWhiteSpace($r.coupling_group_id)) | Should Be $false
                ($r.pmid_status -in @('verified_primary','verified_reply','not_verified')) | Should Be $true
                if ($r.pmid_status -eq 'verified_reply') {
                    ($r.limitations -match '(?i)reply') | Should Be $true
                }
            }
        }

        It 'Keeps coupling_group_id clusters free of forbidden placeholders' {
            $groups = $rows | Group-Object -Property coupling_group_id
            foreach ($g in $groups) {
                ([string]::IsNullOrWhiteSpace($g.Name)) | Should Be $false
                foreach ($r in $g.Group) {
                    foreach ($prop in $r.PSObject.Properties) {
                        $val = ([string]$prop.Value).Trim()
                        ($val -match '^(?i)(nan|inf|-inf|\+inf|pending_fill)$') | Should Be $false
                    }
                }
            }
        }
    }

    Context 'Audit and calibration gate locks' {
        $rows = @(Import-Csv -LiteralPath $pilotCsv)

        It 'Keeps release_diff_status unknown without an attached bundle diff reference' {
            foreach ($r in $rows) {
                $diffRef = ([string]$r.diff_evidence_ref).Trim()
                $status  = ([string]$r.release_diff_status).Trim()
                if ([string]::IsNullOrWhiteSpace($diffRef) -or $diffRef -eq 'NONE_ATTACHED') {
                    $status | Should Be 'unknown'
                }
                else {
                    ($status -in @('present','absent','unknown')) | Should Be $true
                }
            }
        }

        It 'Locks calibration_allowed to false for all pilot rows' {
            foreach ($r in $rows) {
                ([string]$r.calibration_allowed).Trim().ToLowerInvariant() | Should Be 'false'
            }
        }
    }
}
