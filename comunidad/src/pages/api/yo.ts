import { cuerpo, ruta } from '../../lib/api';
import { Falla } from '../../lib/datos';
import { hacer, uno } from '../../lib/db';
import { apodoValido, limpio } from '../../lib/reglas';

export const GET = ruta(async (_, yo) => ({ apodo: yo.apodo, correo: yo.correo }));
export const POST = ruta(async (c, yo) => {
  const apodo = limpio((await cuerpo(c, 2000)).apodo, 30);
  if (!apodoValido(apodo)) throw new Falla('El apodo debe tener de 3 a 20 letras o números, sin espacios');
  if (await uno('SELECT 1 FROM usuarios WHERE apodo = ? AND id <> ?', apodo, yo.id)) throw new Falla('Ese apodo ya está tomado', 409);
  await hacer('UPDATE usuarios SET apodo = ? WHERE id = ?', apodo, yo.id);
  return { apodo };
});
/** Cierra la sesión de este equipo. */
export const DELETE = ruta(async (_, yo) => { await hacer('DELETE FROM sesiones WHERE id = ?', yo.sesion); });
