# Comunidad KaraSonic

Sitio y API de [karasonic.kadmiel.cl](https://karasonic.kadmiel.cl): entrar con Google, respaldar trabajos y compartir preparaciones de karaoke. Astro sobre Cloudflare Workers, con D1. Licencia GPL 3.0 o posterior.

**Qué viaja:** tiempos, voces y estilo. Nunca audio ni video. La letra se comparte como número de línea de LRCLIB, y cada equipo la busca ahí; el texto solo se publica si la persona declara que la canción es suya.

## Trabajar en tu equipo

```sh
npm install
cp .dev.vars.example .dev.vars      # y agrega GOOGLE_PRUEBA=http://127.0.0.1:9911, con cualquier GOOGLE_ID y GOOGLE_SECRETO
npm run db:local
node scripts/google-falso.mjs &     # un Google de mentira
npm run dev -- --port 4400
npm test && PLAYWRIGHT=playwright node scripts/punta-a-punta.mjs
```

Para conectar el programa a este servidor: `KARASONIC_COMUNIDAD=http://127.0.0.1:4400 python pc.py`.

## Publicar

1. Crear la base `karasonic-comunidad` en D1 y poner su `database_id` en `wrangler.jsonc`. Las tablas se crean solas al arrancar el sitio (`src/lib/esquema.ts`).
2. En Cloudflare, crear un Worker llamado `karasonic-comunidad` conectado a este repo, con carpeta raíz `comunidad`, compilación `npm run build` y publicación `npx wrangler deploy`. Cada push a `main` lo actualiza.
3. En Google Cloud, crear un cliente OAuth de tipo **Aplicación web** con la dirección de vuelta `https://karasonic.kadmiel.cl/entrar/listo`. Solo usa los permisos `openid` y `email`.
4. Guardar los secretos en el Worker: `GOOGLE_ID`, `GOOGLE_SECRETO` (o `GOOGLE_SECRET`) y `ADMIN_CORREOS` (quienes ven el panel, en el ⚙ del pie de página).
5. Actualizar `PRIVACIDAD.md` y recién entonces publicar la versión de KaraSonic que trae la sección Comunidad.

`GOOGLE_PRUEBA` es solo para pruebas: nunca va en producción.
