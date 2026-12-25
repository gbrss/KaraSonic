import { ruta } from '../../../lib/api';
import { Falla, limpiarCanciones, una } from '../../../lib/datos';
import { uno } from '../../../lib/db';

export const GET = ruta(async (c) => {
  const p = await una(c.params.id!, c.locals.usuario?.id);
  if (!p) throw new Falla('Esa preparación ya no está', 404);
  return { ...p, datos: JSON.parse(p.datos) };
}, true);
export const DELETE = ruta(async (c, yo) => {
  // Una retirada por moderación no se puede borrar para volver a subirla
  if (!(await uno(`DELETE FROM preparaciones WHERE id = ? AND usuario = ? AND estado = 'visible' RETURNING id`, c.params.id!, yo.id))) throw new Falla('No encontré esa preparación tuya', 404);
  await limpiarCanciones();
});
