# Downloads the pinned chiaki-ng Windows build into vendor/chiaki-ng so
# build.ps1 can ship it inside PSRelay (users never install it separately).
#
# chiaki-ng is AGPL-3.0, like PSRelay. Its LICENSE and a link to the exact
# source are copied next to it, which is what the licence asks of us.
param([string]$Version = $(if ($env:CHIAKI_NG_VERSION) { $env:CHIAKI_NG_VERSION } else { "1.10.1" }))
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$repo = "streetpea/chiaki-ng"

$rel = $null
foreach ($tag in @("v$Version", $Version)) {
  try { $rel = gh api "repos/$repo/releases/tags/$tag" | ConvertFrom-Json; break } catch { }
}
if (-not $rel) { throw "chiaki-ng release $Version not found on GitHub" }
Write-Host "chiaki-ng $($rel.tag_name) assets:"
$rel.assets | ForEach-Object { Write-Host "  $($_.name)  ($([math]::Round($_.size / 1MB, 1)) MB)" }

# Prefer a portable Windows x64 zip; skip debug/symbol packages.
$asset = $rel.assets | Where-Object {
  $_.name -match '(?i)win' -and $_.name -match '(?i)\.zip$' -and $_.name -notmatch '(?i)debug|symbol|pdb|arm'
} | Sort-Object { if ($_.name -match '(?i)portable') { 0 } else { 1 } } | Select-Object -First 1
if (-not $asset) { throw "No Windows zip among the chiaki-ng $($rel.tag_name) assets listed above" }
Write-Host "Using $($asset.name)"

$tmp = Join-Path $env:RUNNER_TEMP "chiaki-ng-dl"
if (-not $env:RUNNER_TEMP) { $tmp = Join-Path ([IO.Path]::GetTempPath()) "chiaki-ng-dl" }
Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $tmp | Out-Null
gh release download $rel.tag_name --repo $repo --pattern $asset.name --dir $tmp
Expand-Archive -Path (Join-Path $tmp $asset.name) -DestinationPath (Join-Path $tmp "x") -Force

$exe = Get-ChildItem -Recurse -File (Join-Path $tmp "x") | Where-Object { $_.Name -in @("chiaki.exe", "chiaki-ng.exe") } | Select-Object -First 1
if (-not $exe) { throw "chiaki.exe not found inside $($asset.name)" }
$dest = "vendor/chiaki-ng"
Remove-Item -Recurse -Force $dest -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $dest | Out-Null
Copy-Item -Recurse -Path (Join-Path $exe.DirectoryName "*") -Destination $dest

# The licence file's name varies (LICENSE, COPYING...). Take the first that exists.
$licence = $null
foreach ($name in @("LICENSE", "COPYING", "LICENSE.txt", "LICENSE.md", "COPYING.txt")) {
  $text = gh api "repos/$repo/contents/$($name)?ref=$($rel.tag_name)" -H "Accept: application/vnd.github.raw" 2>$null
  if ($LASTEXITCODE -eq 0 -and $text) { $licence = $name; $text | Set-Content -Encoding utf8 "$dest/LICENSE-chiaki-ng.txt"; break }
}
$global:LASTEXITCODE = 0
if ($licence) { Write-Host "Copied chiaki-ng licence ($licence)" }
else { Write-Host "No licence file found by name; SOURCE.txt links to the licence instead" }
@"
chiaki-ng $($rel.tag_name), bundled unmodified with PSRelay.
License: GNU AGPL-3.0 (see LICENSE-chiaki-ng.txt, or https://www.gnu.org/licenses/agpl-3.0.html).
Source code for this exact version: https://github.com/$repo/tree/$($rel.tag_name)
Release: https://github.com/$repo/releases/tag/$($rel.tag_name)
"@ | Set-Content -Encoding utf8 "$dest/SOURCE.txt"
Write-Host "chiaki-ng ready in $dest ($((Get-ChildItem -Recurse -File $dest).Count) files)"
