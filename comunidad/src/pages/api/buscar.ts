import { ruta } from '../../lib/api';
import { buscar, deCancion, deVideo } from '../../lib/datos';
import { VIDEO } from '../../lib/reglas';

export const GET = ruta(async (c) => {
  const q = c.url.searchParams, yo = c.locals.usuario?.id ?? '';
  const video = q.get('video') ?? '', cancion = q.get('cancion') ?? '';
  if (video) return { preparaciones: VIDEO.test(video) ? await deVideo(video, yo) : [] };
  if (cancion) return { preparaciones: await deCancion(cancion, yo) };
  return { preparaciones: await buscar((q.get('q') ?? '').slice(0, 100), yo, q.get('orden') === 'nuevas' ? 'nuevas' : 'mejores', 48) };
}, true);
