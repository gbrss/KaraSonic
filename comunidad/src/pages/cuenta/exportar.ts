import type { APIRoute } from 'astro';
import { todos } from '../../lib/db';

export const GET: APIRoute = async (c) => {
  const yo = c.locals.usuario;
  if (!yo) return c.redirect('/entrar');
  const abrir = (f: { datos: string }[]) => f.map((x) => ({ ...x, datos: JSON.parse(x.datos) }));
  const datos = {
    cuenta: { apodo: yo.apodo, correo: yo.correo, creada: new Date(yo.creado).toISOString() },
    trabajos: abrir(await todos('SELECT clave, titulo, duracion, datos, actualizado FROM trabajos WHERE usuario = ?', yo.id)),
    compartidas: abrir(await todos('SELECT c.titulo, c.artista, p.video, p.grabacion, p.datos, p.votos, p.usos, p.estado, p.creado FROM preparaciones p JOIN canciones c ON c.id = p.cancion WHERE p.usuario = ?', yo.id)),
    votos: await todos('SELECT preparacion FROM votos WHERE usuario = ?', yo.id),
    guardadas: await todos('SELECT preparacion, creado FROM favoritos WHERE usuario = ?', yo.id),
    reportes: await todos('SELECT preparacion, motivo, detalle, creado FROM reportes WHERE usuario = ?', yo.id),
  };
  return new Response(JSON.stringify(datos, null, 2), { headers: { 'Content-Type': 'application/json; charset=utf-8', 'Content-Disposition': 'attachment; filename="karasonic-mis-datos.json"' } });
};
