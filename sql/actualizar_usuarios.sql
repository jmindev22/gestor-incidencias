-- Para bases de datos creadas antes de la gestión de usuarios.
BEGIN;

ALTER TABLE usuarios ADD COLUMN activo BOOLEAN NOT NULL DEFAULT TRUE;
ALTER TABLE usuarios ADD COLUMN cambiar_password BOOLEAN NOT NULL DEFAULT FALSE;

COMMIT;
