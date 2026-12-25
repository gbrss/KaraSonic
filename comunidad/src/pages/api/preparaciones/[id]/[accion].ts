import { cuerpo, ruta } from '../../../../lib/api';
import { Falla, marcar, reportar } from '../../../../lib/datos';
import { MOTIVOS } from '../../../../lib/reglas';

const TABLAS = { voto: 'votos', uso: 'usos', favorito: 'favoritos' } as const;
export const POST = ruta(async (c, yo) => {
  const id = c.params.id!, accion = c.params.accion!;
  const d = await cuerpo(c, 5000);
  if (accion === 'reporte') {
    if (!(d.motivo in MOTIVOS)) throw new Falla('Elige un motivo');
    return reportar(id, { usuario: yo.id, ip: '' }, d.motivo, d.detalle);
  }
  if (!Object.hasOwn(TABLAS, accion)) throw new Falla('No existe', 404);
  await marcar(TABLAS[accion as keyof typeof TABLAS], id, yo.id, d.si !== false);
});
