import { ruta } from '../../lib/api';
import { deAutor, favoritas } from '../../lib/datos';

export const GET = ruta(async (c, yo) => ({ preparaciones: c.url.searchParams.has('favoritas') ? await favoritas(yo.id) : await deAutor(yo.id, yo.id) }));
