# Generate and verify a deterministic SHA-256 manifest for a directory (e.g., blinded_pilot).
function New-Sha256Manifest {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string]$TargetDir,

        [string]$ManifestPath
    )

    $resolvedDir = (Resolve-Path -LiteralPath $TargetDir).Path
    if ([string]::IsNullOrWhiteSpace($ManifestPath)) {
        $ManifestPath = Join-Path (Split-Path -Parent $resolvedDir) 'blinded_pilot.sha256.json'
    }

    $files = Get-ChildItem -LiteralPath $resolvedDir -File | Sort-Object Name
    $entries = foreach ($f in $files) {
        $hash = (Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        [PSCustomObject]@{
            file      = $f.Name
            sha256    = $hash
            bytes     = [int64]$f.Length
            last_write_utc = $f.LastWriteTimeUtc.ToString('o')
        }
    }

    $payload = [PSCustomObject]@{
        generated_utc = [DateTime]::UtcNow.ToString('o')
        target_dir    = Split-Path -Leaf $resolvedDir
        file_count    = @($entries).Count
        files         = @($entries)
    }

    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    $json = ($payload | ConvertTo-Json -Depth 5) -replace "`r`n", "`n"
    [System.IO.File]::WriteAllText($ManifestPath, $json + "`n", $utf8NoBom)

    [PSCustomObject]@{
        ManifestPath = $ManifestPath
        FileCount    = @($entries).Count
    }
}

function Test-Sha256Manifest {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string]$TargetDir,

        [Parameter(Mandatory)]
        [string]$ManifestPath
    )

    $resolvedDir = (Resolve-Path -LiteralPath $TargetDir).Path
    $manifest = Get-Content -LiteralPath $ManifestPath -Raw | ConvertFrom-Json
    $mismatches = New-Object System.Collections.Generic.List[string]

    foreach ($entry in $manifest.files) {
        $candidate = Join-Path $resolvedDir $entry.file
        if (-not (Test-Path -LiteralPath $candidate)) {
            $mismatches.Add("MissingFile: $($entry.file)")
            continue
        }

        $actualHash = (Get-FileHash -LiteralPath $candidate -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($actualHash -ne $entry.sha256.ToLowerInvariant()) {
            $mismatches.Add("HashMismatch: $($entry.file)")
        }
    }

    [PSCustomObject]@{
        ManifestOk = ($mismatches.Count -eq 0)
        Checked    = @($manifest.files).Count
        Mismatches = @($mismatches)
    }
}
