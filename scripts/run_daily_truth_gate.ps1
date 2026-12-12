Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoDir = "C:\Users\Yakov Krelin\Documents\Immune Regulatory Atlas"
$venvPython = Join-Path $repoDir ".venv\Scripts\python.exe"
$testFile = Join-Path $repoDir "tests\test_bio_regression_and_replay.py"
$reportDir = Join-Path $repoDir "reports\daily_truth_gate"
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)

Set-Location -LiteralPath $repoDir
New-Item -ItemType Directory -Path $reportDir -Force | Out-Null

$pyExe = if (Test-Path -LiteralPath $venvPython -PathType Leaf) {
    $venvPython
} else {
    (Get-Command python -ErrorAction Stop).Source
}

$runStartedUtc = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
$stamp = (Get-Date).ToUniversalTime().ToString("yyyyMMdd_HHmmss")
$junitXmlPath = Join-Path $reportDir "junit_$stamp.xml"
$summaryJsonPath = Join-Path $reportDir "truth_gate_report_$stamp.json"
$latestJsonPath = Join-Path $reportDir "latest_truth_gate_report.json"

$env:PYTHONPATH = "$repoDir\src;$repoDir"

$pytestArgs = @(
    "-m", "pytest",
    $testFile,
    "-v",
    "--junitxml=$junitXmlPath"
)

$sw = [System.Diagnostics.Stopwatch]::StartNew()
$pytestOutput = & $pyExe @pytestArgs 2>&1
$pytestExitCode = $LASTEXITCODE
$sw.Stop()

$rulesDir = Join-Path $repoDir "rules"
$rulesHash = "not_found"
if (Test-Path -LiteralPath $rulesDir -PathType Container) {
    $ruleFiles = Get-ChildItem -LiteralPath $rulesDir -Recurse -File | Sort-Object FullName
    $sha256 = [System.Security.Cryptography.SHA256]::Create()
    $combinedBuilder = New-Object System.Text.StringBuilder
    foreach ($f in $ruleFiles) {
        $fileHash = (Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        $relPath = $f.FullName.Substring($repoDir.Length).TrimStart('\').Replace('\', '/')
        [void]$combinedBuilder.AppendLine("${relPath}:${fileHash}")
    }
    $bytes = $utf8NoBom.GetBytes($combinedBuilder.ToString())
    $rulesHash = ([System.BitConverter]::ToString($sha256.ComputeHash($bytes))).Replace("-", "").ToLowerInvariant()
    $sha256.Dispose()
}

$totalTests = 0
$failures = 0
$errors = 0
$skipped = 0
$caseResults = @()

if (Test-Path -LiteralPath $junitXmlPath -PathType Leaf) {
    [xml]$xml = Get-Content -LiteralPath $junitXmlPath -Raw
    foreach ($s in $xml.SelectNodes("//testsuite")) {
        $totalTests += [int]$s.tests
        $failures += [int]$s.failures
        $errors += [int]$s.errors
        $skipped += [int]$s.skipped
    }
    foreach ($c in $xml.SelectNodes("//testcase")) {
        $failedNode = $c.SelectSingleNode("failure")
        $errorNode = $c.SelectSingleNode("error")
        $status = if ($null -ne $failedNode -or $null -ne $errorNode) { "FAILED" } else { "PASSED" }
        $caseResults += [ordered]@{
            name      = [string]$c.name
            classname = [string]$c.classname
            time_sec  = [double]$c.time
            status    = $status
        }
    }
}

$passedTests = $totalTests - $failures - $errors - $skipped
$replayReproducibilityRate = if ($totalTests -gt 0 -and $failures -eq 0 -and $errors -eq 0) { 1.0 } else { 0.0 }
$gatePassed = ($pytestExitCode -eq 0 -and $failures -eq 0 -and $errors -eq 0 -and $totalTests -gt 0)

$report = [ordered]@{
    gate_name                = "immune_regulatory_atlas_daily_truth_gate"
    run_started_utc          = $runStartedUtc
    run_finished_utc         = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    duration_seconds         = [Math]::Round($sw.Elapsed.TotalSeconds, 3)
    gate_status              = if ($gatePassed) { "PASS" } else { "FAIL" }
    rules_bundle_tree_sha256 = $rulesHash
    metrics                  = [ordered]@{
        total_cases                 = $totalTests
        passed_cases                = $passedTests
        failed_cases                = $failures
        error_cases                 = $errors
        skipped_cases               = $skipped
        replay_reproducibility_rate = $replayReproducibilityRate
        max_allowed_unsupported     = 0
    }
    artifacts                = [ordered]@{
        junit_xml    = $junitXmlPath
        summary_json = $summaryJsonPath
    }
    cases                    = $caseResults
}

$jsonText = $report | ConvertTo-Json -Depth 6
[System.IO.File]::WriteAllText($summaryJsonPath, $jsonText, $utf8NoBom)
[System.IO.File]::WriteAllText($latestJsonPath, $jsonText, $utf8NoBom)

if (-not $gatePassed) {
    throw "Daily Truth Gate FAILED (exit code $pytestExitCode, failures=$failures, errors=$errors)."
}