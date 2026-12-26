# Gestor de incidencias

[![Tests](https://github.com/jmindev22/gestor-incidencias/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/jmindev22/gestor-incidencias/actions/workflows/tests.yml)

Aplicación web para gestionar las incidencias informáticas y el inventario de equipos de una empresa pequeña. Los empleados avisan de un problema, los técnicos lo resuelven y todo queda registrado.

Es un proyecto personal para practicar Python, SQL y pruebas automáticas. No está publicado en internet: se instala en local.

![Panel del administrador, con el recuento de incidencias por estado y las más urgentes](capturas/panel.png)

## Qué se puede hacer

- **Empleados:** abrir incidencias, seguir las suyas, comentarlas, confirmar que están resueltas o reabrirlas, y ver sus equipos.
- **Técnicos:** ver todas las incidencias, quedarse con las que no tienen técnico y gestionar las suyas: estado, prioridad y paso a otro compañero. También mantienen el inventario.
- **Administradores:** asignar y gestionar cualquier incidencia, mantener el inventario y gestionar las cuentas. No se les pueden asignar incidencias.

El panel de inicio cambia según el rol. Los listados tienen buscador, filtros y páginas, y los técnicos y administradores pueden exportarlos a CSV.

![Listado de incidencias con filtros, estados y fechas límite](capturas/listado.png)

Cada incidencia tiene una línea temporal con quién hizo cada cambio y cuándo.

<details>
<summary>Ver la ficha de una incidencia</summary>

![Ficha de una incidencia con su estado, su gestión y la línea temporal](capturas/incidencia.png)

</details>

Al abrir una incidencia se puede indicar el equipo afectado, y la ficha de cada equipo muestra las averías que ha tenido.

<details>
<summary>Ver el inventario</summary>

![Inventario de equipos con su tipo, código, estado y usuario](capturas/equipos.png)

</details>

### Prioridades y plazos

La prioridad se calcula a partir del impacto y la urgencia, y marca el plazo para resolver la incidencia:

| Prioridad | Plazo |
|---|---|
| Crítica | 4 horas |
| Alta | 8 horas |
| Media | 1 día |
| Baja | 3 días |
| Muy baja | 7 días |

## Tecnologías

- **Aplicación:** Python, Flask y Flask-WTF
- **Base de datos:** PostgreSQL, con SQL escrito a mano y psycopg
- **Interfaz:** plantillas Jinja, Bootstrap y CSS propio
- **Pruebas:** pytest y GitHub Actions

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

Quien se registra en la web es siempre empleado y no puede entrar hasta que un administrador aprueba su cuenta. El primer administrador se crea desde la terminal, y después puede crear el resto de cuentas en la página «Usuarios»:

```powershell
.venv\Scripts\python -m flask --app gestor crear-admin
```

Las cuentas que crea el administrador llevan una contraseña temporal, que hay que cambiar al entrar por primera vez.

Para tener datos con los que probar, este comando añade 12 equipos de ejemplo al inventario:

```powershell
.venv\Scripts\python -m flask --app gestor cargar-ejemplos
```

## API

Cada usuario crea sus tokens en «Mi cuenta» (su nombre, arriba a la derecha) y los envía en la cabecera `Authorization: Bearer <token>`. Por la API se ve lo mismo que en la web.

| Método | Ruta | Qué hace |
|---|---|---|
| GET | `/api/incidencias` | Lista las incidencias |
| GET | `/api/incidencias/<id>` | Muestra una incidencia |
| POST | `/api/incidencias` | Crea una incidencia |
| GET | `/api/equipos` | Lista los equipos |
| GET | `/api/equipos/<id>` | Muestra un equipo |

Los listados van por páginas (`?pagina=2`) y admiten los mismos filtros que la web, como `?mostrar=retrasadas` o `?buscar=impresora`.

Para crear una incidencia se envía un JSON. `equipo_id` es opcional; en `impacto` y `urgencia`, 1 es alto, 2 medio y 3 bajo.

```json
{"titulo": "No imprime", "descripcion": "Atasco de papel", "impacto": 2, "urgencia": 1}
```

## Seguridad

- Las contraseñas se guardan con scrypt y los tokens de la API con SHA-256, nunca en texto legible.
- Los formularios llevan un código contra CSRF.
- Tras 5 intentos fallidos de login con un email desde la misma conexión hay que esperar 15 minutos. También hay un máximo de 5 registros por hora.
- Los permisos se comprueban en el servidor en cada petición.

## Tests

GitHub Actions los ejecuta en cada subida a `main` y en cada pull request. En local usan la base de datos `gestor_incidencias_test`, así que no tocan los datos de desarrollo.

```powershell
.venv\Scripts\python -m pytest
```

## Limitaciones

- No se puede recuperar una contraseña olvidada.
- Los plazos cuentan también las noches y los fines de semana.
- No envía avisos por email.
