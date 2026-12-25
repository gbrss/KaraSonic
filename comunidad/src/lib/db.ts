import { env } from 'cloudflare:workers';

type V = string | number | null;
export const uno = <T>(sql: string, ...v: V[]) => env.DB.prepare(sql).bind(...v).first<T>();
export const todos = async <T>(sql: string, ...v: V[]) => (await env.DB.prepare(sql).bind(...v).all<T>()).results;
export const hacer = (sql: string, ...v: V[]) => env.DB.prepare(sql).bind(...v).run();
export const orden = (sql: string, ...v: V[]) => env.DB.prepare(sql).bind(...v);
export const lote = (...o: D1PreparedStatement[]) => env.DB.batch(o);
export const ahora = () => Date.now();

/** Cuenta un intento y dice si todavía se puede. Se renueva cada día. */
export async function permitido(que: string, quien: string, tope: number) {
  const dia = new Date().toISOString().slice(0, 10);
  const r = await uno<{ n: number }>(
    'INSERT INTO limites (clave, n, vence) VALUES (?, 1, ?) ON CONFLICT(clave) DO UPDATE SET n = n + 1 RETURNING n',
    `${que}:${quien}:${dia}`, ahora() + 2 * 864e5,
  );
  if (Math.random() < 0.02) await hacer('DELETE FROM limites WHERE vence < ?', ahora());
  return (r?.n ?? 1) <= tope;
}
