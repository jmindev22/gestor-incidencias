CREATE TABLE usuarios (
    id SERIAL PRIMARY KEY,
    nombre TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    rol TEXT NOT NULL DEFAULT 'empleado' CHECK (rol IN ('empleado', 'tecnico', 'admin')),
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    pendiente BOOLEAN NOT NULL DEFAULT FALSE,
    cambiar_password BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE equipos (
    id SERIAL PRIMARY KEY,
    codigo TEXT NOT NULL UNIQUE,
    tipo TEXT NOT NULL CHECK (
        tipo IN ('portatil', 'sobremesa', 'monitor', 'impresora', 'movil', 'router', 'switch', 'servidor', 'otro')
    ),
    marca TEXT NOT NULL,
    modelo TEXT NOT NULL,
    numero_serie TEXT UNIQUE,
    estado TEXT NOT NULL DEFAULT 'disponible' CHECK (
        estado IN ('disponible', 'asignado', 'comun', 'en_reparacion', 'retirado')
    ),
    ubicacion TEXT NOT NULL DEFAULT '',
    usuario_id INTEGER REFERENCES usuarios (id)
);

-- Impacto y urgencia: 1 alta, 2 media, 3 baja.
-- Prioridad: de 1 (critica) a 5 (muy baja).
CREATE TABLE incidencias (
    id SERIAL PRIMARY KEY,
    titulo TEXT NOT NULL,
    descripcion TEXT NOT NULL,
    estado TEXT NOT NULL DEFAULT 'abierta' CHECK (estado IN ('abierta', 'en_curso', 'resuelta', 'cerrada')),
    impacto INTEGER NOT NULL CHECK (impacto BETWEEN 1 AND 3),
    urgencia INTEGER NOT NULL CHECK (urgencia BETWEEN 1 AND 3),
    prioridad INTEGER GENERATED ALWAYS AS (impacto + urgencia - 1) STORED,
    creada_por INTEGER NOT NULL REFERENCES usuarios (id),
    tecnico_id INTEGER REFERENCES usuarios (id),
    equipo_id INTEGER REFERENCES equipos (id),
    creada_en TIMESTAMPTZ NOT NULL DEFAULT now(),
    resuelta_en TIMESTAMPTZ
);

CREATE TABLE comentarios (
    id SERIAL PRIMARY KEY,
    incidencia_id INTEGER NOT NULL REFERENCES incidencias (id) ON DELETE CASCADE,
    usuario_id INTEGER NOT NULL REFERENCES usuarios (id),
    texto TEXT NOT NULL,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE historial (
    id SERIAL PRIMARY KEY,
    incidencia_id INTEGER NOT NULL REFERENCES incidencias (id) ON DELETE CASCADE,
    usuario_id INTEGER NOT NULL REFERENCES usuarios (id),
    accion TEXT NOT NULL,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE tokens (
    id SERIAL PRIMARY KEY,
    usuario_id INTEGER NOT NULL REFERENCES usuarios (id) ON DELETE CASCADE,
    nombre TEXT NOT NULL,
    token_hash TEXT NOT NULL UNIQUE,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT now(),
    usado_en TIMESTAMPTZ
);

CREATE TABLE intentos (
    id SERIAL PRIMARY KEY,
    tipo TEXT NOT NULL CHECK (tipo IN ('login', 'registro')),
    ip TEXT NOT NULL,
    email TEXT NOT NULL DEFAULT '',
    creado_en TIMESTAMPTZ NOT NULL DEFAULT now()
);
