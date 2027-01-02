[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$VectorsPath,
    [Parameter(Mandatory)][string[]]$ScriptPath,
    [switch]$RequireSingleBody
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$script:FirstErrDetail = $null

$ContractFunctions = @(
    'Get-ScoreWithCustomExponentsV121', 'Get-QuestionProfileWeightsV121', 'Get-RoundedWeightV121',
    'Get-UnitWeightV121', 'Get-SideWeightV121', 'Get-SideWeightClassificationV121')

function Get-RequiredContractFunctions([string]$FnName) {
    switch ($FnName) {
        'score'               { return @('Get-ScoreWithCustomExponentsV121') }
        'score_for_profile'   { return @('Get-ScoreWithCustomExponentsV121', 'Get-QuestionProfileWeightsV121') }
        'round4'              { return @('Get-RoundedWeightV121') }
        'unit_weight'         { return @('Get-UnitWeightV121') }
        'unit_sum_diagnostic' { return $null }
        'side_weight'         { return @('Get-SideWeightV121') }
        'classify'            { return @('Get-SideWeightClassificationV121') }
        'chain'               { return @('Get-SideWeightV121', 'Get-SideWeightClassificationV121') }
        default               { return $null }
    }
}

function Read-VectorsDocument([string]$Path) {
    $raw = Get-Content -Raw -Encoding UTF8 -LiteralPath $Path
    Add-Type -AssemblyName System.Web.Extensions -ErrorAction Stop
    $ser = New-Object System.Web.Script.Serialization.JavaScriptSerializer
    $ser.MaxJsonLength = [int]::MaxValue
    return $ser.DeserializeObject($raw)
}

function Test-HasKey($Obj, [string]$Key) {
    if ($null -eq $Obj) { return $false }
    if ($Obj -is [System.Collections.IDictionary]) {
        foreach ($k in $Obj.Keys) {
            if ([string]$k -ceq $Key) { return $true }
        }
        return $false
    }
    if ($Obj -is [ValueType] -or $Obj -is [string]) { return $false }
    $prop = $Obj.PSObject.Properties[$Key]
    return ($null -ne $prop)
}

function Get-Val($Obj, [string]$Key) {
    if ($null -eq $Obj) { return $null }
    if ($Obj -is [System.Collections.IDictionary]) {
        foreach ($k in $Obj.Keys) {
            if ([string]$k -ceq $Key) { return $Obj[$k] }
        }
        return $null
    }
    if ($Obj -is [ValueType] -or $Obj -is [string]) { return $null }
    $prop = $Obj.PSObject.Properties[$Key]
    if ($null -ne $prop) { return $prop.Value }
    return $null
}

function ConvertFrom-VectorValue($v) {
    if ($null -ne $v -and (Test-HasKey $v 'special')) {
        if ((Get-Val $v 'special') -eq 'NaN') { return [double]::NaN }
    }
    return $v
}

function Get-SiteInfo([string]$Path) {
    $tokens = $null; $errors = $null
    $ast = [System.Management.Automation.Language.Parser]::ParseFile($Path, [ref]$tokens, [ref]$errors)
    if ($errors -and $errors.Count -gt 0) { throw "Parse error in ${Path}: $($errors[0].Message)" }
    $found = $ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] }, $true)
    $defs = @{}
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try {
        foreach ($f in $found) {
            if ($ContractFunctions -contains $f.Name) {
                $s = $f.Extent.StartOffset; $e = $f.Extent.EndOffset
                $text = ($tokens | Where-Object {
                        $_.Kind -ne 'Comment' -and $_.Kind -ne 'NewLine' -and
                        $_.Extent.StartOffset -ge $s -and $_.Extent.EndOffset -le $e
                    } | ForEach-Object { $_.Text }) -join ' '
                $hash = [BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($text))) -replace '-', ''
                $defs[$f.Name] = [pscustomobject]@{ Source = $f.Extent.Text; Hash = $hash }
            }
        }
    }
    finally { $sha.Dispose() }
    [pscustomobject]@{ Path = $Path; Defs = $defs }
}

function Test-SiteVectors($Site, $Groups) {
    $failures = New-Object System.Collections.ArrayList
    $counts = @{ Run = 0; Passed = 0; Skipped = 0 }
    & {
        foreach ($name in $Site.Defs.Keys) { . ([scriptblock]::Create($Site.Defs[$name].Source)) }

        foreach ($g in $Groups) {
            foreach ($v in $g.vectors) {
                $fn = Get-Val $v 'fn'
                $fnKey = [string]$fn
                $req = Get-RequiredContractFunctions -FnName $fnKey
                if ($null -eq $req -or $fnKey -eq 'unit_sum_diagnostic') { continue }
                $needs = @($req)
                $missing = @($needs | Where-Object { -not $Site.Defs.ContainsKey($_) })
                if ($missing.Count -gt 0) { $counts.Skipped++; continue }

                $i = Get-Val $v 'input'
                $actual = $null; $err = $null; $errDetail = $null
                try {
                    switch ($fnKey) {
                        'score' {
                            $actual = Get-ScoreWithCustomExponentsV121 `
                                -AxisC (ConvertFrom-VectorValue (Get-Val $i 'C')) `
                                -AxisR (ConvertFrom-VectorValue (Get-Val $i 'R')) `
                                -AxisM (ConvertFrom-VectorValue (Get-Val $i 'M')) `
                                -ExpA  (ConvertFrom-VectorValue (Get-Val $i 'a')) `
                                -ExpB  (ConvertFrom-VectorValue (Get-Val $i 'b')) `
                                -ExpC  (ConvertFrom-VectorValue (Get-Val $i 'c'))
                        }
                        'score_for_profile' {
                            $p = Get-QuestionProfileWeightsV121 -Profile (Get-Val $i 'profile')
                            $actual = Get-ScoreWithCustomExponentsV121 `
                                -AxisC (ConvertFrom-VectorValue (Get-Val $i 'C')) `
                                -AxisR (ConvertFrom-VectorValue (Get-Val $i 'R')) `
                                -AxisM (ConvertFrom-VectorValue (Get-Val $i 'M')) `
                                -ExpA $p.ExpA -ExpB $p.ExpB -ExpC $p.ExpC
                        }
                        'round4' { $actual = Get-RoundedWeightV121 -Value (ConvertFrom-VectorValue (Get-Val $i 'x')) }
                        'unit_weight' {
                            $ws = [object[]]@((Get-Val $i 'ws') | ForEach-Object { ConvertFrom-VectorValue $_ })
                            $actual = Get-UnitWeightV121 -StudyWeights $ws
                        }
                        'side_weight' {
                            $st = [object[]]@((Get-Val $i 'studies') | ForEach-Object {
                                [pscustomobject]@{ UnitId = (Get-Val $_ 'unit_id'); W = (ConvertFrom-VectorValue (Get-Val $_ 'w')) }
                            })
                            $actual = Get-SideWeightV121 -Studies $st
                        }
                        'classify' {
                            $actual = Get-SideWeightClassificationV121 `
                                -SideA (ConvertFrom-VectorValue (Get-Val $i 'S_A')) `
                                -SideB (ConvertFrom-VectorValue (Get-Val $i 'S_B'))
                        }
                        'chain' {
                            $a = [object[]]@((Get-Val $i 'side_a') | ForEach-Object {
                                [pscustomobject]@{ UnitId = (Get-Val $_ 'unit_id'); W = (ConvertFrom-VectorValue (Get-Val $_ 'w')) }
                            })
                            $b = [object[]]@((Get-Val $i 'side_b') | ForEach-Object {
                                [pscustomobject]@{ UnitId = (Get-Val $_ 'unit_id'); W = (ConvertFrom-VectorValue (Get-Val $_ 'w')) }
                            })
                            $sa = Get-SideWeightV121 -Studies $a
                            $sb = Get-SideWeightV121 -Studies $b
                            $c = Get-SideWeightClassificationV121 -SideA $sa -SideB $sb
                            $actual = [pscustomobject]@{ Band = $c.Band; Delta = $c.Delta; Leader = $c.Leader; S_A = $sa; S_B = $sb }
                        }
                    }
                }
                catch {
                    $err = $_.Exception.Message
                    $errDetail = ($_ | Format-List * -Force | Out-String)
                }

                $counts.Run++
                $exp = Get-Val $v 'expected'
                $ok = $false; $why = ''
                if (Test-HasKey $exp 'error') {
                    $expErr = [string](Get-Val $exp 'error')
                    $ok = ($null -ne $err) -and ($err -ceq $expErr)
                    if (-not $ok) { $why = "expected error $expErr; got " + $(if ($err) { "error '$err'" } else { "value '$actual'" }) }
                }
                elseif ($null -ne $err) { $why = "unexpected error '$err'" }
                else {
                    $e = Get-Val $exp 'value'
                    if ($e -is [System.Collections.IDictionary] -or $e -is [pscustomobject]) {
                        $actBand = if ($actual -is [System.Collections.IDictionary]) { [string]$actual['Band'] } elseif ($null -ne $actual -and $actual.PSObject.Properties['Band']) { [string]$actual.Band } else { '' }; $actDelta = if ($actual -is [System.Collections.IDictionary]) { [double]$actual['Delta'] } elseif ($null -ne $actual -and $actual.PSObject.Properties['Delta']) { [double]$actual.Delta } else { [double]::NaN }; $actLeader = if ($actual -is [System.Collections.IDictionary]) { [string]$actual['Leader'] } elseif ($null -ne $actual -and $actual.PSObject.Properties['Leader']) { [string]$actual.Leader } else { '' }; $ok = ($actBand -ceq [string](Get-Val $e 'band')) -and ($actDelta -eq [double](Get-Val $e 'delta')) -and ($actLeader -ceq [string](Get-Val $e 'leader'))
                        if (Test-HasKey $e 'S_A') {
                            $ok = $ok -and ([double]$actual.S_A -eq [double](Get-Val $e 'S_A')) -and ([double]$actual.S_B -eq [double](Get-Val $e 'S_B'))
                        }
                    }
                    else { $ok = ($null -ne $actual) -and ([double]$actual -eq [double]$e) }
                    if (-not $ok) { $why = "expected $($e | ConvertTo-Json -Compress); got $($actual | ConvertTo-Json -Compress)" }
                }
                if ($ok) {
                    $counts.Passed++
                } else {
                    [void]$failures.Add([pscustomobject]@{ Id = (Get-Val $v 'id'); Why = $why })
                    if ($null -eq $script:FirstErrDetail -and $null -ne $errDetail) {
                        $script:FirstErrDetail = $errDetail
                    }
                }
            }
        }
    } | Out-Null
    [pscustomobject]@{ Site = $Site.Path; Run = $counts.Run; Passed = $counts.Passed; Skipped = $counts.Skipped; Failures = $failures }
}

try {
    $doc = Read-VectorsDocument -Path $VectorsPath
    $groupsObj = Get-Val $doc 'groups'
    $groups = foreach ($k in $groupsObj.Keys) { [pscustomobject]@{ name = $k; vectors = @($groupsObj[$k]) } }
    $sites = foreach ($path in $ScriptPath) { Get-SiteInfo $path }
}
catch { Write-Error "Harness error: $($_.Exception.Message)"; exit 2 }

$exit = 0
$summary = foreach ($s in $sites) {
    if ($s.Defs.Count -eq 0) { continue }
    $r = Test-SiteVectors $s $groups
    if ($r.Failures.Count -gt 0) { $exit = 1 }
    [pscustomobject]@{ Site = $r.Site; Functions = ($s.Defs.Keys -join ', '); Run = $r.Run; Passed = $r.Passed; Failed = $r.Failures.Count; Skipped = $r.Skipped }
    foreach ($f in ($r.Failures | Select-Object -First 5)) { Write-Host "  FAIL $($f.Id) in $($r.Site): $($f.Why)" }
}
$summary | Format-Table -AutoSize -Wrap

Write-Host "Distinct normalized bodies per function name:"
$bodyReport = foreach ($name in $ContractFunctions) {
    $hashes = @($sites | Where-Object { $_.Defs.ContainsKey($name) } | ForEach-Object { $_.Defs[$name].Hash } | Sort-Object -Unique)
    $where = @($sites | Where-Object { $_.Defs.ContainsKey($name) }).Count
    [pscustomobject]@{ Function = $name; Sites = $where; DistinctBodies = $hashes.Count }
}
$bodyReport | Format-Table -AutoSize -Wrap
if ($RequireSingleBody -and ($bodyReport | Where-Object { $_.DistinctBodies -gt 1 })) { $exit = 1 }
if ($exit -ne 0 -and $null -ne $script:FirstErrDetail) {
    Write-Host "--- FIRST EXCEPTION DETAIL ---"
    Write-Host $script:FirstErrDetail
}
exit $exit


