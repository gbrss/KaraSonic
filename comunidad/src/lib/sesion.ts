import type { AstroCookies } from 'astro';
import { env } from 'cloudflare:workers';
import { ahora, hacer, uno } from './db';
import { azar, huella } from './cripto';

export interface Usuario { id: string; correo: string; apodo: string | null; bloqueado: number; creado: number; sesion: string; tipo: string }

const DIA = 864e5;
const nombre = (segura: boolean) => (segura ? '__Host-ks' : 'ks');

export async function crear(usuario: string, tipo: 'web' | 'app', equipo = '') {
  const token = azar();
  const dura = tipo === 'app' ? 365 * DIA : 30 * DIA;
  await hacer('INSERT INTO sesiones (id, usuario, tipo, equipo, creado, visto, vence) VALUES (?, ?, ?, ?, ?, ?, ?)',
    await huella(token), usuario, tipo, equipo.slice(0, 60), ahora(), ahora(), ahora() + dura);
  return { token, dura };
}

export async function poner(cookies: AstroCookies, segura: boolean, usuario: string) {
  const { token, dura } = await crear(usuario, 'web');
  cookies.set(nombre(segura), token, { path: '/', httpOnly: true, secure: segura, sameSite: 'lax', maxAge: dura / 1000 });
}

export async function leer(token: string, tipo: 'web' | 'app') {
  if (!/^[0-9a-f]{64}$/.test(token)) return undefined;
  const id = await huella(token);
  const u = await uno<Usuario & { visto: number }>(
    `SELECT u.id, u.correo, u.apodo, u.bloqueado, u.creado, s.id AS sesion, s.tipo, s.visto FROM sesiones s
     JOIN usuarios u ON u.id = s.usuario WHERE s.id = ? AND s.tipo = ? AND s.vence > ?`, id, tipo, ahora());
  if (!u) return undefined;
  if (u.visto < ahora() - DIA / 4) await hacer('UPDATE sesiones SET visto = ? WHERE id = ?', ahora(), id);
  return u as Usuario;
}

export const deCookie = (cookies: AstroCookies, segura: boolean) => cookies.get(nombre(segura))?.value ?? '';
export const quitarCookie = (cookies: AstroCookies, segura: boolean) => cookies.delete(nombre(segura), { path: '/', secure: segura });

export const esAdmin = (u?: Usuario) =>
  !!u && !u.bloqueado && u.tipo === 'web' && (env.ADMIN_CORREOS ?? '').toLowerCase().split(/[\s,]+/).filter(Boolean).includes(u.correo.toLowerCase());
