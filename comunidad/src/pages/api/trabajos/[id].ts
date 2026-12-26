import { ruta } from '../../../lib/api';
import { Falla } from '../../../lib/datos';
import { todos, uno } from '../../../lib/db';

export const GET = ruta(async (c, yo) => {
  const t = await uno<{ id: string; clave: string; titulo: string; datos: string; actualizado: number }>('SELECT id, clave, titulo, datos, actualizado FROM trabajos WHERE id = ? AND usuario = ?', c.params.id!, yo.id);
  if (!t) throw new Falla('No encontré ese trabajo', 404);
  const v = c.url.searchParams;
  if (v.has('versiones')) return { versiones: await todos('SELECT id, creado, LENGTH(datos) AS largo FROM trabajo_versiones WHERE trabajo = ? ORDER BY id DESC', t.id) };
  if (v.has('version')) {
    const x = await uno<{ datos: string; creado: number }>('SELECT datos, creado FROM trabajo_versiones WHERE trabajo = ? AND id = ?', t.id, Number(v.get('version')));
    if (!x) throw new Falla('Esa versión ya no está', 404);
    return { ...t, datos: JSON.parse(x.datos), actualizado: x.creado };
  }
  return { ...t, datos: JSON.parse(t.datos) };
});
export const DELETE = ruta(async (c, yo) => {
  if (!(await uno('DELETE FROM trabajos WHERE id = ? AND usuario = ? RETURNING id', c.params.id!, yo.id))) throw new Falla('No encontré ese trabajo', 404);
});
