# Gestor de incidencias

Aplicación web para gestionar las incidencias informáticas y el inventario de equipos de una empresa pequeña.

**Estado:** en desarrollo. Las cuentas y la gestión de incidencias ya funcionan. Falta el inventario de equipos.

## Qué se puede hacer

- **Empleados:** abrir incidencias, seguir las suyas, comentarlas y confirmar que están resueltas o reabrirlas.
- **Técnicos:** ver todas las incidencias, filtrarlas, asignarlas, corregir su prioridad y cambiar su estado.

La prioridad se calcula a partir del impacto y la urgencia. Cada incidencia pasa por estos estados: abierta, en curso, resuelta y cerrada.

## Tecnologías

- Python y Flask
- PostgreSQL
- HTML y Bootstrap
- pytest

## Instalación

Necesitas Python 3.10 o superior y PostgreSQL, con su carpeta `bin` en el PATH. Los comandos son para PowerShell.

1. Crea el entorno virtual e instala las dependencias:

   ```powershell
   python -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   ```

2. Crea el usuario y las bases de datos de desarrollo:

   ```powershell
   psql -U postgres -h localhost -f sql/crear_bd.sql
   ```

3. Copia `.env.example` como `.env` y cambia el valor de `SECRET_KEY`:

   ```powershell
   Copy-Item .env.example .env
   ```

4. Crea las tablas:

   ```powershell
   .venv\Scripts\python -m flask --app gestor init-db
   ```

## Uso

```powershell
.venv\Scripts\python -m flask --app gestor run
```

La aplicación queda disponible en http://127.0.0.1:5000.

Hay dos roles: empleado y técnico. Las cuentas creadas desde la web son siempre de empleado. Para crear un técnico:

```powershell
.venv\Scripts\python -m flask --app gestor crear-tecnico
```

## Tests

Usan la base de datos `gestor_incidencias_test`, así que no tocan los datos de desarrollo.

```powershell
.venv\Scripts\python -m pytest
```
