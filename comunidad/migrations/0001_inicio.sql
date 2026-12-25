CREATE TABLE usuarios (
  id TEXT PRIMARY KEY,
  google TEXT NOT NULL UNIQUE,
  correo TEXT NOT NULL,
  apodo TEXT UNIQUE COLLATE NOCASE,
  bloqueado INTEGER NOT NULL DEFAULT 0,
  creado INTEGER NOT NULL
);
CREATE TABLE sesiones (
  id TEXT PRIMARY KEY,            -- SHA-256 del token: la base nunca guarda el token
  usuario TEXT NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
  tipo TEXT NOT NULL,             -- web | app
  equipo TEXT NOT NULL DEFAULT '',
  creado INTEGER NOT NULL,
  visto INTEGER NOT NULL,
  vence INTEGER NOT NULL
);
CREATE INDEX sesiones_usuario ON sesiones(usuario);
CREATE TABLE codigos (            -- de un solo uso, para pasar la sesión del navegador al programa
  id TEXT PRIMARY KEY,
  usuario TEXT NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
  reto TEXT NOT NULL,
  vence INTEGER NOT NULL
);

-- Privado: el respaldo de cada persona
CREATE TABLE trabajos (
  id TEXT PRIMARY KEY,
  usuario TEXT NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
  clave TEXT NOT NULL,            -- yt:ID o archivo:nombre, para reconocerlo en otro equipo
  titulo TEXT NOT NULL,
  video TEXT NOT NULL DEFAULT '',
  duracion REAL NOT NULL DEFAULT 0,
  datos TEXT NOT NULL,
  actualizado INTEGER NOT NULL,
  UNIQUE (usuario, clave)
);
CREATE TABLE trabajo_versiones (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  trabajo TEXT NOT NULL REFERENCES trabajos(id) ON DELETE CASCADE,
  datos TEXT NOT NULL,
  creado INTEGER NOT NULL
);
CREATE INDEX versiones_trabajo ON trabajo_versiones(trabajo, id);

-- Público: una ficha por canción y, adentro, las preparaciones
CREATE TABLE canciones (
  id TEXT PRIMARY KEY,
  ruta TEXT NOT NULL UNIQUE,
  titulo TEXT NOT NULL,
  artista TEXT NOT NULL,
  busca TEXT NOT NULL UNIQUE,     -- «artista titulo» sin tildes ni signos
  creado INTEGER NOT NULL
);
CREATE TABLE preparaciones (
  id TEXT PRIMARY KEY,
  cancion TEXT NOT NULL REFERENCES canciones(id) ON DELETE CASCADE,
  usuario TEXT NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
  video TEXT NOT NULL,
  duracion REAL NOT NULL,
  grabacion TEXT NOT NULL DEFAULT 'estudio',
  voces INTEGER NOT NULL DEFAULT 1,
  lineas INTEGER NOT NULL,
  propia INTEGER NOT NULL DEFAULT 0,   -- 1: trae el texto, porque declaró tener los derechos
  datos TEXT NOT NULL,
  origen TEXT REFERENCES preparaciones(id) ON DELETE SET NULL,
  votos INTEGER NOT NULL DEFAULT 0,
  usos INTEGER NOT NULL DEFAULT 0,
  estado TEXT NOT NULL DEFAULT 'visible',  -- visible | oculta
  creado INTEGER NOT NULL,
  actualizado INTEGER NOT NULL,
  UNIQUE (usuario, video)
);
CREATE INDEX prep_cancion ON preparaciones(cancion, estado);
CREATE INDEX prep_video ON preparaciones(video, estado);
CREATE TABLE votos (
  usuario TEXT NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
  preparacion TEXT NOT NULL REFERENCES preparaciones(id) ON DELETE CASCADE,
  PRIMARY KEY (usuario, preparacion)
) WITHOUT ROWID;
CREATE TABLE usos (
  usuario TEXT NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
  preparacion TEXT NOT NULL REFERENCES preparaciones(id) ON DELETE CASCADE,
  PRIMARY KEY (usuario, preparacion)
) WITHOUT ROWID;
CREATE TABLE favoritos (
  usuario TEXT NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
  preparacion TEXT NOT NULL REFERENCES preparaciones(id) ON DELETE CASCADE,
  creado INTEGER NOT NULL,
  PRIMARY KEY (usuario, preparacion)
) WITHOUT ROWID;

CREATE TABLE reportes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  preparacion TEXT NOT NULL REFERENCES preparaciones(id) ON DELETE CASCADE,
  usuario TEXT REFERENCES usuarios(id) ON DELETE SET NULL,
  correo TEXT NOT NULL DEFAULT '',   -- reclamos de titulares que no tienen cuenta
  motivo TEXT NOT NULL,
  detalle TEXT NOT NULL DEFAULT '',
  resuelto INTEGER NOT NULL DEFAULT 0,
  creado INTEGER NOT NULL
);
CREATE INDEX reportes_estado ON reportes(resuelto, creado);
CREATE TABLE bitacora (             -- todo lo que se hace desde el panel queda anotado
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  quien TEXT NOT NULL,
  accion TEXT NOT NULL,
  sobre TEXT NOT NULL,
  creado INTEGER NOT NULL
);
CREATE TABLE limites (
  clave TEXT PRIMARY KEY,           -- qué:quién:día
  n INTEGER NOT NULL,
  vence INTEGER NOT NULL
);
