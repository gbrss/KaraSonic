#!/bin/sh
# Requiere Mono (mcs). Genera KaraSonic.exe para .NET Framework 4.x
cd "$(dirname "$0")"
# REFS: carpeta v4.8 de github.com/mono/reference-assemblies, para no usar funciones exclusivas de Mono
REFS="${REFS:-/tmp/refs/v4.8}"
mcs -nostdlib -noconfig -lib:"$REFS" -lib:"$REFS/Facades" -r:mscorlib.dll -r:System.dll -r:System.Core.dll -target:winexe -platform:anycpu -win32icon:icono.ico -resource:icono.png,icono.png -out:KaraSonic.exe \
  -r:System.Windows.Forms -r:System.Drawing -r:System.Web.Extensions -r:System.IO.Compression -r:System.IO.Compression.FileSystem \
  -resource:app.py,app.py -resource:motor.py,motor.py -resource:letras.py,letras.py -resource:movil.py,movil.py -resource:sala.py,sala.py -resource:static/movil.html,movil.html -resource:static/pantalla.html,pantalla.html \
  -resource:requirements.txt,requirements.txt -resource:static/index.html,index.html gui/Karaoke.cs gui/Dialogos.cs gui/Datos.cs
