<#
Pointer-only key entry. WinForms dialog; paste from clipboard, no typing needed.
Usage: powershell -NoProfile -ExecutionPolicy Bypass -File scripts/set_key.ps1
       powershell -NoProfile -ExecutionPolicy Bypass -File scripts/set_key.ps1 -SelfTest
Never displays the key value; success shows provider name and key length only.
#>
param([switch]$SelfTest)

$ErrorActionPreference = 'Stop'

$Providers = @(
    @{ Label = 'Anthropic';      Name = 'ANTHROPIC_API_KEY' },
    @{ Label = 'OpenAI';         Name = 'OPENAI_API_KEY' },
    @{ Label = 'Google Gemini';  Name = 'GEMINI_API_KEY' },
    @{ Label = 'Groq';           Name = 'GROQ_API_KEY' }
)

function Get-DotEnvPath { return (Join-Path (Split-Path -Parent $PSScriptRoot) '.env.local') }

function Read-Lines($Path) {
    if (-not (Test-Path $Path)) { return @() }
    $raw = [IO.File]::ReadAllText($Path, [Text.Encoding]::UTF8)
    return @($raw -split "`r?`n")
}

function New-LineEnding($Lines) {
    $joined = $Lines -join "`n"
    return $joined
}

function Save-KeyValue($Path, $Name, $Value) {
    $lines = @()
    if (Test-Path $Path) { $lines = @(Read-Lines $Path) }
    $done = $false
    $out = @()
    foreach ($line in $lines) {
        $t = $line.Trim()
        if (-not $done -and $t -ne '' -and -not $t.StartsWith('#') -and $t.Contains('=')) {
            $k = $t.Substring(0, $t.IndexOf('=')).Trim()
            if ($k -eq $Name) { $out += ($Name + '=' + $Value); $done = $true; continue }
        }
        $out += $line
    }
    if (-not $done) { $out += ($Name + '=' + $Value) }
    $text = (New-LineEnding $out)
    [IO.File]::WriteAllText($Path, $text, (New-Object Text.UTF8Encoding $false))
}

function Test-KeyValue($Value) {
    if ([string]::IsNullOrWhiteSpace($Value)) { return 'empty' }
    $v = $Value.Trim()
    if ($v -match '\s') { return 'whitespace' }
    if ($v.Length -lt 20) { return 'too-short' }
    return ''
}

function Invoke-SelfTest {
    $tmp = [IO.Path]::GetTempFileName()
    try {
        Set-Content -Path $tmp -Value @('# comment', 'OTHER=1', 'OPENAI_API_KEY=old-value-0123456789') -Encoding UTF8
        Save-KeyValue $tmp 'ANTHROPIC_API_KEY' 'dummy-0123456789abcdef'
        $lines = @(Read-Lines $tmp)
        $ok1 = ($lines -contains 'ANTHROPIC_API_KEY=dummy-0123456789abcdef') -and ($lines -contains 'OTHER=1') -and ($lines -contains '# comment')
        Save-KeyValue $tmp 'OPENAI_API_KEY' 'newval-0123456789abcdef'
        $lines2 = @(Read-Lines $tmp)
        $count = @($lines2 | Where-Object { $_ -match '^OPENAI_API_KEY=' }).Count
        $ok2 = ($count -eq 1) -and ($lines2 -contains 'OPENAI_API_KEY=newval-0123456789abcdef') -and ($lines2 -contains 'OTHER=1')
        $ok3 = (Test-KeyValue '') -eq 'empty' -and (Test-KeyValue 'has space inside 0123456789') -eq 'whitespace' -and (Test-KeyValue 'short') -eq 'too-short' -and (Test-KeyValue 'valid-dummy-key-0123456789') -eq ''
        $ok4 = (Test-Path $tmp) -and ((Get-Item $tmp).Length -gt 0)
        if ($ok1 -and $ok2 -and $ok3 -and $ok4) { Write-Host 'SelfTest: PASS (add, replace, preserve, validate)'; exit 0 }
        Write-Host ('SelfTest: FAIL add={0} replace={1} validate={2} file={3}' -f $ok1, $ok2, $ok3, $ok4); exit 1
    }
    finally { if (Test-Path $tmp) { Remove-Item $tmp -Force } }
}

if ($SelfTest) { Invoke-SelfTest; return }

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

$form = New-Object Windows.Forms.Form
$form.Text = 'Set provider key (pointer only)'
$form.Width = 460; $form.Height = 300
$form.StartPosition = 'CenterScreen'
$form.FormBorderStyle = 'FixedDialog'
$form.MaximizeBox = $false; $form.MinimizeBox = $false

$lbl = New-Object Windows.Forms.Label
$lbl.Text = 'Provider:'
$lbl.Left = 20; $lbl.Top = 20; $lbl.Width = 400
$form.Controls.Add($lbl)

$box = New-Object Windows.Forms.ListBox
$box.Left = 20; $box.Top = 45; $box.Width = 400; $box.Height = 100
foreach ($p in $Providers) { [void]$box.Items.Add($p.Label) }
$box.SelectedIndex = 0
$form.Controls.Add($box)

$save = New-Object Windows.Forms.Button
$save.Text = 'Paste key from clipboard and save'
$save.Left = 20; $save.Top = 160; $save.Width = 260; $save.Height = 40
$form.Controls.Add($save)

$cancel = New-Object Windows.Forms.Button
$cancel.Text = 'Cancel'
$cancel.Left = 300; $cancel.Top = 160; $cancel.Width = 120; $cancel.Height = 40
$cancel.DialogResult = 'Cancel'
$form.Controls.Add($cancel)

$note = New-Object Windows.Forms.Label
$note.Text = 'The key is never shown on screen.'
$note.Left = 20; $note.Top = 215; $note.Width = 400
$form.Controls.Add($note)

$save.Add_Click({
    try {
        $key = ([Windows.Forms.Clipboard]::GetText()).Trim()
    } catch { $key = '' }
    $problem = Test-KeyValue $key
    if ($problem -ne '') {
        $badMsg = 'Clipboard rejected ({0}). Copy the key, then click again.' -f $problem
        [void][Windows.Forms.MessageBox]::Show($badMsg, 'Invalid key', 'OK', 'Warning')
        return
    }
    $sel = $Providers[$box.SelectedIndex]
    $check = (& git check-ignore -v '.env.local' 2>$null)
    if (-not $check) {
        [void][Windows.Forms.MessageBox]::Show('.env.local is not git-ignored. Aborting without writing.', 'Not ignored', 'OK', 'Error')
        return
    }
    Save-KeyValue (Get-DotEnvPath) $sel.Name $key
    try { [Windows.Forms.Clipboard]::Clear() } catch { }
    $okMsg = 'Saved {0} key ({1} chars). Clipboard cleared.' -f $sel.Label, $key.Length
    [void][Windows.Forms.MessageBox]::Show($okMsg, 'Saved', 'OK', 'Information')
    $form.DialogResult = 'OK'
    $form.Close()
})

[void]$form.ShowDialog()
