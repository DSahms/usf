<#
Idempotent .env.local loader.
Usage:   . ./scripts/load_env.ps1
Or:      powershell -Command ". './scripts/load_env.ps1'; <cmd>"
Strips UTF-8 BOM. Sets all KEY=VALUE as process env vars.
#>
$envFile = Join-Path (Split-Path -Parent $PSScriptRoot) ".env.local"
if (-not (Test-Path $envFile)) { Write-Warning ".env.local not found at $envFile"; return }
$raw = (Get-Content $envFile -Raw) -replace '\xEF\xBB\xBF', ''
foreach ($line in ($raw -split "`r?`n")) {
    $line = $line.Trim()
    if ([string]::IsNullOrWhiteSpace($line)) { continue }
    if ($line.StartsWith('#')) { continue }
    $idx = $line.IndexOf('=')
    if ($idx -lt 1) { continue }
    $key = $line.Substring(0, $idx).Trim()
    $val = $line.Substring($idx + 1).Trim()
    if ($val.StartsWith('"') -and $val.EndsWith('"')) { $val = $val.Substring(1, $val.Length - 2) }
    if ($val.StartsWith("'") -and $val.EndsWith("'")) { $val = $val.Substring(1, $val.Length - 2) }
    Set-Item -Path "Env:$key" -Value $val
}
Write-Host "Loaded env from $envFile"