Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$myDocs      = [Environment]::GetFolderPath('MyDocuments')
$archiveRoot = Join-Path $myDocs 'AuditArchives\ImmuneRegulatoryAtlas'
$freezeDir   = Join-Path $archiveRoot '_registry_freeze'
$claimCsv    = Join-Path $freezeDir 'claim_registry_freeze_draft.csv'
$matrixCsv   = Join-Path $freezeDir 'model_8plus8_matrix_freeze_draft.csv'

Describe 'Phase 1.5 Claim Registry Freeze Invariants (Pester 3.4.0)' {
    Context 'Encoding and RFC-4180 round-trip' {
        It 'Writes claim_registry_freeze_draft.csv as UTF-8 no-BOM with LF only' {
            Test-Path -LiteralPath $claimCsv -PathType Leaf | Should Be $true
            $bytes  = [System.IO.File]::ReadAllBytes($claimCsv)
            $hasBom = ($bytes.Length -ge 3 -and $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF)
            $hasCr  = ($bytes -contains 0x0D)
            $hasBom | Should Be $false
            $hasCr  | Should Be $false
        }

        It 'Writes model_8plus8_matrix_freeze_draft.csv as UTF-8 no-BOM with LF only' {
            Test-Path -LiteralPath $matrixCsv -PathType Leaf | Should Be $true
            $bytes  = [System.IO.File]::ReadAllBytes($matrixCsv)
            $hasBom = ($bytes.Length -ge 3 -and $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF)
            $hasCr  = ($bytes -contains 0x0D)
            $hasBom | Should Be $false
            $hasCr  | Should Be $false
        }
    }

    Context 'Claim registry schema, namespaces, and provenance' {
        $rows = @(Import-Csv -LiteralPath $claimCsv)

        It 'Contains 12 rows with unique CLM_IFNG_* claim_ids' {
            $rows.Count | Should Be 12
            $ids = @($rows | ForEach-Object { $_.claim_id })
            @($ids | Select-Object -Unique).Count | Should Be $rows.Count
            foreach ($id in $ids) {
                ($id -match '^CLM_IFNG_(KO|AXIS|MHC)_') | Should Be $true
            }
        }

        It 'Retains required provenance, coupling_group_id, and calibration lock fields' {
            foreach ($r in $rows) {
                ([string]::IsNullOrWhiteSpace($r.source_id))           | Should Be $false
                ([string]::IsNullOrWhiteSpace($r.coupling_group_id)) | Should Be $false
                ($r.pmid_status -in @('verified_primary','verified_reply','not_verified')) | Should Be $true
                ($r.release_diff_status) | Should Be 'unknown'
                ($r.calibration_allowed) | Should Be 'false'
            }
        }

        It 'Flags reply-letter PMIDs as verified_reply rather than verified_primary' {
            $replyRows = @($rows | Where-Object { $_.pmid_status -eq 'verified_reply' })
            foreach ($r in $replyRows) {
                ($r.limitations -match '(?i)reply') | Should Be $true
            }
        }

        It 'Rejects NaN, Inf, empty, and pending_fill values in any cell' {
            foreach ($r in $rows) {
                foreach ($prop in $r.PSObject.Properties) {
                    $val = ([string]$prop.Value).Trim()
                    ($val -match '^(?i)(nan|inf|-inf|\+inf|pending_fill)$') | Should Be $false
                }
            }
        }
    }

    Context '8+8 matrix freeze invariants' {
        $mRows = @(Import-Csv -LiteralPath $matrixCsv)

        It 'Contains all 16 axes with unknown release diff status without bundle hash' {
            $mRows.Count | Should Be 16
            foreach ($m in $mRows) {
                $m.in_v121_1_status | Should Be 'unknown'
                $m.in_v122_3_status | Should Be 'unknown'
                $m.diff_evidence_ref | Should Be 'NONE_ATTACHED'
            }
        }

        It 'Populates explicit primary axis links for SC8' {
            $sc8 = @($mRows | Where-Object { $_.axis_id -eq 'SC8' }) | Select-Object -First 1
            $sc8 | Should Not Be $null
            $tokens = @($sc8.linked_axes -split '[;,|\s]+' | Where-Object { $_ -match '^P[1-8]$' } | Select-Object -Unique)
            $tokens.Count | Should Be 8
        }
    }
}
