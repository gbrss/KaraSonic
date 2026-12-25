/** Solo direcciones de este sitio: evita que un enlace mande a otra parte después de entrar. */
export const interna = (v: unknown) => (typeof v === 'string' && /^\/(?![/\\])[^\s\\]*$/.test(v) ? v : '/cuenta');
