# Sets Locker up from the source code on this PC and makes its shortcuts.
# Most people should use Locker-Setup.exe from the GitHub releases page instead.
# Safe to run again at any time, for example after moving this folder.
$ErrorActionPreference = 'Stop'
$base = Join-Path $env:USERPROFILE '.locker'
$py   = Join-Path $base 'venv\Scripts\python.exe'
$pyw  = Join-Path $base 'venv\Scripts\pythonw.exe'
New-Item -ItemType Directory -Force $base | Out-Null

if (-not (Test-Path $py)) {
    $uv = (Get-Command uv -ErrorAction SilentlyContinue).Source
    if (-not $uv) { $uv = Join-Path $env:USERPROFILE '.local\bin\uv.exe' }
    if (-not (Test-Path $uv)) { throw 'uv was not found. Install it with: winget install astral-sh.uv' }
    $env:UV_PYTHON_INSTALL_DIR = Join-Path $base 'python'
    & $uv venv (Join-Path $base 'venv') --python 3.12 --managed-python
    if ($LASTEXITCODE) { throw 'Could not create the Python environment.' }
    & $uv pip install --python $py -r (Join-Path $PSScriptRoot 'requirements.txt')
    if ($LASTEXITCODE) { throw 'Could not install the packages.' }
}

# Apps like Claude see a virtual AppData folder. Ask Windows for the real place.
$here = & $py -c "import os,sys; print(os.path.realpath(sys.argv[1]))" $PSScriptRoot
$here = $here.Replace('\\?\', '')

$ico = Join-Path $base 'locker.ico'
$env:QT_QPA_PLATFORM = 'offscreen'
$make = "import sys; sys.path.insert(0, sys.argv[1]); from PySide6.QtWidgets import QApplication; a=QApplication([]); from mcc.app import make_icon; make_icon().pixmap(64,64).save(sys.argv[2], 'ICO')"
& $py -B -c $make $here $ico
Remove-Item Env:\QT_QPA_PLATFORM

# Desktop icon, plus a Start menu entry so Windows search finds "Locker".
$shell = New-Object -ComObject WScript.Shell
$places = @(
    (Join-Path ([Environment]::GetFolderPath('Desktop')) 'Locker.lnk'),
    (Join-Path ([Environment]::GetFolderPath('Programs')) 'Locker.lnk')
)
foreach ($place in $places) {
    $s = $shell.CreateShortcut($place)
    $s.TargetPath = $pyw
    $s.Arguments = '"' + (Join-Path $here 'launch.pyw') + '"'
    $s.WorkingDirectory = $base
    if (Test-Path $ico) { $s.IconLocation = $ico }
    $s.Description = 'Locker: your notch, notes, lists, study tools and PC stats'
    $s.Save()
}
Write-Host "Ready. Search `"Locker`" in Windows, use the desktop icon, or press Ctrl+Alt+M once it is running."
