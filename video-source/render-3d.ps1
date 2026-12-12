# Renders the realistic 3D hero loop in Blender and encodes a seamless, compressed MP4 + poster.
# Usage (from the website folder):  powershell -ExecutionPolicy Bypass -File .\video-source\render-3d.ps1 [desktop|mobile|all] [samples]
param([string]$Kind = "all", [int]$Samples = 96, [string]$FrameDir = "$env:TEMP\boba-3d-frames")
$ErrorActionPreference = "Continue"
$root = Split-Path $PSScriptRoot -Parent
$blender = "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
$scene = Join-Path $PSScriptRoot "bubble_tea_scene.py"
New-Item -ItemType Directory -Force (Join-Path $root "videos") | Out-Null
$kinds = if ($Kind -eq "all") { "desktop", "mobile" } else { @($Kind) }
foreach ($k in $kinds) {
  $dir = Join-Path $FrameDir $k
  New-Item -ItemType Directory -Force $dir | Out-Null
  $sw = [Diagnostics.Stopwatch]::StartNew()
  & $blender -b --factory-startup --python $scene -- $k anim $dir $Samples 2>&1 | Select-String "Saved|Error|Traceback" | ForEach-Object { $_.Line }
  "$k rendered in $([int]$sw.Elapsed.TotalMinutes) min"
  # 228 frames: play 19-228 and cross-fade the last 18 into frames 1-18, so the loop has no visible jump.
  $mp4 = Join-Path $root "videos\hero3d-$k.mp4"
  $fc = "[0:v]setsar=1,split[a][b];[a]trim=end_frame=192,setpts=PTS-STARTPTS[a1];[b]trim=start_frame=192,setpts=PTS-STARTPTS[a2];" +
        "[1:v]setsar=1,trim=end_frame=18,setpts=PTS-STARTPTS[b0];[a2][b0]blend=all_expr='A*(1-N/18)+B*(N/18)'[x];[a1][x]concat=n=2:v=1,format=yuv420p[out]"
  ffmpeg -y -loglevel error -framerate 30 -start_number 19 -i "$dir\f%04d.png" -framerate 30 -start_number 1 -i "$dir\f%04d.png" `
    -filter_complex $fc -map "[out]" -frames:v 210 -c:v libx264 -preset slow -crf 25 -movflags +faststart -an $mp4
  ffmpeg -y -loglevel error -i "$dir\f0200.png" -q:v 80 (Join-Path $root "videos\hero3d-$k-poster.webp")
  ffmpeg -y -loglevel error -i "$dir\f0200.png" -q:v 4 (Join-Path $root "videos\hero3d-$k-poster.jpg")
  "{0}: {1:N0} KB" -f $mp4, ((Get-Item $mp4).Length / 1KB)
}
"ALL DONE"
