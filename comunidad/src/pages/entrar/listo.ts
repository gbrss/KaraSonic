import type { APIRoute } from 'astro';
import { azar } from '../../lib/cripto';
import { ahora, hacer, uno } from '../../lib/db';
import { identidad } from '../../lib/google';
import { interna } from '../../lib/rutas';
import { poner } from '../../lib/sesion';

export const GET: APIRoute = async (c) => {
  const q = c.url.searchParams;
  let ida: { estado: string; nonce: string; verificador: string; sigue: string } | null = null;
  try { ida = JSON.parse(c.cookies.get('ks_ida')?.value ?? 'null'); } catch { /* cookie dañada */ }
  c.cookies.delete('ks_ida', { path: '/entrar' });
  if (!ida || !q.get('code') || q.get('state') !== ida.estado) return c.redirect(q.get('error') === 'access_denied' ? '/entrar' : '/entrar?falla=1');
  try {
    const { google, correo } = await identidad(q.get('code')!, `${c.url.origin}/entrar/listo`, ida.verificador, ida.nonce);
    await hacer('INSERT INTO usuarios (id, google, correo, creado) VALUES (?, ?, ?, ?) ON CONFLICT(google) DO UPDATE SET correo = excluded.correo', azar(8), google, correo, ahora());
    const u = (await uno<{ id: string; apodo: string | null }>('SELECT id, apodo FROM usuarios WHERE google = ?', google))!;
    await poner(c.cookies, c.url.protocol === 'https:', u.id);
    await hacer('DELETE FROM sesiones WHERE vence < ?', ahora());
    const sigue = interna(ida.sigue);
    return c.redirect(u.apodo ? sigue : `/cuenta/apodo?sigue=${encodeURIComponent(sigue)}`);
  } catch (e) {
    console.error('Entrar con Google:', e);
    return c.redirect('/entrar?falla=1');
  }
};
