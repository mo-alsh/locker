# Builds Locker into dist\Locker\Locker.exe, a portable zip, and (if Inno Setup is installed) Locker-Setup.exe.
#   powershell -ExecutionPolicy Bypass -File packaging\build.ps1               # makes its own build environment
#   powershell -ExecutionPolicy Bypass -File packaging\build.ps1 -Python python  # uses a Python that has the packages
param([string]$Python = "", [string]$Version = "1.1.4")
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root

if (-not $Python) {
    $Python = Join-Path $root '.build-venv\Scripts\python.exe'
    if (-not (Test-Path $Python)) {
        $uv = (Get-Command uv -ErrorAction SilentlyContinue).Source
        if (-not $uv) { $uv = Join-Path $env:USERPROFILE '.local\bin\uv.exe' }
        if (-not (Test-Path $uv)) { throw 'uv was not found. Install it with: winget install astral-sh.uv' }
        & $uv venv .build-venv --python 3.12 --managed-python
        & $uv pip install --python $Python -r requirements.txt -r requirements-build.txt
        if ($LASTEXITCODE) { throw 'Could not install the build packages.' }
    }
}

Remove-Item -Recurse -Force build, dist -ErrorAction SilentlyContinue
& $Python packaging\make_icon.py build\locker.ico
if ($LASTEXITCODE) { throw 'Could not make the icon.' }

# mcc's pages are found at run time, so every one of its modules is bundled.
& $Python -m PyInstaller --noconfirm --clean --windowed --name Locker --icon (Join-Path $root 'build\locker.ico') `
    --collect-submodules mcc --collect-all winrt --collect-submodules pycaw --distpath dist --workpath build\pyinstaller --specpath build (Join-Path $root 'launch.pyw')
if ($LASTEXITCODE) { throw 'PyInstaller failed.' }

Compress-Archive -Path dist\Locker -DestinationPath dist\Locker-portable.zip -Force
Write-Host "Built dist\Locker\Locker.exe and dist\Locker-portable.zip"

$iscc = @((Get-Command iscc -ErrorAction SilentlyContinue).Source,
          "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
          "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
if ($iscc) {
    $env:LOCKER_VERSION = $Version
    & $iscc /Q packaging\locker.iss
    if ($LASTEXITCODE) { throw 'Inno Setup failed.' }
    Write-Host "Built dist\Locker-Setup.exe"
} else {
    Write-Host 'Inno Setup is not installed, so no Locker-Setup.exe this time (the GitHub build makes one).'
}
