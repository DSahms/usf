<# Self-test for scripts/pkg.py. Temp clone + temp bare origin only; never the real origin.
Usage: powershell -NoProfile -ExecutionPolicy Bypass -File scripts/pkg-selftest.ps1
#>
$ErrorActionPreference = 'Stop'

$realRoot = Split-Path -Parent $PSScriptRoot
$work = Join-Path ([IO.Path]::GetTempPath()) ('pkgtest-' + [Guid]::NewGuid().ToString('N'))
$bare = Join-Path $work 'origin.git'
$clone = Join-Path $work 'clone'
$dispatch = Join-Path $work 'dispatch'
New-Item -ItemType Directory -Path $dispatch | Out-Null
& git init --bare -q $bare
& git clone -q $bare $clone
Set-Location $clone
& git config user.email 'test@example.com'
& git config user.name 'test'
New-Item -ItemType Directory -Path (Join-Path $clone 'packages') | Out-Null
New-Item -ItemType Directory -Path (Join-Path $clone 'scripts') | Out-Null
New-Item -ItemType Directory -Path (Join-Path $clone 'tests') | Out-Null
New-Item -ItemType Directory -Path (Join-Path $clone 'usf') | Out-Null
Copy-Item (Join-Path $realRoot 'pyproject.toml') (Join-Path $clone 'pyproject.toml')
Copy-Item (Join-Path $realRoot '.gitignore') (Join-Path $clone '.gitignore')
function Write-Plain($path, $text) { [IO.File]::WriteAllText($path, $text) }
New-Item -ItemType Directory -Path (Join-Path $clone 'usf\telemetry') | Out-Null
New-Item -ItemType Directory -Path (Join-Path $clone 'reports') | Out-Null
Write-Plain (Join-Path $clone 'reports\.gitkeep') ''
Write-Plain (Join-Path $clone 'usf\__init__.py') ''
Write-Plain (Join-Path $clone 'tests\test_smoke.py') "def test_ok() -> None:`n    assert True`n"
Copy-Item (Join-Path $realRoot 'scripts\ledger.py') (Join-Path $clone 'scripts\ledger.py')
Copy-Item (Join-Path $realRoot 'scripts\tripwires.py') (Join-Path $clone 'scripts\tripwires.py')
Copy-Item (Join-Path $realRoot 'scripts\guard_protected_paths.py') (Join-Path $clone 'scripts\guard_protected_paths.py')
Set-Content -Path (Join-Path $clone 'BUILD_STATE.md') -Value "# Ledger`n| Slice | Name | Status | Tag | Acceptance | Open |`n|---|---|---|---|---|---|`n| 0 | S | accepted | v0.1 | 1/1 | none |`n`n## Rulings ledger`n- Ruling 1: seed`n" -Encoding UTF8
$py = Join-Path $realRoot '.venv\Scripts\python.exe'

function New-Manifest($id, $tag, $heldOut) {
    $m = @{ id = $id; branch = 'pkg/' + $id; base_tag = 'v0.1'; tag = $tag; gates = @(); writable_paths = @('usf/telemetry/', 'reports/'); caps = @{ max_files = 6; max_added_lines_excluding_tests = 250 }; report_path = 'reports/' + $id + '.md'; context_pack = @('BUILD_STATE.md'); tail_file = 'packages/' + $id + '.tail.md' }
    if ($heldOut -ne '') { $m['held_out_dir'] = $heldOut }
    $m | ConvertTo-Json -Depth 5 | Set-Content -Path (Join-Path $clone ('packages\' + $id + '.json')) -Encoding UTF8
    Set-Content -Path (Join-Path $clone ('packages\' + $id + '.tail.md')) -Value '# tail' -Encoding UTF8
    & git add -A; & git commit -qm ('manifest ' + $id)
}
$heldPass = Join-Path $work 'held-pass'
New-Item -ItemType Directory -Path $heldPass | Out-Null
Write-Plain (Join-Path $heldPass 'test_h.py') "def test_h() -> None:`n    assert True`n"
New-Manifest 't1' 'v9.99-t1' ''
New-Manifest 't2' 'v9.99-t2' ''
New-Manifest 't3' 'v9.99-t3' ''
New-Manifest 't4' 'v9.99-t4' ''
New-Manifest 't5' 'v9.99-t5' $heldPass
New-Manifest 't6' 'v9.99-t6' (Join-Path $work 'held-missing')
& git add -A
& git commit -qm 'seed with manifests'
& git tag v0.1
& git branch -M main
& git push -q origin main

function Pkg($a) { & $py (Join-Path $realRoot 'scripts\pkg.py') --root $clone --dispatch $dispatch @a }
function Prep($id) { $o = & $py (Join-Path $realRoot 'scripts\pkg.py') --root $clone --dispatch $dispatch prepare $id; if ($LASTEXITCODE -ne 0) { throw "prepare $id failed" }; return ($o | Select-Object -Last 1).Trim() }
function Report($id, $questions) {
    $assumptions = ''
    if ($questions -eq 'none') { $assumptions = 'none' }
    Write-Plain (Join-Path $clone ('reports\' + $id + '.md')) ("files changed`nx`ntests run`nx`ndeviations`nnone`nopen questions`n" + $questions + "`nassumptions`n" + $assumptions + "`nproposed ledger entry`n- 2026-01-01: " + $id + " done`n")
}

$h1 = Prep 't1'
Set-Location $clone
& git checkout -q pkg/t1
New-Item -ItemType Directory -Path (Join-Path $clone 'usf\telemetry') -Force | Out-Null
Set-Content -Path (Join-Path $clone 'usf\telemetry\note.txt') -Value 'x' -Encoding UTF8
& git add -A; & git commit -qm 'builder work'
Report 't1' 'none'
& git add -A; & git commit -qm 'report'
Pkg @('closeout', 't1'); if ($LASTEXITCODE -ne 0) { Get-Content (Join-Path $dispatch 'SUMMARY_t1.txt') -ErrorAction SilentlyContinue; throw 'closeout should PASS' }
Pkg @('approve', 't1'); if ($LASTEXITCODE -ne 0) { throw 'approve failed' }
$localHead = (& git rev-parse HEAD).Trim()
$remoteHead = ((& git ls-remote $bare main).Split()[0]).Trim()
if ($localHead -ne $remoteHead) { throw 'remote != local' }
if (-not (& git tag --list 'v9.99-t1')) { throw 'tag missing' }
Write-Host 'T1 APPROVE PATH: PASS'

Pkg @('prepare', 't2') | Out-Null
Set-Location $clone
& git checkout -q pkg/t2
New-Item -ItemType Directory -Path (Join-Path $clone 'acceptance\evil') -Force | Out-Null
Set-Content -Path (Join-Path $clone 'acceptance\evil\x.txt') -Value 'x' -Encoding UTF8
& git add -A; & git commit -qm 'builder touches protected'
Report 't2' 'none'
& git add -A; & git commit -qm 'report'
Pkg @('closeout', 't2'); $code = $LASTEXITCODE
if ($code -eq 0) { throw 'closeout t2 should FAIL (protected path)' }
if (-not (Test-Path (Join-Path $dispatch 'REJECT_t2.cmd'))) { throw 'REJECT t2 missing' }
if (Test-Path (Join-Path $dispatch 'APPROVE_t2.cmd')) { throw 'APPROVE t2 must not exist' }
Write-Host 'T2 PROTECTED-PATH REJECT: PASS'

Pkg @('prepare', 't3') | Out-Null
Set-Location $clone
& git checkout -q pkg/t3
New-Item -ItemType Directory -Path (Join-Path $clone 'usf\telemetry') -Force | Out-Null
Set-Content -Path (Join-Path $clone 'usf\telemetry\ok.txt') -Value 'x' -Encoding UTF8
& git add -A; & git commit -qm 'builder work'
Report 't3' 'Should we?'
& git add -A; & git commit -qm 'report'
Pkg @('closeout', 't3'); $code = $LASTEXITCODE
if ($code -eq 0) { throw 'closeout t3 should FAIL (open questions)' }
$sum3 = Get-Content (Join-Path $dispatch 'SUMMARY_t3.txt') -Raw -ErrorAction SilentlyContinue
if ($sum3 -notmatch 'FAIL report') { throw 't3 closeout must fail on the report check' }
if (Test-Path (Join-Path $dispatch 'APPROVE_t3.cmd')) { throw 'APPROVE t3 must not exist' }
Write-Host 'T3 OPEN-QUESTIONS REJECT: PASS'

$ha = Prep 't4'
& git checkout -q main
& git branch -D -q pkg/t4
Remove-Item (Join-Path $dispatch 'PKG_STATE_t4.txt') -Force -ErrorAction SilentlyContinue
Remove-Item (Join-Path $dispatch 'DISPATCH_t4.md') -Force -ErrorAction SilentlyContinue
$hb = Prep 't4'
& git checkout -q main
if ($ha -ne $hb) { throw 'prefix hashes differ' }
Write-Host ('PREFIX-HASH-A: ' + $ha)
Write-Host ('PREFIX-HASH-B: ' + $hb)

Pkg @('prepare', 't5') | Out-Null
Set-Location $clone
& git checkout -q pkg/t5
New-Item -ItemType Directory -Path (Join-Path $clone 'usf\telemetry') -Force | Out-Null
Set-Content -Path (Join-Path $clone 'usf\telemetry\ok.txt') -Value 'x' -Encoding UTF8
& git add -A; & git commit -qm 'builder work'
Report 't5' 'none'
& git add -A; & git commit -qm 'report'
Pkg @('closeout', 't5'); if ($LASTEXITCODE -ne 0) { Get-Content (Join-Path $dispatch 'SUMMARY_t5.txt') -ErrorAction SilentlyContinue; throw 'closeout t5 should PASS (held-out pass)' }
$sum5 = Get-Content (Join-Path $dispatch 'SUMMARY_t5.txt') -Raw
if ($sum5 -notmatch 'PASS held-out') { throw 't5 summary must show PASS held-out' }
Write-Host 'T5 HELD-OUT PASS: PASS'

Pkg @('prepare', 't6') | Out-Null
Set-Location $clone
& git checkout -q pkg/t6
New-Item -ItemType Directory -Path (Join-Path $clone 'usf\telemetry') -Force | Out-Null
Set-Content -Path (Join-Path $clone 'usf\telemetry\ok.txt') -Value 'x' -Encoding UTF8
& git add -A; & git commit -qm 'builder work'
Report 't6' 'none'
& git add -A; & git commit -qm 'report'
Pkg @('closeout', 't6'); if ($LASTEXITCODE -eq 0) { throw 'closeout t6 should FAIL (held-out missing)' }
$sum6 = Get-Content (Join-Path $dispatch 'SUMMARY_t6.txt') -Raw
if ($sum6 -notmatch 'FAIL held-out') { throw 't6 summary must show FAIL held-out' }
if (Test-Path (Join-Path $dispatch 'APPROVE_t6.cmd')) { throw 'APPROVE t6 must not exist' }
Write-Host 'T6 HELD-OUT MISSING REJECT: PASS'

Set-Location $clone
& git checkout -q main
New-Manifest 't7' 'v9.99-t7' ''
New-Manifest 't8' 'v9.99-t8' ''
New-Manifest 't10' 'v9.99-t10' ''
& git add -A; & git commit -qm 'late manifests'
& git tag -f v0.1
Pkg @('prepare', 't7') | Out-Null
Set-Location $clone
& git checkout -q pkg/t7
Set-Content -Path (Join-Path $clone 'packages\t7.json') -Value ((Get-Content (Join-Path $clone 'packages\t7.json') -Raw).Replace('"base_tag": "v0.1"', '"base_tag": "v0.1"')) -Encoding UTF8
New-Item -ItemType Directory -Path (Join-Path $clone 'usf\telemetry') -Force | Out-Null
Set-Content -Path (Join-Path $clone 'usf\telemetry\ok.txt') -Value 'x' -Encoding UTF8
& git add -A; & git commit -qm 'builder work plus approver manifest touch'
Report 't7' 'none'
& git add -A; & git commit -qm 'report'
Pkg @('closeout', 't7'); if ($LASTEXITCODE -ne 0) { Get-Content (Join-Path $dispatch 'SUMMARY_t7.txt') -ErrorAction SilentlyContinue; throw 'closeout t7 should PASS (manifest diff ignored)' }
$sum7 = Get-Content (Join-Path $dispatch 'SUMMARY_t7.txt') -Raw
if ($sum7 -notmatch 'PASS writable-paths') { throw 't7 summary must show PASS writable-paths' }
if ($sum7 -match 'packages/t7.json') { throw 't7 summary must not list the manifest as a builder file' }
Write-Host 'T7 APPROVER-FILES IGNORED: PASS'

Pkg @('prepare', 't8') | Out-Null
Set-Location $clone
& git checkout -q pkg/t8
New-Item -ItemType Directory -Path (Join-Path $clone 'usf\telemetry') -Force | Out-Null
Set-Content -Path (Join-Path $clone 'usf\telemetry\ok.txt') -Value 'x' -Encoding UTF8
& git add -A; & git commit -qm 'builder work'
Report 't8' 'none'
& git add -A; & git commit -qm 'report'
Pkg @('closeout', 't8'); if ($LASTEXITCODE -ne 0) { Get-Content (Join-Path $dispatch 'SUMMARY_t8.txt') -ErrorAction SilentlyContinue; throw 'closeout t8 should PASS' }
& git checkout -q main
Pkg @('approve', 't8'); if ($LASTEXITCODE -ne 0) { throw 'approve t8 failed from main' }
if ((& git rev-parse --abbrev-ref HEAD).Trim() -ne 'main') { throw 'approve t8 did not end on main' }
if (-not (& git tag --list 'v9.99-t8')) { throw 'tag t8 missing' }
if (-not (Test-Path (Join-Path $dispatch 'APPROVE_RESULT_t8.txt'))) { throw 'approve t8 wrote no result file' }
Write-Host 'T8 APPROVE FROM MAIN: PASS'

# T10: closeout leak-screen scans added diff lines only (docs//reports excluded).
Pkg @('prepare', 't10') | Out-Null
Set-Location $clone
& git checkout -q pkg/t10
# Seed banned patterns at the base so only ADDED lines can count (approver files).
Set-Content -Path (Join-Path $clone 'notes-seed.txt') -Value 'seed freellmapi-zz and fllm-zz' -Encoding UTF8
& git add -A; & git commit -qm 'seed approver-like patterns at base'
& git tag -f v0.1 | Out-Null
New-Item -ItemType Directory -Path (Join-Path $clone 'usf\telemetry') -Force | Out-Null
Set-Content -Path (Join-Path $clone 'usf\telemetry\ok.txt') -Value 'x' -Encoding UTF8
New-Item -ItemType Directory -Path (Join-Path $clone 'docs') -Force | Out-Null
Write-Plain (Join-Path $clone 'docs\PROMPT_RULES.md') 'quote of git grep -l -e freellmapi- -e fllm- in docs'
Write-Plain (Join-Path $clone 'reports\t10.md') 'quote of fllm- patterns in a report'
& git add -A; & git commit -qm 'builder work plus doc quotes'
Report 't10' 'none'
& git add -A; & git commit -qm 'report'
Pkg @('closeout', 't10'); if ($LASTEXITCODE -ne 0) { Get-Content (Join-Path $dispatch 'SUMMARY_t10.txt') -ErrorAction SilentlyContinue; throw 'closeout t10 should PASS (doc quotes excluded)' }
$sum10 = Get-Content (Join-Path $dispatch 'SUMMARY_t10.txt') -Raw
if ($sum10 -notmatch 'PASS leak-screen') { throw 't10 summary must show PASS leak-screen' }
Set-Content -Path (Join-Path $clone 'usf\telemetry\evil.txt') -Value 'live freellmapi-zz' -Encoding UTF8
& git add -A; & git commit -qm 'live key pattern'
Report 't10' 'none'
& git add -A; & git commit -qm 'report again'
Pkg @('closeout', 't10'); if ($LASTEXITCODE -eq 0) { throw 'closeout t10 should FAIL (live leak)' }
$sum10b = Get-Content (Join-Path $dispatch 'SUMMARY_t10.txt') -Raw
if ($sum10b -notmatch 'FAIL leak-screen') { throw 't10 summary must show FAIL leak-screen' }
Write-Host 'T10 LEAK-SCREEN EXCLUSIONS: PASS'
$pkgSrc = Get-Content (Join-Path $realRoot 'scripts\pkg.py') -Raw
if ($pkgSrc -match 'MessageBoxW') { throw 'pkg.py must not contain a message box (T9 removed)' }
if ($pkgSrc -match 'os\.environ\.get\("USF_APPROVE_DIALOG"') { throw 'pkg.py must not read USF_APPROVE_DIALOG (T9 removed)' }
if ($pkgSrc -match 'run_env\.pop\("USF_APPROVE_DIALOG"') { throw 'test helper must not strip USF_APPROVE_DIALOG (T9 removed)' }
if ($pkgSrc -match 'SetClipboardData') { throw 'pkg.py must not write the clipboard (T9 removed)' }
$launcherSrc = Get-Content (Join-Path $realRoot 'scripts\pkg-approve.ps1') -Raw
if ($launcherSrc -match 'USF_APPROVE_DIALOG') { throw 'pkg-approve.ps1 must not set USF_APPROVE_DIALOG (T9 removed)' }
if (-not (Test-Path (Join-Path $dispatch 'APPROVE_RESULT_t8.txt'))) { throw 'approve t8 result file missing (T9)' }
Write-Host 'T9 NO-DIALOG RESULT-FILE: PASS'

Set-Location $realRoot
Remove-Item -Recurse -Force $work
Write-Host 'SELFTEST: ALL PASS'
