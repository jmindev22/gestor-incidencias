-- Solo para desarrollo en local. Ejecutar una vez con el usuario postgres.
CREATE ROLE gestor LOGIN PASSWORD 'gestor_dev';
CREATE DATABASE gestor_incidencias OWNER gestor;
CREATE DATABASE gestor_incidencias_test OWNER gestor;
