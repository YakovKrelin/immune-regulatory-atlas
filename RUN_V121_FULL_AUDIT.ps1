param([string]$ProjectRoot = "")
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
if ([string]::IsNullOrWhiteSpace($ProjectRoot)) {
    if (-not [string]::IsNullOrWhiteSpace($PSScriptRoot)) { $ProjectRoot = $PSScriptRoot }
    elseif (-not [string]::IsNullOrWhiteSpace($MyInvocation.MyCommand.Path)) { $ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path }
    else { $ProjectRoot = (Get-Location).Path }
}
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$outDir = Join-Path $ProjectRoot ("AUDIT_RUN_" + $stamp)
New-Item -ItemType Directory -Path $outDir -Force | Out-Null
$target = Join-Path $ProjectRoot "v121_unified_profiles_comparison.ps1"
$stdoutLog = Join-Path $outDir "execution_stdout.txt"
$stderrLog = Join-Path $outDir "execution_stderr.txt"
$reportCsv = Join-Path $outDir "FULL_AUDIT_REPORT.csv"
$rows = [System.Collections.Generic.List[object]]::new()
$exists = Test-Path -LiteralPath $target -PathType Leaf
$rows.Add([PSCustomObject]@{ Check = "TargetExists"; Status = $(if ($exists) { "PASS" } else { "FAIL" }); Detail = $target })
if (-not $exists) { throw "Missing target script: $target" }
$tokens = $null; $errors = $null
[System.Management.Automation.Language.Parser]::ParseFile($target, [ref]$tokens, [ref]$errors) | Out-Null
$parseOk = (@($errors).Count -eq 0)
$rows.Add([PSCustomObject]@{ Check = "ParserCheck"; Status = $(if ($parseOk) { "PASS" } else { "FAIL" }); Detail = "Errors=" + @($errors).Count })
if (-not $parseOk) { throw "Parser failed on $target" }
$proc = Start-Process -FilePath "powershell.exe" -ArgumentList ("-NoProfile -ExecutionPolicy Bypass -File `"" + $target + "`"") -WorkingDirectory $ProjectRoot -RedirectStandardOutput $stdoutLog -RedirectStandardError $stderrLog -Wait -PassThru -NoNewWindow
$execOk = ($proc.ExitCode -eq 0)
$rows.Add([PSCustomObject]@{ Check = "ScriptExecution"; Status = $(if ($execOk) { "PASS" } else { "FAIL" }); Detail = "ExitCode=" + $proc.ExitCode })
$csvPath = Join-Path $ProjectRoot "ifng_v121_audit_scenarios.csv"
$csvCount = if (Test-Path -LiteralPath $csvPath -PathType Leaf) { @(Import-Csv -LiteralPath $csvPath).Count } else { 0 }
$rows.Add([PSCustomObject]@{ Check = "AuditCsvRows"; Status = $(if ($csvCount -eq 124) { "PASS" } else { "FAIL" }); Detail = "Rows=" + $csvCount })
$rows | Export-Csv -LiteralPath $reportCsv -NoTypeInformation -Encoding UTF8
Write-Output ("OUT_DIR=" + $outDir)
Write-Output ("EXIT_CODE=" + $proc.ExitCode)
$rows | Format-Table -AutoSize
if (Test-Path -LiteralPath $stderrLog) { $e = Get-Content -LiteralPath $stderrLog; if ($e.Count -gt 0) { Write-Output "--- STDERR TAIL ---"; $e | Select-Object -Last 30 } }
if (Test-Path -LiteralPath $stdoutLog) { $o = Get-Content -LiteralPath $stdoutLog; if ($o.Count -gt 0) { Write-Output "--- STDOUT TAIL ---"; $o | Select-Object -Last 20 } }
if (-not $execOk) { exit $proc.ExitCode }

