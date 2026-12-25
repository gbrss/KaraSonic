/** Las reglas de lo que se comparte. Sin base de datos, para poder probarlas solas. */

export const VIDEO = /^[\w-]{11}$/;
export const GRABACIONES = ['estudio', 'en vivo', 'acústica', 'otra'];
export const MOTIVOS: Record<string, string> = { derechos: 'Derechos de autor', ofensivo: 'Contenido ofensivo', sincronia: 'Mal sincronizada', otro: 'Otro' };
const COLORES = ['amarillo', 'calipso', 'violeta', 'rosa', 'verde', 'naranja', 'rojo', 'azul'];
const ESTILO: Record<string, (v: unknown) => boolean> = {
  color: (v) => COLORES.includes(v as string), color2: (v) => COLORES.includes(v as string),
  color3: (v) => COLORES.includes(v as string), color4: (v) => COLORES.includes(v as string),
  tam: (v) => ['pequeña', 'mediana', 'grande'].includes(v as string),
  pos: (v) => ['arriba', 'centro', 'abajo'].includes(v as string),
  fondo: (v) => ['video', 'colores'].includes(v as string),
  escena: (v) => typeof v === 'string' && /^[a-z]{0,20}$/.test(v),
  visual: (v) => typeof v === 'string' && /^[a-z]{0,20}$/.test(v),
  efectos: (v) => Array.isArray(v) && v.length <= 4 && v.every((e) => typeof e === 'string' && /^[a-z]{1,20}$/.test(e)),
  oscuro: (v) => numero(v, 0, 100), tono: (v) => numero(v, -6, 6), adelanto: (v) => numero(v, -30, 30),
};
const numero = (v: unknown, a: number, b: number): v is number => typeof v === 'number' && Number.isFinite(v) && v >= a && v <= b;

export const limpio = (v: unknown, tope: number) => (typeof v === 'string' ? v.replace(/[\u0000-\u001f\u007f\u200b-\u200f\u202a-\u202e]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, tope) : '');
export const plano = (s: string) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
export const ruta = (s: string) => plano(s).replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 70) || 'cancion';
export const apodoValido = (s: string) => /^[\p{L}\p{N}][\p{L}\p{N}_.-]{2,19}$/u.test(s) && !/^(admin|karasonic|kadmiel|soporte|moderador)/i.test(s);

/**
 * [inicio, quién canta, línea en LRCLIB]; con dos números más, solo ese tramo de palabras (una línea repartida entre voces).
 * Sin letra (-1) marca una pausa. En canciones propias lleva el texto: [inicio, quién canta, -1, texto].
 */
export type Linea = [number, number, number] | [number, number, number, number, number] | [number, number, -1, string];
export interface Datos { lrclib: number; lineas: Linea[]; estilo: Record<string, unknown> }

/** Revisa lo que llega del programa y descarta todo lo que no se reconoce. */
export function revisar(d: any): { datos: Datos; voces: number; propia: boolean } {
  const propia = d?.propia === true;
  const crudas = d?.lineas;
  if (!Array.isArray(crudas) || crudas.length < 4 || crudas.length > 400) throw new Error('La letra debe tener entre 4 y 400 líneas');
  const lrclib = propia ? 0 : d.lrclib;
  if (!propia && !(Number.isInteger(lrclib) && lrclib > 0)) throw new Error('Falta la letra de LRCLIB');
  let antes = -1;
  const lineas = crudas.map((l: any): Linea => {
    if (!Array.isArray(l) || !numero(l[0], 0, 7200) || l[0] < antes || !numero(l[1], 1, 5) || !Number.isInteger(l[1])) throw new Error('Hay una línea con tiempos que no se entienden');
    antes = l[0];
    const ini = Math.round(l[0] * 100) / 100;
    if (propia) {
      const texto = limpio(l[3], 200);
      return [ini, l[1], -1, texto];
    }
    if (!Number.isInteger(l[2]) || l[2] < -1 || l[2] > 1000) throw new Error('Hay una línea sin su letra');
    if (l[2] >= 0 && l.length === 5 && Number.isInteger(l[3]) && Number.isInteger(l[4]) && l[3] >= 0 && l[4] > l[3] && l[4] <= 100) return [ini, l[1], l[2], l[3], l[4]];
    return [ini, l[1], l[2]];
  });
  if (lineas.filter((l) => (propia ? l[3] : l[2] >= 0)).length < 4) throw new Error('La letra es demasiado corta');
  const estilo: Record<string, unknown> = {};
  for (const [k, vale] of Object.entries(ESTILO)) if (d.estilo && vale(d.estilo[k])) estilo[k] = d.estilo[k];
  const personas = { 1: 1, 2: 2, 3: 2, 4: 3, 5: 4 } as Record<number, number>;
  return { datos: { lrclib, lineas, estilo }, voces: Math.max(...lineas.map((l) => personas[l[1]])), propia };
}

/** Dos preparaciones son la misma si dicen lo mismo, lo cantan los mismos y sus tiempos casi coinciden. */
export function iguales(a: Datos, b: Datos) {
  if (a.lineas.length !== b.lineas.length || a.lrclib !== b.lrclib) return false;
  let suma = 0;
  const corre = (Number(a.estilo.adelanto) || 0) - (Number(b.estilo.adelanto) || 0);
  for (let i = 0; i < a.lineas.length; i++) {
    const x = a.lineas[i], y = b.lineas[i];
    if (x[1] !== y[1] || x[2] !== y[2] || x[3] !== y[3] || x[4] !== y[4]) return false;
    suma += Math.abs(x[0] - y[0] + corre);  // lo que se oye es inicio + adelanto
  }
  return suma / a.lineas.length < 0.25;
}

export const etiquetaVoces = (n: number) => (n === 1 ? 'Una voz' : n === 2 ? 'Dúo' : `${n} voces`);
export const reloj = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
