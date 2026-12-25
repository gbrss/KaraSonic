// El programa cambia el código de un solo uso por su propia sesión. Sin el verificador, el código no sirve.
import { cuerpo, ruta } from '../../lib/api';
import { huella, reto } from '../../lib/cripto';
import { Falla } from '../../lib/datos';
import { ahora, uno } from '../../lib/db';
import { crear } from '../../lib/sesion';

export const POST = ruta(async (c) => {
  const d = await cuerpo(c, 2000);
  const x = await uno<{ usuario: string; reto: string; vence: number }>('DELETE FROM codigos WHERE id = ? RETURNING usuario, reto, vence', await huella(String(d.codigo ?? '')));
  if (!x || x.vence < ahora() || x.reto !== (await reto(String(d.verificador ?? '')))) throw new Falla('Ese código venció. Vuelve a entrar.', 401);
  const { token } = await crear(x.usuario, 'app', String(d.equipo ?? 'KaraSonic'));
  const u = await uno<{ apodo: string | null }>('SELECT apodo FROM usuarios WHERE id = ?', x.usuario);
  return { token, apodo: u?.apodo ?? null };
}, true);
