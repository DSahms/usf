<#
Manual live-model smoke runner (approver side). Loads env, runs live_smoke.py
once per provider that has a key (other providers' keys are masked for that
run, then restored), writes a summary file, copies it to the clipboard, and
shows it in a message box. Never echoes env var values or keys.
#>

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms

$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo
. (Join-Path $repo 'scripts\load_env.ps1')

$Providers = @(
    @{ Provider = 'anthropic'; Envs = @('ANTHROPIC_API_KEY') },
    @{ Provider = 'openai';    Envs = @('OPENAI_API_KEY') },
    @{ Provider = 'gemini';    Envs = @('GEMINI_API_KEY', 'GOOGLE_API_KEY') },
    @{ Provider = 'groq';      Envs = @('GROQ_API_KEY') }
)
$AllEnvs = @('ANTHROPIC_API_KEY', 'OPENAI_API_KEY', 'GEMINI_API_KEY', 'GOOGLE_API_KEY', 'GROQ_API_KEY')

function Get-HasKey($Envs) {
    foreach ($e in $Envs) {
        if (-not [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable($e))) { return $true }
    }
    return $false
}

$saved = @{}
foreach ($e in $AllEnvs) { $saved[$e] = [Environment]::GetEnvironmentVariable($e) }

$lines = @()
$lines += 'live smoke summary: ' + (Get-Date -Format 'yyyy-MM-dd HH:mm')
$passed = 0
try {
    foreach ($k in $Providers) {
        foreach ($e in $AllEnvs) {
            if ($k.Envs -contains $e) { continue }
            [Environment]::SetEnvironmentVariable($e, '')
        }
        foreach ($e in $k.Envs) { [Environment]::SetEnvironmentVariable($e, $saved[$e]) }
        if (-not (Get-HasKey $k.Envs)) {
            $lines += ('{0}: SKIPPED (no key) model=n/a err=n/a ms=n/a' -f $k.Provider)
            continue
        }
        $sw = [Diagnostics.Stopwatch]::StartNew()
        $out = ''
        $code = 1
        try {
            $out = (& (Join-Path $repo '.venv\Scripts\python.exe') scripts/live_smoke.py 2>&1 | Out-String)
            $code = $LASTEXITCODE
        } catch { $code = 1 }
        $sw.Stop()
        $status = 'FAIL'; $model = 'n/a'; $err = 'n/a'
        try {
            $j = ($out | ConvertFrom-Json)
            if ($j.model) { $model = [string]$j.model }
            if ($j.status -eq 'ok' -and $code -eq 0) { $status = 'PASS'; $passed++ }
            elseif ($j.status) { $err = ([string]$j.status) }
            else { $err = 'non-json-output' }
        } catch { $err = 'non-json-output' }
        $lines += ('{0}: {1} model={2} err={3} ms={4}' -f $k.Provider, $status, $model, $err, $sw.ElapsedMilliseconds)
    }
}
finally {
    foreach ($e in $AllEnvs) { [Environment]::SetEnvironmentVariable($e, $saved[$e]) }
}
$lines += ('live providers passed: {0} of 2 required (A16)' -f $passed)
$summary = $lines -join "`r`n"

$dest = 'D:\dev\OpenAnthropicSeek\usf-dispatch\live_smoke_result.txt'
[IO.File]::WriteAllText($dest, $summary, (New-Object Text.UTF8Encoding $false))
[Windows.Forms.Clipboard]::SetText($summary)

Write-Host $summary
[void][Windows.Forms.MessageBox]::Show($summary, 'Live smoke', 'OK', 'Information')
