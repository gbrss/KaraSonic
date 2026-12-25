import { conApodo, cuerpo, ruta } from '../../../lib/api';
import { publicar } from '../../../lib/datos';

export const POST = ruta(async (c, yo) => { conApodo(yo); return publicar(yo.id, await cuerpo(c)); });
