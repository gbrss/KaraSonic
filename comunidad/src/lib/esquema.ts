import { env } from 'cloudflare:workers';

// Las migraciones van dentro del sitio y se aplican solas al arrancar. Usa la misma tabla que Wrangler,
// así que también se pueden aplicar con `npm run db:remota` sin repetirlas.
const archivos = import.meta.glob<string>('../../migrations/*.sql', { query: '?raw', import: 'default', eager: true });
const migraciones = Object.entries(archivos).map(([ruta, sql]) => [ruta.split('/').pop()!, sql] as const).sort(([a], [b]) => (a < b ? -1 : 1));
/** Un comentario puede llevar punto y coma: se quitan antes de separar las órdenes. */
export const ordenes = (sql: string) => sql.replace(/--[^\n]*/g, '').split(';').map((s) => s.trim()).filter(Boolean);

let listo: Promise<void> | undefined;
async function aplicar() {
  await env.DB.prepare('CREATE TABLE IF NOT EXISTS d1_migrations (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE, applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL)').run();
  const hechas = async () => new Set((await env.DB.prepare('SELECT name FROM d1_migrations').all<{ name: string }>()).results.map((r) => r.name));
  let ya = await hechas();
  for (const [nombre, sql] of migraciones) {
    if (ya.has(nombre)) continue;
    try {  // todo o nada: el nombre se anota junto con las tablas
      await env.DB.batch([env.DB.prepare('INSERT INTO d1_migrations (name) VALUES (?)').bind(nombre), ...ordenes(sql).map((o) => env.DB.prepare(o))]);
    } catch (e) {
      ya = await hechas();
      if (!ya.has(nombre)) throw e;  // si está, otra copia del sitio la aplicó al mismo tiempo
    }
  }
}
export function preparar() {
  listo ??= aplicar().catch((e) => { listo = undefined; throw e; });
  return listo;
}
