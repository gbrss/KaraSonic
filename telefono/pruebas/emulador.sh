#!/bin/bash
# Lo ejecuta .github/workflows/telefono-prueba.yml con el emulador ya encendido
P=cl.kadmiel.karasonic.app
adb logcat -c; adb install -g /tmp/app.apk | tee r/instalar.txt
adb shell am start -W -n $P/.Principal | tee -a r/instalar.txt
sleep 6; adb exec-out screencap -p > r/01-abriendo.png
for i in $(seq 60); do adb shell run-as $P test -e files/registro.txt && break; sleep 1; done
adb push /tmp/Prueba.mp4 /data/local/tmp/ >/dev/null
adb shell run-as $P mkdir -p files/datos/importar
adb shell "cat /data/local/tmp/Prueba.mp4 | run-as $P sh -c 'cat > files/datos/importar/Prueba.mp4'"
sleep 5
adb forward tcp:9222 localabstract:webview_devtools_remote_$(adb shell pidof $P | tr -d '\r')
NODE_PATH=r-node/node_modules timeout 2400 node telefono/pruebas/emulador.js 2>&1 | tee r/salida.txt
adb exec-out screencap -p > r/99-final.png
adb shell run-as $P cat files/registro.txt > r/registro.txt
adb shell dumpsys notification --noredact | grep -A12 $P | head -60 > r/notificaciones.txt
adb logcat -d | grep -iE "karasonic|AndroidRuntime|avc.*denied|lowmemory|python|ffmpeg" | tail -300 > r/logcat.txt
true
