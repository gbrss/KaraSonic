#!/bin/sh
# Genera release/KaraSonicRemoto.apk. Necesita aapt, dalvik-exchange, zipalign, apksigner y android.jar.
# La clave de firma NO va en el repositorio:  CLAVE=ruta.jks CLAVE_PASS=... sh android/compilar.sh
set -e
cd "$(dirname "$0")"
JAR="${ANDROID_JAR:-/usr/lib/android-sdk/platforms/android-23/android.jar}"
T=$(mktemp -d)
mkdir "$T/clases"
javac -nowarn --release 8 -cp "$JAR" -d "$T/clases" java/cl/kadmiel/karasonic/*.java
dalvik-exchange --dex --min-sdk-version=24 --output="$T/classes.dex" "$T/clases"
aapt package -f -M AndroidManifest.xml -S res -I "$JAR" -F "$T/sin-firmar.apk"
(cd "$T" && aapt add sin-firmar.apk classes.dex >/dev/null)
zipalign -f 4 "$T/sin-firmar.apk" "$T/alineado.apk"
apksigner sign --ks "$CLAVE" --ks-pass env:CLAVE_PASS --out ../release/KaraSonicRemoto.apk "$T/alineado.apk"
rm -rf "$T" ../release/KaraSonicRemoto.apk.idsig
