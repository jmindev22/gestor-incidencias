-- Para bases de datos creadas antes del inventario de equipos.
BEGIN;

ALTER TABLE equipos ADD COLUMN ubicacion TEXT NOT NULL DEFAULT '';

ALTER TABLE equipos DROP CONSTRAINT equipos_tipo_check;
ALTER TABLE equipos ADD CONSTRAINT equipos_tipo_check CHECK (
    tipo IN ('portatil', 'sobremesa', 'monitor', 'impresora', 'movil', 'router', 'switch', 'servidor', 'otro')
);

ALTER TABLE equipos DROP CONSTRAINT equipos_estado_check;
ALTER TABLE equipos ADD CONSTRAINT equipos_estado_check CHECK (
    estado IN ('disponible', 'asignado', 'comun', 'en_reparacion', 'retirado')
);

COMMIT;
