# Lo ejecuta .github/workflows/pc-prueba.yml: usa KaraSonic.exe como lo haría una persona
New-Item -ItemType Directory -Force r, C:\ks | Out-Null
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -Namespace W -Name U -MemberDefinition '[DllImport("user32.dll")] public static extern bool SetProcessDPIAware();'
[W.U]::SetProcessDPIAware() | Out-Null
function Anotar($t) { "$(Get-Date -Format HH:mm:ss) $t" | Tee-Object -Append r/salida.txt }
function Foto($n) {
  $b = [System.Windows.Forms.SystemInformation]::VirtualScreen; $i = New-Object System.Drawing.Bitmap $b.Width, $b.Height
  $g = [System.Drawing.Graphics]::FromImage($i); $g.CopyFromScreen($b.X, $b.Y, 0, 0, $i.Size); $i.Save("$PWD\r\$n.png"); $g.Dispose(); $i.Dispose()
}
try { Set-DisplayResolution -Width 1920 -Height 1080 -Force } catch { Anotar "sin cambiar la resolución: $_" }
# Escala del 125 %, como en muchos notebooks y pantallas Full HD
Add-Type -Namespace W -Name E -MemberDefinition '[DllImport("user32.dll")] public static extern bool SystemParametersInfo(int a, int b, IntPtr c, int d);'
Anotar "escala: $([W.E]::SystemParametersInfo(0x9F, 1, [IntPtr]::Zero, 1))"; Start-Sleep 3
Copy-Item KaraSonic.exe C:\ks\
$p = Start-Process C:\ks\KaraSonic.exe -PassThru
Start-Sleep 8; Foto '00-inicio'
for ($i = 0; $i -lt 200; $i++) {
  if ($i -eq 12) { Foto '01-instalando' }
  if ($p.HasExited) { Anotar 'EL PROGRAMA SE CERRÓ'; break }
  try { if ((Invoke-RestMethod http://127.0.0.1:9222/json) | Where-Object url -like 'http://127.0.0.1*') { break } } catch { }
  Start-Sleep 5
}
Anotar "abierto tras $($i * 5) s"; Start-Sleep 5; Foto '02-abierto'
$ff = 'C:\ks\KaraSonic\bin\ffmpeg.exe'
Invoke-WebRequest https://github.com/k2-fsa/sherpa-onnx/releases/download/source-separation-models/audio_example.wav -OutFile C:\ks\voz.wav
& $ff -v error -i C:\ks\voz.wav -f lavfi -i testsrc2=s=1280x720:r=25 -t 30 -shortest -c:v libx264 -pix_fmt yuv420p -c:a aac 'C:\ks\Canción de prueba.mp4'
node pruebas/pc.js 1 2>&1 | Tee-Object -Append r/salida.txt; Foto '10-editor-escritorio'
node pruebas/pc.js 2 2>&1 | Tee-Object -Append r/salida.txt; Start-Sleep 6; Foto '11-cantando'
# Cierra la pantalla de cantar con el mouse, en el botón de la esquina
Add-Type -Namespace W -Name M -MemberDefinition '[DllImport("user32.dll")] public static extern void mouse_event(int f, int x, int y, int d, int e);'
$m = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
foreach ($x in 400, 300, 200, 90) { [System.Windows.Forms.Cursor]::Position = New-Object System.Drawing.Point ($m.Right - $x), 57; Start-Sleep -Milliseconds 300 }
Start-Sleep -Milliseconds 500; Foto '12-boton-cerrar'
[W.M]::mouse_event(2, 0, 0, 0, 0); [W.M]::mouse_event(4, 0, 0, 0, 0); Start-Sleep 3; Foto '12-tras-cerrar'
Set-Clipboard 'https://youtu.be/dQw4w9WgXcQ'; Start-Sleep 3
node pruebas/pc.js 3 2>&1 | Tee-Object -Append r/salida.txt; Foto '13-final'
Start-Sleep 6
Anotar "programa cerrado: $($p.HasExited); python abiertos: $(@(Get-Process python -ErrorAction SilentlyContinue).Count)"
$t = Get-Date; $p = Start-Process C:\ks\KaraSonic.exe -PassThru
for ($i = 0; $i -lt 60; $i++) { try { if ((Invoke-RestMethod http://127.0.0.1:9222/json) | Where-Object url -like 'http://127.0.0.1*') { break } } catch { }; Start-Sleep 1 }
Anotar "segunda apertura: $([int]((Get-Date) - $t).TotalSeconds) s"; Start-Sleep 4; Foto '14-reabierto'
node pruebas/pc.js 4 2>&1 | Tee-Object -Append r/salida.txt
Start-Sleep 25; Foto '15-actualizado'; node pruebas/pc.js 5 2>&1 | Tee-Object -Append r/salida.txt
Anotar "exe: $((Get-Item C:\ks\KaraSonic.exe).VersionInfo.FileVersion)"
Get-Process KaraSonic -ErrorAction SilentlyContinue | Stop-Process -Force

Get-Content C:\ks\KaraSonic\registro.txt -Tail 60 -ErrorAction SilentlyContinue > r/registro.txt
Copy-Item C:\ks\error.txt r/ -ErrorAction SilentlyContinue
exit 0
