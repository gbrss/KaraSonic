import type { APIRoute } from 'astro';
import { azar, reto } from '../../lib/cripto';
import { direccion, listo } from '../../lib/google';
import { interna } from '../../lib/rutas';

export const POST: APIRoute = async (c) => {
  if (!listo()) return c.redirect('/entrar?falla=pronto');
  const estado = azar(16), nonce = azar(16), verificador = azar(32);
  const sigue = interna((await c.request.formData()).get('sigue'));
  c.cookies.set('ks_ida', JSON.stringify({ estado, nonce, verificador, sigue }), { path: '/entrar', httpOnly: true, secure: c.url.protocol === 'https:', sameSite: 'lax', maxAge: 600 });
  return c.redirect(direccion(`${c.url.origin}/entrar/listo`, estado, nonce, await reto(verificador)));
};
