# Renders all extra shots: product cups, sprites, step clips. Run from the website folder.
param([string]$Tmp = "$env:TEMP\boba-shots")
$root = Split-Path $PSScriptRoot -Parent
$b = "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
$scene = Join-Path $PSScriptRoot "bubble_tea_scene.py"; $shots = Join-Path $PSScriptRoot "shots.py"
New-Item -ItemType Directory -Force $Tmp, (Join-Path $root "images\3d"), (Join-Path $root "videos\steps") | Out-Null
function Shot($name, $out, $samples) { & $b -b --factory-startup --python $scene --python $shots -- mobile build $name $out $samples 2>&1 | Select-String "Traceback|Error:|SHOT DONE" | % { $_.Line } }
foreach ($c in "pink","orange","taro","matcha","caramel","sky") {
  Shot "cup-$c" "$Tmp\cup-$c.png" 64
  ffmpeg -y -loglevel error -i "$Tmp\cup-$c.png" -vf "crop=iw*0.62:ih:iw*0.19:0" -q:v 82 (Join-Path $root "images\3d\cup-$c.webp")
}
foreach ($s in "sprite-pearl","sprite-pop") { Shot $s "$Tmp\$s.png" 64; ffmpeg -y -loglevel error -i "$Tmp\$s.png" -vf "format=rgba,geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='if(lt(alpha(X,Y),40),0,alpha(X,Y))',crop=150:150:53:53" -q:v 88 (Join-Path $root "images\3d\$s.webp") }
foreach ($s in "tea","pearls","topping","shake","seal") {
  $d = Join-Path $Tmp $s; if (Test-Path $d) { Remove-Item -Recurse -Force $d }; New-Item -ItemType Directory $d | Out-Null
  Shot $s $d 48
  $first = (Get-ChildItem $d -Filter *.png | Sort Name | Select -First 1).BaseName.Substring(1)
  ffmpeg -y -loglevel error -framerate 30 -start_number ([int]$first) -i "$d\f%04d.png" -vf "setsar=1,format=yuv420p" -c:v libx264 -preset slow -crf 27 -movflags +faststart -an (Join-Path $root "videos\steps\$s.mp4")
  $mid = Get-ChildItem $d -Filter *.png | Sort Name | Select -Last 1
  ffmpeg -y -loglevel error -i $mid.FullName -q:v 78 (Join-Path $root "videos\steps\$s.webp")
  "{0}: {1:N0} KB" -f $s, ((Get-Item (Join-Path $root "videos\steps\$s.mp4")).Length/1KB)
}
"ALL SHOTS DONE"
