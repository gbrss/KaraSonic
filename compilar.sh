#!/bin/sh
# Requiere Mono (mcs). Genera KaraSonic.exe para .NET Framework 4.x
cd "$(dirname "$0")"
# REFS: carpeta v4.8 de github.com/mono/reference-assemblies, para no usar funciones exclusivas de Mono
REFS="${REFS:-/tmp/refs/v4.8}"
W=gui/webview2
mcs -nostdlib -noconfig -lib:"$REFS" -lib:"$REFS/Facades" -r:mscorlib.dll -r:System.dll -r:System.Core.dll -target:winexe -platform:anycpu -win32icon:icono.ico -out:KaraSonic.exe \
  -r:System.Windows.Forms -r:System.Drawing -r:System.Web.Extensions -r:System.IO.Compression -r:System.IO.Compression.FileSystem \
  -r:$W/Microsoft.Web.WebView2.Core.dll -r:$W/Microsoft.Web.WebView2.WinForms.dll \
  $(for r in app.py pc.py motor.py letras.py movil.py sala.py fondos.py rapida.py comunidad.py requirements.txt icono.png static/pc.html static/movil.html static/pantalla.html \
      $W/Microsoft.Web.WebView2.Core.dll $W/Microsoft.Web.WebView2.WinForms.dll $W/WebView2Loader.dll; do echo "-resource:$r,$(basename $r)"; done) \
  gui/Karaoke.cs gui/Motor.cs gui/Datos.cs
