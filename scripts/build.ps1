# Builds dist\PSRelay\PSRelay.exe (one-folder build: starts faster than --onefile,
# which unpacks itself to a temp folder on every launch).
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m PyInstaller --noconfirm --clean --windowed --name PSRelay --icon assets/psrelay.ico `
  --add-data "psrelay/ui/web;psrelay/ui/web" `
  --collect-all webview `
  scripts/launch.py
# Optional: put a portable chiaki-ng next to PSRelay.exe so it is found automatically.
if (Test-Path "vendor/chiaki-ng") { Copy-Item -Recurse -Force "vendor/chiaki-ng" "dist/PSRelay/chiaki-ng" }
# PSRelay's own streaming engine (built by scripts/build_engine.sh in MSYS2).
if (Test-Path "vendor/engine") { Copy-Item -Recurse -Force "vendor/engine" "dist/PSRelay/engine" }
Write-Host "Built dist\PSRelay\PSRelay.exe"
