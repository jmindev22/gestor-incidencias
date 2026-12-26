# Gestor de incidencias

Aplicación web para gestionar las incidencias informáticas y el inventario de equipos de una empresa pequeña.

**Estado:** en desarrollo. De momento están la estructura del proyecto y las tablas de la base de datos.

## Tecnologías

- Python y Flask
- PostgreSQL
- pytest

## Instalación

Necesitas Python 3.10 o superior y PostgreSQL. Los comandos son para PowerShell.

1. Crea el entorno virtual e instala las dependencias:

   ```powershell
   python -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   ```

2. Crea el usuario y las bases de datos de desarrollo:

   ```powershell
   psql -U postgres -h localhost -f sql/crear_bd.sql
   ```

3. Copia `.env.example` como `.env`:

   ```powershell
   Copy-Item .env.example .env
   ```
