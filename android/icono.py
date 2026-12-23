"""Ícono de KaraSonic Remoto: el de KaraSonic con un control remoto encima. Requiere cairocffi y Pillow.

Uso (desde la raíz del repo, después de icono.py):  python3 android/icono.py
"""
import io
import math

import cairocffi as cairo
from PIL import Image, ImageDraw

IND, VIO, CAL = (0.31, 0.27, 0.90), (0.55, 0.36, 0.96), (0.18, 0.83, 0.75)
FONDO = (5, 5, 10, 255)  # el mismo de res/values/colors.xml
N = 432


def redondeado(c, x, y, w, h, r):
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    c.close_path()


def capa(dibujar):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, N, N)
    dibujar(cairo.Context(s))
    png = io.BytesIO()
    s.write_to_png(png)
    png.seek(0)
    return Image.open(png).convert("RGBA")


def centro(c):
    """Tapa el centro de la perilla y redibuja el micrófono más chico, a la izquierda."""
    g = cairo.RadialGradient(195, 189, 6, 216, 216, 80)
    g.add_color_stop_rgb(0, 0.22, 0.22, 0.30)
    g.add_color_stop_rgb(1, 0.05, 0.05, 0.09)
    c.arc(216, 216, 80, 0, 2 * math.pi)
    c.set_source(g)
    c.fill()
    c.translate(185, 217)
    c.scale(0.52, 0.52)
    c.translate(-256, -260)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_source_rgb(*CAL)
    for ancho, trazo in ((64, lambda: (c.move_to(256, 196), c.line_to(256, 252))),
                         (18, lambda: c.arc(256, 252, 58, 0, math.pi)),
                         (18, lambda: (c.move_to(256, 310), c.line_to(256, 344))),
                         (18, lambda: (c.move_to(222, 346), c.line_to(290, 346)))):
        c.set_line_width(ancho)
        trazo()
        c.stroke()
    c.set_line_width(15)
    c.set_source_rgb(*CAL)
    c.move_to(172, 221)
    c.line_to(172, 287)
    c.stroke()


def control(c):
    c.translate(250, 228)
    c.rotate(math.radians(-14))
    w, h = 56, 112
    # borde oscuro que lo separa del micrófono y sus anillos
    redondeado(c, -w / 2 - 6, -h / 2 - 6, w + 12, h + 12, 25)
    c.set_source_rgb(0.02, 0.02, 0.04)
    c.fill()
    g = cairo.LinearGradient(-w / 2, -h / 2, w / 2, h / 2)
    g.add_color_stop_rgb(0, 0.97, 0.97, 1.0)
    g.add_color_stop_rgb(1, 0.76, 0.74, 0.93)
    redondeado(c, -w / 2, -h / 2, w, h, 20)
    c.set_source(g)
    c.fill()
    # botón principal (reproducir)
    c.arc(0, -27, 18, 0, 2 * math.pi)
    c.set_source_rgb(*VIO)
    c.fill()
    c.move_to(-5, -36)
    c.line_to(10, -27)
    c.line_to(-5, -18)
    c.close_path()
    c.set_source_rgb(1, 1, 1)
    c.fill()
    # teclas
    for y in (5, 23, 41):
        for x in (-12, 12):
            c.arc(x, y, 6.5, 0, 2 * math.pi)
            c.set_source_rgb(*((0.05, 0.62, 0.55) if (x, y) == (-12, 5) else IND))
            c.fill()
    # señal que sale por la punta
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_width(7)
    c.set_source_rgb(*CAL)
    for radio in (17, 31):
        c.arc(0, -h / 2 - 5, radio, math.radians(232), math.radians(308))
        c.stroke()


# base: el ícono de KaraSonic dentro de la zona segura del ícono adaptable
base = Image.new("RGBA", (N, N))
base.alpha_composite(Image.open("icono.png").convert("RGBA").resize((300, 300), Image.LANCZOS), (66, 66))
circulo = Image.new("L", (N * 4, N * 4), 0)
ImageDraw.Draw(circulo).ellipse([81 * 4, 81 * 4, 351 * 4, 351 * 4], fill=255)
frente = Image.new("RGBA", (N, N))
frente.paste(base, (0, 0), circulo.resize((N, N), Image.LANCZOS))
frente.alpha_composite(capa(centro))
frente.alpha_composite(capa(control))
frente.save("android/res/mipmap-xxxhdpi/frente.png")

# Android 7 no tiene íconos adaptables: cuadrado redondeado ya compuesto
mascara = Image.new("L", (N * 4, N * 4), 0)
ImageDraw.Draw(mascara).rounded_rectangle([72 * 4, 72 * 4, 360 * 4, 360 * 4], 66 * 4, fill=255)
entero = Image.new("RGBA", (N, N))
entero.paste(Image.alpha_composite(Image.new("RGBA", (N, N), FONDO), frente), (0, 0), mascara.resize((N, N), Image.LANCZOS))
entero.crop((72, 72, 360, 360)).resize((192, 192), Image.LANCZOS).save("android/res/mipmap-xxxhdpi/icono.png")
