# Downloads aria2c.exe and ffmpeg.exe into vendor\ so the installer
# can bundle them. The end user never installs these separately.
$ErrorActionPreference = "Stop"
# Windows PowerShell 5.1 is painfully slow downloading large files
# with the progress bar on, and may default to old TLS.
$ProgressPreference = "SilentlyContinue"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$vendor = Join-Path $PSScriptRoot "vendor"
New-Item -ItemType Directory -Force -Path $vendor | Out-Null
$temp = Join-Path $env:TEMP "idmpro-vendor"
New-Item -ItemType Directory -Force -Path $temp | Out-Null

if (-not (Test-Path (Join-Path $vendor "aria2c.exe"))) {
    Write-Host "Downloading aria2 (official GitHub release)..."
    $zip = Join-Path $temp "aria2.zip"
    Invoke-WebRequest -UseBasicParsing -Uri "https://github.com/aria2/aria2/releases/download/release-1.37.0/aria2-1.37.0-win-64bit-build1.zip" -OutFile $zip
    Expand-Archive -Path $zip -DestinationPath $temp -Force
    $exe = Get-ChildItem -Path $temp -Recurse -Filter "aria2c.exe" | Select-Object -First 1
    if (-not $exe) { throw "aria2c.exe not found in the downloaded zip" }
    Copy-Item $exe.FullName (Join-Path $vendor "aria2c.exe") -Force
}

if (-not (Test-Path (Join-Path $vendor "ffmpeg.exe"))) {
    Write-Host "Downloading ffmpeg essentials (gyan.dev, linked from ffmpeg.org)..."
    $zip = Join-Path $temp "ffmpeg.zip"
    Invoke-WebRequest -UseBasicParsing -Uri "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip" -OutFile $zip
    Expand-Archive -Path $zip -DestinationPath $temp -Force
    $exe = Get-ChildItem -Path $temp -Recurse -Filter "ffmpeg.exe" | Select-Object -First 1
    if (-not $exe) { throw "ffmpeg.exe not found in the downloaded zip" }
    Copy-Item $exe.FullName (Join-Path $vendor "ffmpeg.exe") -Force
}

Write-Host "Vendor tools ready in $vendor"
Get-ChildItem $vendor
