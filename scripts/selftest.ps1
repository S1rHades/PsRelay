# Startup check for a built PSRelay, run the way a real user gets it: every
# file carries the "downloaded from the internet" mark (Zone.Identifier,
# ZoneId=3), as Windows Explorer adds when extracting a downloaded zip.
#
#   1. With PSRelay's unblock step turned off, record whether .NET refuses to
#      load (this reproduces the v1.0/v1.1 startup crash; informational).
#   2. With it on, the window backend (.NET + WinForms + WebView2 bindings)
#      and SDL must load: exit code 0, or this script fails.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$exe = Resolve-Path "dist/PSRelay/PSRelay.exe"
$report = Join-Path $env:APPDATA "PSRelay/self-test.txt"

function Mark-AsDownloaded {
  Get-ChildItem -Recurse -File "dist/PSRelay" | ForEach-Object {
    Set-Content -Path $_.FullName -Stream Zone.Identifier -Value "[ZoneTransfer]`r`nZoneId=3"
  }
}

function Run-SelfTest($skipUnblock) {
  if (Test-Path $report) { Remove-Item $report }
  $env:PSRELAY_SKIP_UNBLOCK = $skipUnblock
  $p = Start-Process -FilePath $exe -ArgumentList "--self-test" -Wait -PassThru
  $env:PSRELAY_SKIP_UNBLOCK = ""
  if (Test-Path $report) { Get-Content $report | Write-Host }
  return $p.ExitCode
}

Mark-AsDownloaded
$code = Run-SelfTest "1"
if ($code -ne 0) { Write-Host "Reproduced: with the download mark and no unblock, startup fails (exit $code)." }
else { Write-Host "Note: with the download mark and no unblock, startup still worked on this machine." }

Mark-AsDownloaded
$code = Run-SelfTest "0"
if ($code -ne 0) { throw "PSRelay self-test failed (exit $code) on a downloaded-style build." }
$left = @(Get-ChildItem -Recurse -File "dist/PSRelay" | Where-Object { Get-Item -Path $_.FullName -Stream Zone.Identifier -ErrorAction SilentlyContinue })
Write-Host "Self-test passed; files still marked afterwards: $($left.Count)"
