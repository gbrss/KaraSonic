/// <reference path="../.astro/types.d.ts" />
import type { Usuario } from './lib/sesion';

declare global {
  namespace App {
    interface Locals {
      usuario?: Usuario;
      admin: boolean;
    }
  }
  namespace Cloudflare {
    interface Env {
      DB: D1Database;
      GOOGLE_ID?: string;
      GOOGLE_SECRETO?: string;
      GOOGLE_SECRET?: string;
      ADMIN_CORREOS?: string;
      /** Solo para las pruebas en tu equipo: reemplaza las direcciones de Google. */
      GOOGLE_PRUEBA?: string;
    }
  }
}
