<#
Approver acceptance runner. Reads scripts/accept_manifest.json, runs pytest
per directory with --import-mode=importlib, compares counts, writes the
summary file and copies it to the clipboard.
Usage: powershell -NoProfile -ExecutionPolicy Bypass -File scripts/accept.ps1 [-Only accept-01,accept-15]
#>
param([string[]]$Only = @())

$ErrorActionPreference = 'Stop'

$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo
. (Join-Path $repo 'scripts\load_env.ps1')

# Frozen accept-00 shells out to make; ensure it is on PATH for this run only.
$gnuBin = 'C:\Program Files (x86)\GnuWin32\bin'
try {
    $null = Get-Command make -ErrorAction Stop
} catch {
    if (Test-Path (Join-Path $gnuBin 'make.exe')) { $env:PATH = $gnuBin + ';' + $env:PATH }
}

$manifest = Get-Content (Join-Path $repo 'scripts\accept_manifest.json') -Raw | ConvertFrom-Json
$names = @($manifest.PSObject.Properties.Name | Sort-Object)
if ($Only.Count -gt 0) {
    $names = @()
    foreach ($item in $Only) {
        foreach ($part in ($item -split ',')) {
            if ($part.Trim() -ne '') { $names += $part.Trim() }
        }
    }
}

$lines = @()
$lines += 'accept summary: ' + (Get-Date -Format 'yyyy-MM-dd HH:mm')
$grandExp = 0; $grandAct = 0; $fails = 0
foreach ($n in $names) {
    $expected = [int]$manifest.$n
    $grandExp += $expected
    $dir = Join-Path $repo ("acceptance\" + $n)
    $out = (& (Join-Path $repo '.venv\Scripts\python.exe') -m pytest $dir -q --import-mode=importlib 2>&1 | Out-String)
    $passed = 0; $failed = 0; $errored = 0
    foreach ($ln in ($out -split "`r?`n")) {
        $t = $ln.Trim()
        if ($t -match '^(\d+) passed') { $passed = [int]$Matches[1] }
        if ($t -match '(\d+) failed') { $failed = [int]$Matches[1] }
        if ($t -match '(\d+) error') { $errored = [int]$Matches[1] }
    }
    $grandAct += $passed
    $status = 'PASS'
    if (($failed -gt 0) -or ($errored -gt 0) -or ($passed -ne $expected)) { $status = 'FAIL'; $fails++ }
    $lines += ('{0}: {1} expected={2} actual={3} failed={4} errors={5}' -f $n, $status, $expected, $passed, $failed, $errored)
}
$lines += ('total: expected={0} actual={1} dirs_failed={2}' -f $grandExp, $grandAct, $fails)
$summary = $lines -join "`r`n"

$dest = 'D:\dev\OpenAnthropicSeek\usf-dispatch\accept_result.txt'
[IO.File]::WriteAllText($dest, $summary, (New-Object Text.UTF8Encoding $false))

try { [Windows.Forms.Clipboard]::SetText($summary) } catch { Add-Type -AssemblyName System.Windows.Forms; [Windows.Forms.Clipboard]::SetText($summary) }

Write-Host $summary
if ($fails -gt 0) { exit 1 }
