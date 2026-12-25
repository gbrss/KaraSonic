const enc = new TextEncoder();
const hex = (b: Uint8Array) => [...b].map((x) => x.toString(16).padStart(2, '0')).join('');
export const azar = (n = 32) => hex(crypto.getRandomValues(new Uint8Array(n)));
export const huella = async (s: string) => hex(new Uint8Array(await crypto.subtle.digest('SHA-256', enc.encode(s))));
export const base64url = (b: Uint8Array) => btoa(String.fromCharCode(...b)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
/** El reto PKCE de un verificador. */
export const reto = async (v: string) => base64url(new Uint8Array(await crypto.subtle.digest('SHA-256', enc.encode(v))));
