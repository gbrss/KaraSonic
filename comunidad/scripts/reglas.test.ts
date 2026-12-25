import assert from 'node:assert/strict';
import test from 'node:test';
import { apodoValido, iguales, plano, revisar, ruta } from '../src/lib/reglas.ts';
import { interna } from '../src/lib/rutas.ts';

const base = (cambio = 0, mas = {}) => ({ lrclib: 7, lineas: [[1 + cambio, 1, 0], [4 + cambio, 2, 1], [8 + cambio, 3, 2], [12 + cambio, 1, 3]], estilo: { color: 'rosa' }, ...mas });
test('acepta una preparación normal y cuenta sus voces', () => { const r = revisar(base()); assert.equal(r.voces, 2); assert.equal(r.datos.lineas.length, 4); });
test('no deja pasar texto si la canción no es propia', () => { const d = base(); (d.lineas as any)[0].push('una letra'); assert.deepEqual(revisar(d).datos.lineas[0], [1, 1, 0]); });
test('descarta estilos desconocidos', () => assert.deepEqual(revisar(base(0, { estilo: { color: '<b>', tam: 'grande', otra: 1 } })).datos.estilo, { tam: 'grande' }));
test('rechaza tiempos desordenados o absurdos', () => { for (const l of [[[5, 1, 0], [4, 1, 1], [6, 1, 2], [7, 1, 3]], [[NaN, 1, 0], [4, 1, 1], [6, 1, 2], [7, 1, 3]], [[1, 9, 0], [4, 1, 1], [6, 1, 2], [7, 1, 3]]]) assert.throws(() => revisar(base(0, { lineas: l }))); });
test('reconoce repetidas y distingue mejoras', () => {
  const a = revisar(base()).datos;
  assert.ok(iguales(a, revisar(base(0.1)).datos)); assert.ok(!iguales(a, revisar(base(0.6)).datos));
assert.ok(iguales(a, revisar(base(0.6, { estilo: { adelanto: -0.6 } })).datos)); assert.ok(!iguales(a, revisar(base(0.6, { estilo: { adelanto: 0.6 } })).datos));
});
test('acepta pausas y líneas repartidas', () => { const r = revisar(base(0, { lineas: [[1, 1, 0, 0, 2], [3, 2, 0, 2, 5], [4, 1, 1], [6, 1, 2], [8, 1, -1]] })); assert.deepEqual(r.datos.lineas[1], [3, 2, 0, 2, 5]); assert.equal(r.datos.lineas[4][2], -1); });
test('rutas y nombres', () => { assert.equal(plano('Ñandú  ¡Qué Fé!'), 'nandu que fe'); assert.equal(ruta('Los Faroles — Marea alta'), 'los-faroles-marea-alta'); assert.ok(apodoValido('Cata_99')); assert.ok(!apodoValido('a b')); assert.ok(!apodoValido('KaraSonic')); });
test('nunca sigue a otro sitio', () => { for (const v of ['//malo.cl', 'https://malo.cl', '/\\malo.cl', 'javascript:1', null]) assert.equal(interna(v), '/cuenta'); assert.equal(interna('/c/x?a=1'), '/c/x?a=1'); });
