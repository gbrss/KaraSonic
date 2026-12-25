import type { APIRoute } from 'astro';
import { hacer } from '../lib/db';
import { quitarCookie } from '../lib/sesion';

export const POST: APIRoute = async (c) => {
  if (c.locals.usuario) await hacer('DELETE FROM sesiones WHERE id = ?', c.locals.usuario.sesion);
  quitarCookie(c.cookies, c.url.protocol === 'https:');
  return c.redirect('/');
};
