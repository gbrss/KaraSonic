import { ahora, hacer, lote, orden, permitido, todos, uno } from './db';
import { azar } from './cripto';
import { GRABACIONES, VIDEO, iguales, limpio, plano, revisar, ruta, type Datos } from './reglas';

/** Un error que se le muestra a la persona tal cual. */
export class Falla extends Error { constructor(m: string, public codigo = 400) { super(m); } }

export interface Prep {
  id: string; cancion: string; ruta: string; titulo: string; artista: string; autor: string; video: string; duracion: number;
  grabacion: string; voces: number; lineas: number; propia: number; votos: number; usos: number; estado: string; creado: number; actualizado: number;
  origen: string | null; origen_autor: string | null; mi_voto: number; favorita: number; mia: number;
}
const CAMPOS = `p.id, p.cancion, c.ruta, c.titulo, c.artista, u.apodo AS autor, p.video, p.duracion, p.grabacion, p.voces, p.lineas, p.propia, p.votos, p.usos,
  p.estado, p.creado, p.actualizado, p.origen, (SELECT u2.apodo FROM preparaciones o JOIN usuarios u2 ON u2.id = o.usuario WHERE o.id = p.origen) AS origen_autor,
  EXISTS(SELECT 1 FROM votos v WHERE v.preparacion = p.id AND v.usuario = ?1) AS mi_voto,
  EXISTS(SELECT 1 FROM favoritos f WHERE f.preparacion = p.id AND f.usuario = ?1) AS favorita, p.usuario = ?1 AS mia`;
const DESDE = 'FROM preparaciones p JOIN canciones c ON c.id = p.cancion JOIN usuarios u ON u.id = p.usuario';
/** Pesa más un voto que un uso; si empatan, la más nueva. */
const PUNTOS = 'p.votos * 2 + p.usos';

export const deCancion = (cancion: string, yo = '') => todos<Prep>(`SELECT ${CAMPOS} ${DESDE} WHERE p.cancion = ?2 AND p.estado = 'visible' ORDER BY ${PUNTOS} DESC, p.actualizado DESC LIMIT 100`, yo, cancion);
export const deVideo = (video: string, yo = '') => todos<Prep>(`SELECT ${CAMPOS} ${DESDE} WHERE p.video = ?2 AND p.estado = 'visible' ORDER BY ${PUNTOS} DESC, p.actualizado DESC LIMIT 30`, yo, video);
export const deAutor = (usuario: string, yo = '') => todos<Prep>(`SELECT ${CAMPOS} ${DESDE} WHERE p.usuario = ?2 AND (p.estado = 'visible' OR ?1 = ?2) ORDER BY p.actualizado DESC LIMIT 200`, yo, usuario);
export const favoritas = (yo: string) => todos<Prep>(`SELECT ${CAMPOS} ${DESDE} JOIN favoritos fa ON fa.preparacion = p.id AND fa.usuario = ?1 WHERE p.estado = 'visible' ORDER BY fa.creado DESC LIMIT 200`, yo);
export const una = (id: string, yo = '') => uno<Prep & { datos: string }>(`SELECT ${CAMPOS}, p.datos ${DESDE} WHERE p.id = ?2 AND (p.estado = 'visible' OR p.usuario = ?1)`, yo, id);

/** La mejor preparación de cada canción, para portada y buscador. */
export async function buscar(texto: string, yo = '', orden_: 'mejores' | 'nuevas' = 'mejores', tope = 24) {
  const palabras = plano(texto).split(' ').filter(Boolean).slice(0, 8);
  const filtros = palabras.map((_, i) => `AND c.busca LIKE ?${i + 2}`).join(' ');
  return todos<Prep & { versiones: number }>(
    `SELECT * FROM (SELECT ${CAMPOS}, COUNT(*) OVER (PARTITION BY p.cancion) AS versiones, ${PUNTOS} AS puntos,
       ROW_NUMBER() OVER (PARTITION BY p.cancion ORDER BY ${PUNTOS} DESC, p.actualizado DESC) AS lugar
     ${DESDE} WHERE p.estado = 'visible' ${filtros}) WHERE lugar = 1 ORDER BY ${orden_ === 'nuevas' ? 'creado' : 'puntos'} DESC, creado DESC LIMIT ${tope}`,
    yo, ...palabras.map((p) => `%${p}%`));
}

export async function publicar(usuario: string, d: any) {
  const titulo = limpio(d?.titulo, 120), artista = limpio(d?.artista, 120);
  if (!titulo || !artista) throw new Falla('Escribe el título y el artista');
  if (!VIDEO.test(d?.video ?? '')) throw new Falla('Solo se pueden compartir canciones de YouTube');
  let r;
  try { r = revisar(d); } catch (e) { throw new Falla((e as Error).message); }
  const duracion = Number(d.duracion);
  if (!(duracion > 0 && duracion < 7200)) throw new Falla('Falta la duración de la canción');
  const grabacion = GRABACIONES.includes(d.grabacion) ? d.grabacion : 'estudio';
  if (!(await permitido('publicar', usuario, 300))) throw new Falla('Llegaste al máximo de hoy. Sigue mañana.', 429);

  const mia = await uno<{ id: string; estado: string }>('SELECT id, estado FROM preparaciones WHERE usuario = ? AND video = ?', usuario, d.video);
  if (mia?.estado === 'oculta') throw new Falla('Esta preparación fue retirada por moderación', 403);
  if (!mia) {
    const otras = await todos<{ id: string; apodo: string; datos: string }>(
      `SELECT p.id, u.apodo, p.datos FROM preparaciones p JOIN usuarios u ON u.id = p.usuario WHERE p.video = ? AND p.estado = 'visible' LIMIT 100`, d.video);
    const igual = otras.find((o) => iguales(JSON.parse(o.datos) as Datos, r.datos));
    if (igual) {  // no se repite: cuenta como un voto a favor
      await marcar('votos', igual.id, usuario, true);
      return { id: igual.id, igual: igual.apodo };
    }
  }
  const busca = plano(`${artista} ${titulo}`);
  if (!busca) throw new Falla('Escribe el título y el artista');
  let cancion = await uno<{ id: string; ruta: string }>('SELECT id, ruta FROM canciones WHERE busca = ?', busca);
  if (!cancion) {
    const base = ruta(`${artista} ${titulo}`);
    const nueva = (await uno('SELECT 1 FROM canciones WHERE ruta = ?', base)) ? `${base}-${azar(3)}` : base;
    await hacer('INSERT INTO canciones (id, ruta, titulo, artista, busca, creado) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(busca) DO NOTHING', azar(8), nueva, titulo, artista, busca, ahora());
    cancion = (await uno<{ id: string; ruta: string }>('SELECT id, ruta FROM canciones WHERE busca = ?', busca))!;
  }
  const origen = typeof d.origen === 'string' ? await uno<{ id: string }>('SELECT id FROM preparaciones WHERE id = ? AND usuario <> ?', d.origen, usuario) : null;
  const id = mia?.id ?? azar(8);
  await hacer(
    `INSERT INTO preparaciones (id, cancion, usuario, video, duracion, grabacion, voces, lineas, propia, datos, origen, creado, actualizado)
     VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(usuario, video) DO UPDATE SET cancion = excluded.cancion, duracion = excluded.duracion,
     grabacion = excluded.grabacion, voces = excluded.voces, lineas = excluded.lineas, propia = excluded.propia, datos = excluded.datos,
     origen = COALESCE(origen, excluded.origen), actualizado = excluded.actualizado`,
    id, cancion.id, usuario, d.video, duracion, grabacion, r.voces, r.datos.lineas.length, r.propia ? 1 : 0, JSON.stringify(r.datos), origen?.id ?? null, ahora(), ahora());
  await limpiarCanciones();
  return { id, ruta: cancion.ruta, actualizada: !!mia };
}

/** Fichas que quedaron sin ninguna preparación. */
export const limpiarCanciones = () => hacer('DELETE FROM canciones WHERE NOT EXISTS (SELECT 1 FROM preparaciones p WHERE p.cancion = canciones.id)');

export async function marcar(tabla: 'votos' | 'usos' | 'favoritos', id: string, usuario: string, si: boolean) {
  const p = await uno<{ usuario: string }>(`SELECT usuario FROM preparaciones WHERE id = ? AND estado = 'visible'`, id);
  if (!p) throw new Falla('Esa preparación ya no está', 404);
  if (p.usuario === usuario && tabla !== 'favoritos') {
    if (tabla === 'votos') throw new Falla('No puedes votar por la tuya');
    return;
  }
  const poner = tabla === 'favoritos'
    ? orden('INSERT OR IGNORE INTO favoritos (usuario, preparacion, creado) VALUES (?, ?, ?)', usuario, id, ahora())
    : orden(`INSERT OR IGNORE INTO ${tabla} (usuario, preparacion) VALUES (?, ?)`, usuario, id);
  const quitar = orden(`DELETE FROM ${tabla} WHERE usuario = ? AND preparacion = ?`, usuario, id);
  const cambio = si ? poner : quitar;
  if (tabla === 'favoritos') await cambio.run();
  else await lote(cambio, orden(`UPDATE preparaciones SET ${tabla} = (SELECT COUNT(*) FROM ${tabla} WHERE preparacion = ?1) WHERE id = ?1`, id));
}

// ---------- Trabajos: el respaldo privado ----------

const VERSIONES = 20;
export async function guardarTrabajo(usuario: string, d: any) {
  const clave = limpio(d?.clave, 200), titulo = limpio(d?.titulo, 200) || 'Canción';
  if (!/^(yt:[\w-]{11}|archivo:.+)$/.test(clave)) throw new Falla('No reconozco esa canción');
  const datos = JSON.stringify(d.datos ?? null);
  if (!d.datos || typeof d.datos !== 'object' || datos.length > 200_000) throw new Falla('Ese trabajo es demasiado grande para respaldarlo');
  const ya = await uno<{ id: string; datos: string }>('SELECT id, datos FROM trabajos WHERE usuario = ? AND clave = ?', usuario, clave);
  if (ya?.datos === datos) return { id: ya.id, igual: true };
  if (!ya && ((await uno<{ n: number }>('SELECT COUNT(*) AS n FROM trabajos WHERE usuario = ?', usuario))?.n ?? 0) >= 2000) throw new Falla('Llegaste al máximo de 2.000 trabajos guardados');
  if (!(await permitido('guardar', usuario, 5000))) throw new Falla('Demasiados cambios por hoy', 429);
  const id = ya?.id ?? azar(8), t = ahora();
  await lote(
    orden(`INSERT INTO trabajos (id, usuario, clave, titulo, video, duracion, datos, actualizado) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
      ON CONFLICT(usuario, clave) DO UPDATE SET titulo = excluded.titulo, duracion = excluded.duracion, datos = excluded.datos, actualizado = excluded.actualizado`,
      id, usuario, clave, titulo, clave.startsWith('yt:') ? clave.slice(3) : '', Number(d.duracion) || 0, datos, t),
    orden('INSERT INTO trabajo_versiones (trabajo, datos, creado) SELECT id, datos, actualizado FROM trabajos WHERE usuario = ? AND clave = ?', usuario, clave),
    orden(`DELETE FROM trabajo_versiones WHERE trabajo = ?1 AND id NOT IN (SELECT id FROM trabajo_versiones WHERE trabajo = ?1 ORDER BY id DESC LIMIT ${VERSIONES})`, id),
  );
  return { id };
}
export const trabajos = (usuario: string) => todos<{ id: string; clave: string; titulo: string; video: string; duracion: number; actualizado: number; versiones: number }>(
  `SELECT id, clave, titulo, video, duracion, actualizado, (SELECT COUNT(*) FROM trabajo_versiones v WHERE v.trabajo = trabajos.id) AS versiones FROM trabajos WHERE usuario = ? ORDER BY actualizado DESC`, usuario);

export async function reportar(id: string, quien: { usuario?: string; correo?: string; ip: string }, motivo: string, detalle: string) {
  if (!(await uno('SELECT 1 FROM preparaciones WHERE id = ?', id))) throw new Falla('Esa preparación ya no está', 404);
  if (!(await permitido('reportar', quien.usuario ?? quien.ip, 20))) throw new Falla('Ya enviaste varios reportes hoy', 429);
  await hacer('INSERT INTO reportes (preparacion, usuario, correo, motivo, detalle, creado) VALUES (?, ?, ?, ?, ?, ?)',
    id, quien.usuario ?? null, limpio(quien.correo, 120), motivo, limpio(detalle, 1000), ahora());
}
