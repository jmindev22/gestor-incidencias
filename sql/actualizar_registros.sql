-- Para bases de datos creadas antes de aprobar los registros.
ALTER TABLE usuarios ADD COLUMN pendiente BOOLEAN NOT NULL DEFAULT FALSE;
