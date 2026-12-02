<#
.SYNOPSIS
  Health-check-only database check for the Unified Software Factory.

.DESCRIPTION
  Loads .env.local at the repo root, verifies DATABASE_URL is set, and
  runs a 1-row SELECT via SQLAlchemy. Prints OK/FAIL. This script never
  installs, starts, or manages a local postgres instance.

  Background: local postgres on Windows build 26300 is broken on this
  machine, so remote Neon PostgreSQL is the sole dev database path.
  DATABASE_URL lives in .env.local (gitignored); never echo it.
#>
$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$repoRoot = Split-Path -Parent $PSScriptRoot
$envFile = Join-Path $repoRoot ".env.local"
if (-not (Test-Path -LiteralPath $envFile)) {
    Write-Output "FAIL: .env.local not found"
    exit 1
}

foreach ($line in Get-Content -LiteralPath $envFile) {
    $trimmed = $line.Trim()
    if ([string]::IsNullOrWhiteSpace($trimmed)) { continue }
    if ($trimmed.StartsWith("#")) { continue }
    $idx = $trimmed.IndexOf("=")
    if ($idx -lt 1) { continue }
    $key = $trimmed.Substring(0, $idx).Trim() -replace "^\uFEFF", ""
    $value = $trimmed.Substring($idx + 1).Trim()
    if ([string]::IsNullOrEmpty([Environment]::GetEnvironmentVariable($key))) {
        [Environment]::SetEnvironmentVariable($key, $value)
    }
}

if ([string]::IsNullOrEmpty($env:DATABASE_URL)) {
    Write-Output "FAIL: DATABASE_URL not set after loading .env.local"
    exit 1
}

$check = @'
import os
from sqlalchemy import create_engine, text
url = os.environ["DATABASE_URL"]
engine = create_engine(url)
with engine.connect() as conn:
    assert conn.execute(text("SELECT 1")).scalar() == 1
    print("OK")
engine.dispose()
'@

try {
    $venvPython = Join-Path $repoRoot ".venv/Scripts/python.exe"
    if (Test-Path -LiteralPath $venvPython) { $pythonBin = $venvPython } else { $pythonBin = "python" }
    $output = $check | & $pythonBin -
    Write-Output $output
    exit 0
} catch {
    Write-Output "FAIL: database check failed"
    exit 1
}
