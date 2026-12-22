"""Genera icono.png e icono.ico (perilla de AuroraStudio con micrófono). Requiere cairocffi y Pillow."""
import cairocffi as cairo, math
IND=(0.31,0.27,0.90); VIO=(0.55,0.36,0.96); CAL=(0.18,0.83,0.75)
s=cairo.ImageSurface(cairo.FORMAT_ARGB32,512,512); c=cairo.Context(s)
r=110;x=y=16;w=h=480
c.new_sub_path(); c.arc(x+w-r,y+r,r,-math.pi/2,0); c.arc(x+w-r,y+h-r,r,0,math.pi/2)
c.arc(x+r,y+h-r,r,math.pi/2,math.pi); c.arc(x+r,y+r,r,math.pi,1.5*math.pi); c.close_path()
c.set_source_rgb(0.02,0.02,0.04); c.fill_preserve(); c.clip()
for col,rad in [(IND,215),(VIO,185),(CAL,155)]:
    g=cairo.RadialGradient(256,256,rad-40,256,256,rad); g.add_color_stop_rgba(0,*col,0); g.add_color_stop_rgba(1,*col,0.55)
    c.arc(256,256,rad,0,2*math.pi); c.set_source(g); c.fill()
g=cairo.RadialGradient(220,210,10,256,256,135); g.add_color_stop_rgb(0,0.22,0.22,0.30); g.add_color_stop_rgb(1,0.05,0.05,0.09)
c.arc(256,256,135,0,2*math.pi); c.set_source(g); c.fill()
c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_width(14)
c.arc(256,256,150,math.radians(135),math.radians(405)); c.set_source_rgba(1,1,1,0.12); c.stroke()
l=cairo.LinearGradient(110,380,400,120); l.add_color_stop_rgb(0,*IND); l.add_color_stop_rgb(.5,*VIO); l.add_color_stop_rgb(1,*CAL)
c.arc(256,256,150,math.radians(135),math.radians(320)); c.set_source(l); c.stroke()
# micrófono calipso en el centro de la perilla
c.set_source_rgb(*CAL)
c.set_line_width(64); c.move_to(256,196); c.line_to(256,252); c.stroke()
c.set_line_width(18); c.arc(256,252,58,0,math.pi); c.stroke()
c.move_to(256,310); c.line_to(256,344); c.stroke()
c.move_to(222,346); c.line_to(290,346); c.stroke()
# líneas espectrales a ambos lados del micrófono
c.set_line_width(13)
for dx,alto,col in ((84,66,CAL),(108,34,VIO)):
    for x in (256-dx,256+dx):
        c.set_source_rgb(*col); c.move_to(x,254-alto/2); c.line_to(x,254+alto/2); c.stroke()
s.write_to_png('icono.png')
# Windows necesita el .ico con varios tamaños
from PIL import Image
Image.open('icono.png').save('icono.ico',sizes=[(n,n) for n in (16,24,32,48,64,128,256)])
