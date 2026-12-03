<# Double-click reject entry: runs pkg.py reject for the given package id. #>
param([string]$Id = "")
$ErrorActionPreference = 'Stop'
if ($Id -eq "") { $Id = Read-Host 'Package id' }
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo
& (Join-Path $repo '.venv\Scripts\python.exe') scripts/pkg.py reject $Id
