<div align="center">

<img src="docs/icon.png" alt="KaraSonic" width="128" height="128" />

# KaraSonic

**Tu karaoke, hecho en tu PC o en tu Android.**
Pega un enlace de YouTube y obtén un video karaoke: sin la voz, con la letra que se va coloreando y con el video original o un fondo animado.

[![Versión](https://img.shields.io/badge/versi%C3%B3n-2.14-8b5cf6?style=for-the-badge)](release/KaraSonic.exe)
[![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011%20x64-4f46e5?style=for-the-badge)](#requisitos)
[![Android](https://img.shields.io/badge/Android-10%2B-22c55e?style=for-the-badge&logo=android&logoColor=white)](#-karasonic-para-android)
[![C#](https://img.shields.io/badge/C%23-WebView2-2dd4bf?style=for-the-badge)](#cómo-funciona)
[![Python](https://img.shields.io/badge/motor-Python-f59e0b?style=for-the-badge&logo=python&logoColor=white)](#cómo-funciona)
[![Licencia](https://img.shields.io/badge/licencia-GPL--3.0-64748b?style=for-the-badge)](LICENSE)

**[Descargar para Windows](release/KaraSonic.exe)** · **[Linux](#-linux)** · **[Android](https://github.com/gbrss/KaraSonic/raw/apk/KaraSonic.apk)** · **[Remoto](release/KaraSonicRemoto.apk)** · **[Página del proyecto](https://kadmiel.cl/KaraSonic)**

<img src="docs/banner.jpg" alt="KaraSonic: tu karaoke, hecho en tu PC" width="100%" />

<br /><br />

<img src="docs/hero.webp" alt="Video karaoke hecho con KaraSonic" width="640" />

<sub>Video creado con el propio KaraSonic · letra de ejemplo</sub>

</div>

---


## Tabla de contenidos

- [Lo nuevo](#-lo-nuevo)
- [Pantallas y efectos](#-pantallas-y-efectos)
- [Hasta 4 voces](#-hasta-4-voces)
- [Comunidad](#-comunidad)
- [Funciones](#funciones)
- [Capturas](#capturas)
- [Requisitos](#requisitos)
- [Instalación](#instalación)
- [Linux](#-linux)
- [Desinstalar](#desinstalar)
- [Uso](#uso)
- [Cómo funciona](#cómo-funciona)
- [Estructura del repositorio](#estructura-del-repositorio)
- [Compilar](#compilar)
- [Preguntas frecuentes](#preguntas-frecuentes)
- [KaraSonic para Android](#-karasonic-para-android)
- [Usarlo desde el celular](#-usarlo-desde-el-celular)
- [Aviso legal](#aviso-legal)
- [Licencia](#licencia)
- [Créditos](#créditos)

## 🆕 Lo nuevo

- **Comunidad**: usa canciones que otros ya sincronizaron, comparte las tuyas y respalda tu trabajo.
- **Hasta 4 voces**, cada una con su nombre y color, y líneas que cantan todos.
- **8 pantallas animadas**, imagen propia, efectos y dibujo de la música.
- **Linux**, instalable con un solo comando.
- **Interfaz renovada**: crear, canciones y editor en pantallas separadas.
- **Búsqueda en YouTube** con reproductor para escuchar antes de elegir.
- **KaraSonic para Android**, que trabaja sin PC, y **KaraSonic Remoto** para controlar el PC desde el celular.

## 🌈 Pantallas y efectos

En el editor, **✨ Pantallas y efectos** arma el fondo: video original, una de las 8 pantallas animadas o tu propia imagen con movimiento.

<div align="center">
<img src="docs/escenas.jpg" alt="Las ocho pantallas animadas" width="100%" />
<sub>Synthwave · Escenario · Túnel de neón · Mar profundo · Luces de ciudad · Noche estrellada · Aurora · Brasas</sub>
</div>

- **Efectos** (hasta 4 a la vez): destellos, confeti, nieve, lluvia, burbujas, corazones, notas musicales y luciérnagas.
- **Dibujo de la música:** onda, barras o línea que se mueven con la canción.
- **Oscurecer el fondo** para que la letra se lea mejor.

Disponible en la versión de PC (Windows y Linux).

## 👥 Hasta 4 voces

<div align="center">
<img src="docs/voces.webp" alt="Video karaoke a cuatro voces" width="640" />
</div>

1. Pulsa **Voces** sobre la letra.
2. Escribe los nombres; con **+** agregas la tercera y la cuarta voz, y el círculo cambia el color.
3. En cada línea elige quién canta, o **Todos**.
4. Crea el video: cada línea sale con el color y el nombre de quien la canta.

## 🌎 Comunidad

En **Comunidad** encuentras canciones que otra persona ya sincronizó. Eliges una y KaraSonic prepara el audio en tu equipo con esa letra, esas voces y ese estilo, sin que tengas que corregir nada.

- **Sin cuenta** puedes buscar y usar canciones. Con tu cuenta de Google puedes además votar, guardar, compartir y respaldar.
- **Una ficha por canción:** si hay varias versiones, se ordenan por votos y uso. Las mejoras dan crédito a la versión original.
- **Varias de una vez:** «Compartir mis canciones» sube las que elijas en segundo plano, y si quieres, cada canción se comparte sola al crear su video.
- **Respaldo privado** de letras, tiempos y estilos, con versiones anteriores. Viene apagado.
- **Nunca se suben audio ni video**, y el texto de la letra solo si la canción es tuya. Más detalles en [Privacidad](PRIVACIDAD.md).

También está en la web: **[karasonic.kadmiel.cl](https://karasonic.kadmiel.cl)**. Disponible en la versión de PC (Windows y Linux).

## Funciones

| | Función | Detalle |
|---|---|---|
| 🎤 | **Quita la voz** | Separación con IA (Demucs), usando la tarjeta NVIDIA o el procesador. |
| 📝 | **Letra sincronizada** | Elige entre subtítulos del canal, LRCLIB, transcripción (Whisper), subtítulos automáticos o tu letra pegada. |
| 🖼️ | **Miniatura** | Al pegar el enlace muestra la miniatura y el título del video. |
| ✏️ | **Editor de letra** | Corrige cada línea y su tiempo al lado del video. Todo se guarda solo. |
| 🌈 | **Pantallas y efectos** | Video original, 8 pantallas animadas o tu propia imagen, con hasta 4 efectos (confeti, nieve, notas, destellos…) y el dibujo de la música. En PC (Windows y Linux). |
| 🎚️ | **Voz guía y ajuste** | Deja la voz a bajo volumen y adelanta o atrasa la letra. |
| 📋 | **Portapapeles** | Si copias un enlace de YouTube, se pega solo. También puedes arrastrar archivos a la ventana. |
| 📁 | **Archivos propios** | También acepta audio y video de tu PC. |
| 🗂️ | **Mis canciones** | Tus temas con miniatura, buscador y filtros, listos para cantar o editar. |
| 🎧 | **Pista en MP3** | Guarda la canción sin voz como MP3, en el tono elegido. |
| 🎼 | **Cambio de tono** | Sube o baja hasta 6 semitonos sin cambiar la velocidad. |
| ⏱️ | **Sincronizar a mano** | Marca cada línea con la barra espaciadora mientras suena. |
| ➕ | **Añadir frases** | Escribe la línea que falta sin tiempo, o márcala mientras suena con **+ Línea**. |
| 📱 | **Desde el celular** | Manda enlaces y mira el video desde tu Android, por la red de tu casa. |
| 🔁 | **Cola de canciones** | Prepara varios enlaces o una playlist mientras editas otra. Si cierras, sigue al volver a abrir. |
| 🎙️ | **Cantar** | Pantalla completa con cola, en el segundo monitor o televisor si hay uno. Se cierra con **Esc** o con el botón que aparece al mover el mouse. |
| 🔍 | **Buscar en YouTube** | Escribe el nombre de la canción, escucha los resultados y elige. |
| 👥 | **Hasta 4 voces** | Pon nombre y color a cada cantante y marca quién canta cada línea, o «Todos». |
| 📲 | **Video vertical** | Para Shorts, Reels o TikTok. |
| ✨ | **1080p** | Opcional, al crear el video. |
| 🔔 | **Avisos** | Notificación de Windows al terminar, y el PC no se suspende mientras procesa. |
| ⌨️ | **Teclado** | Muévete entre tus canciones con las flechas; Espacio canta y Enter edita. |
| 🔢 | **Cuenta regresiva** | Tres puntos avisan cuándo entrar tras la introducción o un solo. |
| ↩️ | **Deshacer** | Vuelve atrás tras cambiar la fuente, sincronizar, añadir o importar. |
| 💾 | **Exportar e importar** | Guarda o carga la letra en `.lrc`. |
| 👀 | **Vista previa en vivo** | Escucha la pista sin voz con la letra encima, y ve al instante cada cambio de estilo. |
| 🎨 | **Estilo de la letra** | Color, tamaño y posición. |
| ⛔ | **Cancelar** | Detiene la preparación o la creación del video. |
| 📊 | **Avance visible** | Paso actual y porcentaje mientras procesa. |
| 🔄 | **Actualizaciones** | KaraSonic busca versiones nuevas solo, al abrir y cada hora, y te avisa. Tú decides cuándo instalarlas. El descargador de YouTube se renueva con un botón. |
| 📦 | **Portátil** | Un solo `.exe`; todo lo demás se descarga dentro de su carpeta. |

## Capturas

<div align="center">

<img src="docs/editor.jpg" alt="Editor con video, letra a cuatro voces y estilo" width="100%" />

| <img src="docs/pantallas.jpg" alt="Pantallas y efectos" /> | <img src="docs/canciones.jpg" alt="Mis canciones" /> |
|:---:|:---:|
| **Pantallas y efectos** | **Mis canciones** |

<img src="docs/crear.jpg" alt="Crear: pega un enlace o busca por nombre" width="720" />

<sub>Capturas de ejemplo con letra inventada.</sub>

</div>

## Requisitos

- Windows 10 u 11 de 64 bits, con .NET Framework 4.6.2 o superior y WebView2. Ambos suelen venir con Windows; si falta WebView2, KaraSonic lo instala.
- Varios GB libres e internet.
- Opcional: tarjeta NVIDIA con su driver. Pensado para una GTX 750 Ti; sin memoria suficiente, usa el procesador.

## Instalación

1. Descarga [`KaraSonic.exe`](release/KaraSonic.exe) y ponlo en su propia carpeta, por ejemplo `C:\KaraSonic`.
2. Ábrelo. La primera vez descarga Python, FFmpeg, Deno, las librerías y los modelos de IA dentro de `KaraSonic`.
3. Cuando aparezca **¿Qué cantamos hoy?**, ya puedes usarlo.

> Como el ejecutable no está firmado, Windows puede mostrar una advertencia: *Más información → Ejecutar de todas formas*.

Para llevarlo a otro PC, copia la carpeta completa. Para desinstalarlo, bórrala.

## 🐧 Linux

Ubuntu 22.04 o superior, Linux Mint, Debian, Fedora, Arch y derivadas (64 bits). En una terminal:

```bash
curl -fsSL https://raw.githubusercontent.com/gbrss/KaraSonic/main/linux/instalar.sh | bash
```

Instala todo en `~/KaraSonic` y lo agrega al menú de aplicaciones. Pide la clave solo si falta algún programa del sistema.
Con tarjeta NVIDIA la usa para quitar la voz; sin ella trabaja con el procesador. Se actualiza desde **Ajustes**
y se quita con `~/KaraSonic/desinstalar.sh`.
## Desinstalar

- **Windows:** cierra KaraSonic y borra su carpeta. Ahí están el programa, las herramientas, los modelos y tus canciones; si quieres conservar algún video, cópialo antes.
- **Linux:** ejecuta `~/KaraSonic/desinstalar.sh`.

## Uso

1. En **Crear**, copia un enlace de YouTube (se pega solo), elige un archivo o arrástralo a la ventana, y pulsa **Preparar canción**.
2. Ábrela y revisa la letra junto al video. Pulsa un tiempo para oír desde ahí; si va corrida, usa **Sincronizar**.
3. Con **✨ Pantallas y efectos** arma el fondo a tu gusto. Elige color, tamaño, posición, voz guía y tono: la **Vista previa** cambia al instante.
4. Pulsa **Crear video** y luego **Cantar**. **Esc** cierra la pantalla completa.
5. En **Canciones** están todas las que ya preparaste.

Los videos quedan en `KaraSonic\motor\trabajos`.

## Cómo funciona

```
Enlace ─► yt-dlp (video) ─► FFmpeg (audio) ─► Demucs (voz / pista)
      ─► Whisper (tiempos por palabra) + letra (canal, LRCLIB, Whisper, automáticos o propia)
      ─► subtítulos ASS ─► FFmpeg ─► karaoke.mp4
```

La ventana es de C# y muestra con WebView2 la interfaz (`static/pc.html`) que sirve un motor en Python, que corre solo en tu equipo (`127.0.0.1`).

## Estructura del repositorio

```
.
├── gui/Karaoke.cs    Ventana de Windows
├── gui/Motor.cs      Instalación, motor y actualizaciones
├── gui/webview2/     Librerías de WebView2 (Microsoft)
├── static/pc.html    Interfaz del programa
├── pc.py             Motor del programa: cola, vista previa y pantalla
├── app.py            Base común con Android
├── motor.py          Descarga, voz, transcripción y video
├── letras.py         LRCLIB, sincronización, voces y subtítulos
├── fondos.py         Pantallas animadas y efectos
├── rapida.py         Voz fuera por partes, para oír de inmediato
├── comunidad.py      Cuenta, respaldo y preparaciones compartidas
├── comunidad/        Sitio y API de la comunidad
├── linux/            Instalador y empaquetado para Linux
├── telefono/         App de Android
├── sala.py, movil.py Pantalla para cantar y control desde el celular
├── pruebas/          Prueba completa en un Windows de GitHub Actions
├── icono.py          Genera el ícono
├── compilar.sh       Compilación
├── docs/             Imágenes
└── release/          Ejecutable
```

## Compilar

Con [Mono](https://www.mono-project.com/) (`mcs`) y los ensamblados de referencia de .NET Framework 4.8:

```bash
git clone https://github.com/mono/reference-assemblies refs
REFS="$PWD/refs/v4.8" sh compilar.sh
```

El ícono se regenera con `python icono.py` (requiere `cairocffi` y `Pillow`).

## Publicar una versión

1. Sube el número en `Version` (`gui/Karaoke.cs`).
2. Ejecuta `sh publicar.sh "Qué cambió"` y haz `git push`.

**Ajustes → Actualizaciones** lee `release/version.json` y verifica la descarga con SHA-256.

## Preguntas frecuentes

**La letra salió con errores.**
Si dice *transcrita automáticamente*, no había letra publicada. En grabaciones en vivo conviene revisarla.

**Falla la descarga de YouTube.**
YouTube cambia seguido. En **Ajustes**, pulsa **Actualizar** en *Descargador de YouTube* y vuelve a intentarlo.

**Algo se rompió.**
Revisa `error.txt` y `KaraSonic\registro.txt`, y abre un *issue*.

## Aviso legal

KaraSonic es para uso personal. Las condiciones de YouTube no permiten descargar contenido, y las canciones, letras y videos pertenecen a sus titulares. No publiques ni vendas los videos sin autorización. La licencia MIT cubre solo el código de este repositorio.

## Licencia

Copyright © 2026 Kadmiel Software.

KaraSonic es software libre bajo la [GNU GPL 3.0](LICENSE) o, si lo prefieres, cualquier versión posterior. Puedes usarlo, estudiarlo, modificarlo y compartirlo. Si distribuyes una versión modificada, tiene que seguir siendo libre y con su código disponible.

Hasta la versión 2.9 del PC, el código se publicó con licencia MIT.

Qué datos usa y con qué servicios se conecta: [Privacidad](PRIVACIDAD.md).

## Créditos

[Demucs](https://github.com/facebookresearch/demucs) · [Ultimate Vocal Remover](https://github.com/Anjok07/ultimatevocalremovergui) (modelo del modo rápido, de Anjok07 y aufr33) · [WebView2](https://developer.microsoft.com/microsoft-edge/webview2/) · [faster-whisper](https://github.com/SYSTRAN/faster-whisper) · [yt-dlp](https://github.com/yt-dlp/yt-dlp) · [FFmpeg](https://ffmpeg.org/) · [Deno](https://deno.com/) · [LRCLIB](https://lrclib.net/)

---

<div align="center">

Hecho en Chile 🇨🇱 por **[Kadmiel](https://kadmiel.cl)**

</div>

## 🤖 KaraSonic para Android

Hace todo dentro del teléfono, sin PC: descarga de YouTube, quita la voz, busca y sincroniza la letra y crea el video.

1. Descarga [KaraSonic.apk](https://github.com/gbrss/KaraSonic/raw/apk/KaraSonic.apk) (Android 10 o superior, 64 bits, unos 3 GB libres) y permite instalar apps de origen desconocido.
2. En YouTube, pulsa **Compartir → KaraSonic**, o pega el enlace de un video o de una playlist.
3. Puedes usar otras apps mientras trabaja: el avance aparece en las notificaciones, y si se interrumpe sigue donde quedó.

| Se descarga una vez | Tamaño | Para qué |
|---|---|---|
| UVR-MDX-NET Voc FT | 67 MB | Quitar la voz (obligatorio) |
| Parakeet TDT 0.6B v3 | 488 MB | Escuchar la letra y sincronizarla palabra por palabra (opcional, en **Ajustes**) |

El código está en [`telefono/`](telefono) y reutiliza el motor del PC. Se compila con `sh telefono/compilar.sh`. Los programas que incluye el APK y sus licencias están en [licencias](telefono/LICENCIAS.md).

## 📱 Usarlo desde el celular

Con **KaraSonic Remoto** el PC hace todo el trabajo y el celular solo lo controla: es mucho más rápido. Ambos deben estar en el mismo Wi-Fi.

1. En el PC, abre KaraSonic y activa **Ajustes → Controlar desde el celular**. Si el celular no carga la página, pulsa **Abrir firewall** y confirma como administrador: abre el puerto 8765 solo para tu red local.
2. En el celular, instala [KaraSonic Remoto](https://github.com/gbrss/KaraSonic/raw/main/release/KaraSonicRemoto.apk) (Android 7 o superior). Android pedirá permiso para instalar apps de origen desconocido.
3. Ábrela y escribe la clave que muestra el PC. Desde YouTube puedes usar **Compartir → KaraSonic Remoto**.

Desde el celular puedes:

- **Cantar en la pantalla del PC** (o en el TV conectado): pausa, siguiente, reiniciar y volumen. El PC abre una ventana a pantalla completa, en el segundo monitor o TV si está conectado; con **Esc** se cierra.
- **Armar la cola para cantar**, reordenarla y quitar canciones.
- **Agregar listas de YouTube**, elegir los temas y dejar que el PC los prepare uno por uno, con su video.
- **Cambiar el estilo de la letra** (color, tamaño y posición) y la **fuente de la letra**.
- **Buscar** entre tus canciones, verlas en el celular y descargar el **MP3 sin voz**.

La conexión no va cifrada: úsala solo en la red de tu casa, no en redes públicas. Al apagar el interruptor se cierra el acceso.
