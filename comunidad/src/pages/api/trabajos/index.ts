import { cuerpo, ruta } from '../../../lib/api';
import { guardarTrabajo, trabajos } from '../../../lib/datos';

export const GET = ruta(async (_, yo) => ({ trabajos: await trabajos(yo.id) }));
export const POST = ruta(async (c, yo) => guardarTrabajo(yo.id, await cuerpo(c)));
