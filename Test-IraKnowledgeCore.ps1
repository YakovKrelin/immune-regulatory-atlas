$ErrorActionPreference = 'Stop'
$root = (Get-Location).Path
$html = Join-Path $root 'immune_regulatory_atlas_v135_prototype.html'
$merged = Join-Path $root 'evidence_audit_merged.json'
$xref = Join-Path $root 'crossref_doi_audit.json'
$outFile = Join-Path $root 'ira_8plus8_audit_report.json'
$jsFile = Join-Path $root 'ira_audit_core.js'
if (-not (Test-Path -LiteralPath $jsFile)) { throw 'Missing ira_audit_core.js' }
$raw = & node $jsFile $html $merged $xref
if ($LASTEXITCODE -ne 0) { throw "Node audit failed: $raw" }
$rep = $raw | ConvertFrom-Json
$rep | ConvertTo-Json -Depth 6 | Out-File -LiteralPath $outFile -Encoding utf8
$rep.summaryRows | Format-Table -AutoSize
if ($rep.findingsCount -gt 0) { $rep.findings | ForEach-Object { Write-Warning $_ }; exit 1 }
Write-Host 'ALL 8+8 CHECKS PASSED (0 findings).' -ForegroundColor Green
