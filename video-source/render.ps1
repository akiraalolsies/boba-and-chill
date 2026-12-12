# Renders the Boba & Chill hero loops and encodes them with ffmpeg.
# Usage (from the website folder):  powershell -ExecutionPolicy Bypass -File .\video-source\render.ps1 [desktop|mobile|social|all]
param([string]$Kind = "all", [string]$FrameDir = "$env:TEMP\boba-frames")
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
Add-Type -Path (Join-Path $PSScriptRoot "BobaScene.cs") -ReferencedAssemblies System.Drawing
New-Item -ItemType Directory -Force (Join-Path $root "videos") | Out-Null
$kinds = if ($Kind -eq "all") { "desktop", "mobile", "social" } else { @($Kind) }
foreach ($k in $kinds) {
  $dir = Join-Path $FrameDir $k
  if (Test-Path $dir) { Remove-Item -Recurse -Force $dir }
  $sw = [Diagnostics.Stopwatch]::StartNew()
  [BobaScene]::Make($k, $dir)
  "$k frames rendered in $([int]$sw.Elapsed.TotalSeconds)s"
  $mp4 = Join-Path $root "videos\hero-$k.mp4"
  $crf = if ($k -eq "social") { 20 } else { 24 }
  ffmpeg -y -loglevel error -framerate 30 -i "$dir\f%04d.png" -c:v libx264 -preset slow -crf $crf -pix_fmt yuv420p -movflags +faststart -an $mp4
  if ($k -ne "social") {
    # Poster = a calm full-drink frame, shown instantly while the video loads (and instead of it with "reduce motion").
    ffmpeg -y -loglevel error -i "$dir\f0189.png" -q:v 80 (Join-Path $root "videos\hero-$k-poster.webp")
    ffmpeg -y -loglevel error -i "$dir\f0189.png" -q:v 4 (Join-Path $root "videos\hero-$k-poster.jpg")
  }
  "{0}: {1:N0} KB" -f $mp4, ((Get-Item $mp4).Length / 1KB)
}
