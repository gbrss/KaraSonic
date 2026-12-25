import type { APIContext, APIRoute } from 'astro';
import { Falla } from './datos';
import type { Usuario } from './sesion';

export const json = (d: unknown, status = 200) => Response.json(d, { status, headers: { 'Cache-Control': 'no-store' } });

/** Una ruta de la API: exige sesión salvo que sea pública, y convierte las fallas en mensajes. */
export function ruta(hacer: (c: APIContext, yo: Usuario) => Promise<unknown>, publica = false): APIRoute {
  return async (c) => {
    const yo = c.locals.usuario;
    if (!publica && !yo) return json({ error: 'Entra con tu cuenta' }, 401);
    if (!publica && yo!.bloqueado) return json({ error: 'Tu cuenta está suspendida' }, 403);
    try {
      return json((await hacer(c, yo!)) ?? { ok: true });
    } catch (e) {
      if (e instanceof Falla) return json({ error: e.message }, e.codigo);
      console.error(e);
      return json({ error: 'Algo falló en el servidor. Intenta de nuevo.' }, 500);
    }
  };
}
export const conApodo = (u: Usuario) => { if (!u.apodo) throw new Falla('Primero elige tu apodo en tu cuenta', 409); };
export async function cuerpo(c: APIContext, tope = 250_000): Promise<any> {
  const t = await c.request.text();
  if (t.length > tope) throw new Falla('Eso es demasiado grande', 413);
  try { return t ? JSON.parse(t) : {}; } catch { throw new Falla('No entendí el pedido'); }
}
