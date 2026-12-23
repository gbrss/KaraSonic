# Foto del aviso de Windows con KaraSonic minimizado, y de vuelta a la ventana
Add-Type -Namespace W -Name D -MemberDefinition '[DllImport("user32.dll")] public static extern bool SetProcessDPIAware();'
[W.D]::SetProcessDPIAware() | Out-Null
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -Namespace W -Name V -MemberDefinition '[DllImport("user32.dll")] public static extern bool ShowWindow(System.IntPtr h, int c); [DllImport("user32.dll")] public static extern bool SetForegroundWindow(System.IntPtr h);'
Start-Sleep 2
$b = [System.Windows.Forms.SystemInformation]::VirtualScreen; $i = New-Object System.Drawing.Bitmap 1920, 1080
[System.Drawing.Graphics]::FromImage($i).CopyFromScreen(0, 0, 0, 0, $i.Size); $i.Save("$PWD\r\04-aviso.png")
Get-Content C:\ks\KaraSonic\registro.txt -Encoding UTF8 | Select-String 'Aviso de Windows|Suspensi'
$h = (Get-Process KaraSonic).MainWindowHandle
[W.V]::ShowWindow($h, 9) | Out-Null; [W.V]::SetForegroundWindow($h) | Out-Null
