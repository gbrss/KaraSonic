import { env } from 'cloudflare:workers';

// Solo se pide el correo: nada de YouTube, contactos ni archivos.
const sitio = () => env.GOOGLE_PRUEBA;
const AUTORIZA = () => (sitio() ? `${sitio()}/autoriza` : 'https://accounts.google.com/o/oauth2/v2/auth');
const TOKEN = () => (sitio() ? `${sitio()}/token` : 'https://oauth2.googleapis.com/token');
export const listo = () => !!(env.GOOGLE_ID && env.GOOGLE_SECRETO);

export function direccion(vuelta: string, estado: string, nonce: string, reto: string) {
  return `${AUTORIZA()}?${new URLSearchParams({
    client_id: env.GOOGLE_ID!, redirect_uri: vuelta, response_type: 'code', scope: 'openid email',
    state: estado, nonce, code_challenge: reto, code_challenge_method: 'S256', prompt: 'select_account',
  })}`;
}

export async function identidad(codigo: string, vuelta: string, verificador: string, nonce: string) {
  const r = await fetch(TOKEN(), {
    method: 'POST',
    body: new URLSearchParams({ client_id: env.GOOGLE_ID!, client_secret: env.GOOGLE_SECRETO!, code: codigo, code_verifier: verificador, grant_type: 'authorization_code', redirect_uri: vuelta }),
  });
  if (!r.ok) throw new Error('Google no aceptó el código');
  const { id_token } = await r.json<{ id_token: string }>();
  // El token llega directo de Google por HTTPS: basta con revisar para quién es y que siga vigente.
  const d = JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(id_token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')), (c) => c.charCodeAt(0)))) as
    { iss: string; aud: string; exp: number; nonce: string; sub: string; email: string; email_verified: boolean };
  if (!['https://accounts.google.com', 'accounts.google.com'].includes(d.iss) || d.aud !== env.GOOGLE_ID || d.exp * 1000 < Date.now() || d.nonce !== nonce || !d.sub)
    throw new Error('La respuesta de Google no es válida');
  if (!d.email_verified) throw new Error('Tu correo de Google no está verificado');
  return { google: d.sub, correo: d.email };
}
