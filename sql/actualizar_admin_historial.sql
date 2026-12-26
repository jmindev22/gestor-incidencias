-- Para bases de datos creadas antes de tener administradores e historial.
BEGIN;

ALTER TABLE usuarios DROP CONSTRAINT usuarios_rol_check;
ALTER TABLE usuarios ADD CONSTRAINT usuarios_rol_check CHECK (rol IN ('empleado', 'tecnico', 'admin'));

CREATE TABLE historial (
    id SERIAL PRIMARY KEY,
    incidencia_id INTEGER NOT NULL REFERENCES incidencias (id) ON DELETE CASCADE,
    usuario_id INTEGER NOT NULL REFERENCES usuarios (id),
    accion TEXT NOT NULL,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO historial (incidencia_id, usuario_id, accion, creado_en)
SELECT id, creada_por, 'crea la incidencia', creada_en FROM incidencias;

COMMIT;
