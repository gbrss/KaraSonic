#!/bin/bash
# Instala la app, pulsa la actualización y confirma los diálogos de Android como lo haría una persona
P=cl.kadmiel.karasonic.app
(cd /tmp/web && python3 -m http.server 8000 >/dev/null 2>&1 &)
adb reverse tcp:8000 tcp:8000
adb install -g /tmp/app.apk | tee r/salida.txt
adb logcat -c
adb shell am start -W -n $P/.Principal >/dev/null
for i in $(seq 90); do adb shell run-as $P test -e files/registro.txt && break; sleep 1; done; sleep 8
version() { adb shell dumpsys package $P | grep -m1 versionName | tr -d ' \r'; }
# toca el botón cuyo texto coincide, si está en pantalla
tocar() {
  adb shell uiautomator dump /sdcard/u.xml >/dev/null 2>&1; adb shell cat /sdcard/u.xml > /tmp/u.xml
  c=$(python3 - "$1" <<'PY'
import re,sys
for n in re.findall(r'<node [^>]*>', open('/tmp/u.xml').read()):
    t = re.search(r' text="([^"]*)"', n)[1]
    if re.fullmatch(sys.argv[1], t, re.I):
        a,b,c,d = map(int, re.findall(r'\d+', re.search(r'bounds="([^"]*)"', n)[1])); print((a+c)//2, (b+d)//2); break
PY
)
  [ -n "$c" ] && echo "toco $1" >> r/salida.txt && adb shell input tap $c
}
echo "antes: $(version)" >> r/salida.txt
adb forward tcp:9222 localabstract:webview_devtools_remote_$(adb shell pidof $P | tr -d '\r')
node telefono/pruebas/pulsar.js >> r/salida.txt 2>&1
sleep 8; adb exec-out screencap -p > r/01-dialogo.png
tocar "settings" && { sleep 3; adb exec-out screencap -p > r/02-permiso.png; tocar "allow from this source"; sleep 2; for i in 1 2 3; do adb shell input keyevent 4; sleep 5; adb shell dumpsys window | grep mCurrentFocus | tee -a r/salida.txt | grep -q settings || break; done; }
adb exec-out screencap -p > r/03-confirmar.png
tocar "update|install"
sleep 20; adb exec-out screencap -p > r/04-despues.png
echo "despues: $(version)" >> r/salida.txt
adb shell am start -W -n $P/.Principal >/dev/null; sleep 20; adb exec-out screencap -p > r/05-reabierta.png
adb logcat -d | grep -iE "karasonic|AndroidRuntime|PackageInstaller" | tail -150 > r/logcat.txt
adb shell dumpsys window | grep mCurrentFocus >> r/salida.txt
pkill -f "http.server 8000"
true
