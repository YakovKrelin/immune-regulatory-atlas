Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

Set-Location -LiteralPath "C:\Users\Yakov Krelin\Documents\Immune Regulatory Atlas"
$py = if (Test-Path -LiteralPath ".\.venv\Scripts\python.exe") { ".\.venv\Scripts\python.exe" } else { (Get-Command python).Source }

try {
    if (Test-Path -LiteralPath ".\.coverage") {
        Remove-Item -LiteralPath ".\.coverage" -Force
    }
    if (Test-Path -LiteralPath ".\.trace_out") {
        Remove-Item -LiteralPath ".\.trace_out" -Recurse -Force
    }

    & $py -m coverage run --branch --source=hypothesis_engine_v0_1 -m pytest -q
    & $py -m coverage report -m --fail-under=100
} finally {
    if (Test-Path -LiteralPath ".\.coverage") {
        Remove-Item -LiteralPath ".\.coverage" -Force
    }
    if (Test-Path -LiteralPath ".\.trace_out") {
        Remove-Item -LiteralPath ".\.trace_out" -Recurse -Force
    }
}
