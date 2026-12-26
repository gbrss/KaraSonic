import { defineMiddleware } from 'astro:middleware';
import { preparar } from './lib/esquema';
import { deCookie, esAdmin, leer } from './lib/sesion';

export const onRequest = defineMiddleware(async (c, next) => {
  const { pathname, protocol, origin } = c.url;
  const segura = protocol === 'https:';
  c.locals.admin = false;
  if (!/\.[a-z0-9]{2,5}$/i.test(pathname)) {
    await preparar();
    const llave = c.request.headers.get('authorization')?.match(/^Bearer (\w+)$/)?.[1];
    if (llave) {
      if (pathname.startsWith('/api/')) c.locals.usuario = await leer(llave, 'app');
    } else {
      // Con la cookie del navegador, un cambio solo vale si salió de este mismo sitio
      if (c.request.method !== 'GET' && c.request.method !== 'HEAD' && pathname !== '/api/conectar' && c.request.headers.get('origin') !== origin)
        return new Response('Origen no permitido', { status: 403 });
      const token = deCookie(c.cookies, segura);
      if (token) c.locals.usuario = await leer(token, 'web');
      c.locals.admin = esAdmin(c.locals.usuario);
    }
    if (pathname.startsWith('/admin') && !c.locals.admin)
      return c.locals.usuario ? new Response('Tu cuenta no tiene acceso a este panel', { status: 403 }) : c.redirect('/entrar?sigue=/admin');
  }
  const r = await next();
  const h = new Headers(r.headers);
  h.set('X-Content-Type-Options', 'nosniff');
  h.set('Referrer-Policy', 'strict-origin-when-cross-origin');
  h.set('X-Frame-Options', 'DENY');
  if (c.locals.usuario || /^\/(cuenta|admin|entrar|conectar)/.test(pathname)) h.set('Cache-Control', 'private, no-store');
  return new Response(r.body, { status: r.status, statusText: r.statusText, headers: h });
});
