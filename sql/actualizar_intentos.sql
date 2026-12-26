-- Para bases de datos creadas antes del límite de intentos.
CREATE TABLE intentos (
    id SERIAL PRIMARY KEY,
    tipo TEXT NOT NULL CHECK (tipo IN ('login', 'registro')),
    ip TEXT NOT NULL,
    email TEXT NOT NULL DEFAULT '',
    creado_en TIMESTAMPTZ NOT NULL DEFAULT now()
);
