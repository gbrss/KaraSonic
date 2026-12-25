# Licencias de la app de Android

KaraSonic se distribuye bajo GPL-3.0 o posterior (hasta la versión 2.9 del PC, su código era MIT). El APK incluye además programas de otros autores, con sus propias licencias:

| Componente | Licencia |
|---|---|
| [youtubedl-android](https://github.com/yausername/youtubedl-android) 0.18.1 (Python, FFmpeg y QuickJS para Android) | GPL-3.0 |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | Unlicense |
| [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) 2.0.3 | Apache-2.0 |
| [Flask](https://github.com/pallets/flask) y sus dependencias | BSD-3-Clause / MIT |

Los modelos no vienen en el APK; la app los descarga al usarlos: UVR-MDX-NET Voc FT (del proyecto [Ultimate Vocal Remover](https://github.com/Anjok07/ultimatevocalremovergui)) y [Parakeet TDT 0.6B v3](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3) de NVIDIA (CC-BY-4.0).

Todo el código para compilar la app está en esta carpeta: `sh telefono/compilar.sh`.
