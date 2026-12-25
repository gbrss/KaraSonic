import { defineConfig } from 'astro/config';
import cloudflare from '@astrojs/cloudflare';
import tailwindcss from '@tailwindcss/vite';

export default defineConfig({
  output: 'server',
  adapter: cloudflare({ imageService: 'passthrough' }),
  site: 'https://karasonic.kadmiel.cl',
  // El origen se revisa en src/middleware.ts: la API con token se llama desde el programa, sin origen.
  security: { checkOrigin: false },
  vite: { plugins: [tailwindcss()] },
});
