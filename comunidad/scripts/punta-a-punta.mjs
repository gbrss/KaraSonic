// Recorre la comunidad completa contra el servidor local y el Google de mentira (scripts/google-falso.mjs).
import assert from 'node:assert/strict';
import http from 'node:http';
import { createHash, randomBytes } from 'node:crypto';
import { createRequire } from 'node:module';
const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT || 'playwright');
const S = process.env.SITIO || 'http://127.0.0.1:4400', FOTOS = process.env.FOTOS;
const b = await chromium.launch(), bien = (t) => console.log('✓', t);
const api = async (llave, ruta, metodo = 'GET', d, extra = {}) => { const r = await fetch(S + '/api/' + ruta, { method: metodo, headers: { ...(llave && { Authorization: 'Bearer ' + llave }), ...extra }, body: d && JSON.stringify(d) }); return { n: r.status, ...(await r.json().catch(() => ({}))) }; };

async function persona(correo, apodo) {
  await fetch('http://127.0.0.1:9911/quien?es=' + encodeURIComponent(correo));
  const c = await b.newContext({ viewport: { width: 1280, height: 850 } }), p = await c.newPage();
  p.on('pageerror', (e) => { throw e; });
  const verificador = randomBytes(32).toString('base64url'), estado = randomBytes(16).toString('base64url'), reto = createHash('sha256').update(verificador).digest('base64url');
  const vuelta = new Promise((si) => { const s = http.createServer((q, r) => { r.end('ok'); if (q.url.startsWith('/comunidad/vuelta')) { s.close(); si(new URL(q.url, 'http://x').searchParams); } }).listen(0, '127.0.0.1', () => (p.puerto = s.address().port)); });
  while (!p.puerto) await new Promise((r) => setTimeout(r, 20));
  await p.goto(`${S}/conectar?reto=${reto}&puerto=${p.puerto}&estado=${estado}&equipo=PC de ${apodo}`);
  await p.click('text=Continuar con Google'); await p.waitForURL('**/cuenta/apodo**');
  await p.fill('[name=apodo]', 'a b'); await p.click('text=Guardar'); await p.waitForSelector('#error:not(:empty)');
  await p.fill('[name=apodo]', apodo); await p.click('text=Guardar'); await p.waitForSelector('text=¿Conectar KaraSonic?');
  if (FOTOS && apodo === 'Jefe') await p.screenshot({ path: FOTOS + '/conectar.png' });
  await p.click('button:text-is("Conectar")'); const q = await vuelta;
  assert.equal(q.get('estado'), estado);
  assert.equal((await api('', 'conectar', 'POST', { codigo: q.get('codigo'), verificador: 'otro' })).n, 401);  // y el código queda quemado
  assert.equal((await api('', 'conectar', 'POST', { codigo: q.get('codigo'), verificador })).n, 401);
  const v2 = p.waitForRequest((r) => r.url().includes('/comunidad/vuelta')); await p.goto(`${S}/conectar?reto=${reto}&puerto=${p.puerto}&estado=${estado}&equipo=PC de ${apodo}`); await p.click('button:text-is("Conectar")').catch(() => {});
  const r = await api('', 'conectar', 'POST', { codigo: new URL((await v2).url()).searchParams.get('codigo'), verificador, equipo: 'PC de ' + apodo });
  assert.equal(r.apodo, apodo); return { c, p, llave: r.token };
}
const prep = (d = 0, mas = {}) => ({ titulo: 'Marea alta', artista: 'Los Faroles', video: 'AAAAAAAAAA1', duracion: 215, grabacion: 'estudio', lrclib: 77, lineas: Array.from({ length: 20 }, (_, i) => [5 + i * 6 + d, [1, 2, 4, 3][i % 4], i]), estilo: { color: 'azul', escena: 'synthwave', efectos: ['notas'] }, ...mas });

const jefe = await persona('jefe@ejemplo.cl', 'Jefe'), cata = await persona('cata@ejemplo.cl', 'Cata'); bien('entrar con Google, apodo y conectar el programa');
assert.equal((await api('', 'trabajos')).n, 401); assert.equal((await api('f'.repeat(64), 'trabajos')).n, 401);

const t = await api(cata.llave, 'trabajos', 'POST', { clave: 'yt:AAAAAAAAAA1', titulo: 'Marea alta', duracion: 215, datos: { letra: '[00:05.00] uno' } });
await api(cata.llave, 'trabajos', 'POST', { clave: 'yt:AAAAAAAAAA1', titulo: 'Marea alta', duracion: 215, datos: { letra: '[00:05.00] dos' } });
assert.ok((await api(cata.llave, 'trabajos', 'POST', { clave: 'yt:AAAAAAAAAA1', titulo: 'Marea alta', duracion: 215, datos: { letra: '[00:05.00] dos' } })).igual);
const vs = (await api(cata.llave, `trabajos/${t.id}?versiones`)).versiones; assert.equal(vs.length, 2);
assert.equal((await api(cata.llave, `trabajos/${t.id}?version=${vs[1].id}`)).datos.letra, '[00:05.00] uno');
assert.equal((await api(jefe.llave, `trabajos/${t.id}`)).n, 404); assert.equal((await api(jefe.llave, `trabajos/${t.id}`, 'DELETE')).n, 404); bien('respaldo con versiones, y nadie ve lo ajeno');

const a = await api(cata.llave, 'preparaciones', 'POST', prep()); assert.equal(a.n, 200, JSON.stringify(a));
const igual = await api(jefe.llave, 'preparaciones', 'POST', prep(0.1)); assert.equal(igual.igual, 'Cata'); assert.equal(igual.id, a.id);
const mejor = await api(jefe.llave, 'preparaciones', 'POST', prep(1, { origen: a.id })); assert.notEqual(mejor.id, a.id);
assert.ok((await api(jefe.llave, 'preparaciones', 'POST', prep(1.5))).actualizada);
let l = (await api('', 'buscar?q=faroles marea')).preparaciones; assert.equal(l.length, 1); assert.equal(l[0].versiones, 2); assert.equal(l[0].votos, 1);
assert.equal((await api('', 'buscar?q=%25')).preparaciones.length, 1);
l = (await api('', 'buscar?video=AAAAAAAAAA1')).preparaciones; assert.equal(l.find((x) => x.id === mejor.id).origen_autor, 'Cata'); bien('una ficha por canción, repetidas como voto y mejoras con crédito');
const con = await api('', 'preparaciones/' + a.id); assert.ok(con.datos.lineas.every((x) => x.length === 3)); assert.ok(!JSON.stringify(con).includes('ejemplo.cl')); bien('no se publica el texto ni el correo');
assert.equal((await api(cata.llave, `preparaciones/${a.id}/voto`, 'POST', {})).n, 400);
for (const si of [true, true]) await api(cata.llave, `preparaciones/${mejor.id}/voto`, 'POST', { si }); await api(cata.llave, `preparaciones/${mejor.id}/uso`, 'POST', {}); await api(cata.llave, `preparaciones/${mejor.id}/favorito`, 'POST', {});
l = await api(cata.llave, 'preparaciones/' + mejor.id); assert.deepEqual([l.votos, l.usos, l.favorita, l.mi_voto], [1, 1, 1, 1]); bien('un voto por persona, y no por lo propio');
assert.equal((await api(jefe.llave, 'preparaciones/' + a.id, 'DELETE')).n, 404);
for (const malo of [{ lineas: [] }, { video: 'x' }, { titulo: '' }, { lrclib: -1 }, { lineas: Array(500).fill([1, 1, 1]) }]) assert.equal((await api(cata.llave, 'preparaciones', 'POST', prep(0, malo))).n, 400);
await api(cata.llave, 'preparaciones', 'POST', prep(0, { titulo: '<script>alert(1)</script>', artista: 'Prueba', video: 'BBBBBBBBBB2', propia: true, lineas: prep().lineas.map((x) => [x[0], 1, -1, 'mi <b>verso</b>']) })); bien('rechaza datos raros');

const galleta = (await cata.c.cookies()).map((x) => `${x.name}=${x.value}`).join('; ');
assert.equal((await fetch(S + '/api/yo', { method: 'POST', headers: { Cookie: galleta, Origin: 'https://malo.cl' }, body: '{}' })).status, 403);
assert.equal((await fetch(S + '/api/yo', { method: 'POST', headers: { Cookie: galleta }, body: '{}' })).status, 403);
assert.equal((await fetch(S + '/admin', { headers: { Cookie: galleta } })).status, 403); assert.equal((await fetch(S + '/admin', { redirect: 'manual' })).status, 302);
assert.equal((await fetch(S + '/admin', { headers: { Authorization: 'Bearer ' + jefe.llave }, redirect: 'manual' })).status, 302); bien('otros sitios no pueden actuar por ti, y el panel es solo para quien corresponde');

const p = cata.p; await p.goto(S + '/c/los-faroles-marea-alta'); assert.equal(await p.locator('main li').count(), 2);
for (const [prop, que] of [['og:image', '/og.jpg'], ['og:title', 'Marea alta']]) assert.ok((await p.getAttribute(`meta[property="${prop}"]`, 'content')).includes(que));
if (FOTOS) await p.screenshot({ path: FOTOS + '/cancion.png', fullPage: true });
await p.click(`#${CSS_(mejor.id)} [data-accion=voto]`); await p.waitForSelector(`#${CSS_(mejor.id)} [aria-pressed=false][data-accion=voto]`);
await p.click(`#${CSS_(mejor.id)} [data-reportar]`); await p.selectOption('[name=motivo]', 'sincronia'); await p.fill('[name=detalle]', 'Va tarde <i>'); await p.click('dialog >> text=Enviar'); await p.waitForSelector('#nota:not([hidden])');
await p.goto(S + '/reclamo?id=' + a.id); await p.fill('[name=correo]', 'sello@ejemplo.com'); await p.fill('[name=detalle]', 'Es una obra nuestra, sin permiso'); await p.click('text=Enviar reclamo'); await p.waitForSelector('text=Recibimos tu reclamo'); bien('votar, reportar y reclamar desde la web');

const j = jefe.p; j.on('dialog', (d) => d.accept()); await j.goto(S + '/admin'); assert.equal(await j.locator('text=Reportó').count(), 2);
if (FOTOS) await j.screenshot({ path: FOTOS + '/panel.png', fullPage: true });
await j.locator('li:has-text("sello@ejemplo.com") >> text=Retirar').click(); await j.waitForLoadState();
assert.equal((await api('', 'preparaciones/' + a.id)).n, 404); assert.equal((await api(cata.llave, 'preparaciones', 'POST', prep())).n, 403); assert.equal((await api(cata.llave, 'preparaciones/' + a.id, 'DELETE')).n, 404); bien('lo retirado no se ve ni se puede volver a subir');

await p.goto(S + '/'); if (FOTOS) { await p.waitForTimeout(800); await p.screenshot({ path: FOTOS + '/portada.png', fullPage: true }); }
await p.goto(S + '/cuenta'); if (FOTOS) await p.screenshot({ path: FOTOS + '/cuenta.png', fullPage: true });
for (const r of ['/', '/c/los-faroles-marea-alta', '/u/Jefe', '/cuenta', '/entrar', '/terminos', '/privacidad', '/reclamo', '/nada', '/?q=marea']) for (const w of [390, 1280]) { await p.setViewportSize({ width: w, height: 800 }); await p.goto(S + r); assert.ok((await p.evaluate(() => document.documentElement.scrollWidth)) <= w, r + ' se desborda en ' + w); }
if (FOTOS) { await p.setViewportSize({ width: 390, height: 800 }); await p.goto(S + '/c/los-faroles-marea-alta'); await p.screenshot({ path: FOTOS + '/celular.png', fullPage: true }); } bien('todas las páginas caben en celular y escritorio');
const ex = await (await cata.c.request.get(S + '/cuenta/exportar')).json(); assert.equal(ex.cuenta.correo, 'cata@ejemplo.cl'); assert.equal(ex.trabajos.length, 1);
await p.goto(S + '/cuenta'); await p.click('summary:has-text("Borrar mi cuenta")'); await p.fill('[name=seguro]', 'BORRAR'); await p.click('text=Borrar todo'); await p.waitForURL('**/?adios=1');
assert.equal((await api(cata.llave, 'yo')).n, 401); l = await api('', 'preparaciones/' + mejor.id); assert.deepEqual([l.votos, l.usos, l.origen], [0, 0, null]); assert.equal((await fetch(S + '/u/Cata')).status, 404); bien('exportar y borrar la cuenta, sin dejar rastro');
await b.close(); console.log('Todo bien');
function CSS_(id) { return /^\d/.test(id) ? `\\3${id[0]} ${id.slice(1)}` : id; }
