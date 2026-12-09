# PeluClick — Turnos de peluquería con Django

**Programación 2 · Tecnicatura Universitaria en Programación · UTN FRLP**
**Comisión TUP11 · Grupo 5 · Proyecto N.º 9: Peluquería**

Sistema web para gestionar los turnos de una peluquería: clientes,
servicios, estilistas y la agenda de turnos, con las reglas de negocio
propias del rubro (horario de atención y estilistas que no pueden atender
dos turnos a la vez).

---

## 1. Objetivos

- Registrar **clientes**, **servicios** y **estilistas** con altas, bajas,
  modificaciones y consultas (CRUD completo).
- Dar, reprogramar, confirmar, completar y cancelar **turnos**.
- Validar los datos en el **modelo** (DNI, teléfono, precios, duraciones, fechas).
- Aplicar las **reglas de negocio** en una capa de servicios separada de las vistas.
- Proteger la gestión con **login/logout** y ofrecer un **admin** personalizado.

## 2. Integrantes y roles

| Integrante | Legajo | GitHub | Rol principal |
| --- | --- | --- | --- |
| GIOVANNINI Francisco | 37117 | flipante | Backend: modelos, reglas de negocio (`turnos/servicios.py`) e integración |
| IRIBARREN Bautista | 37115 | Bautista707 | Frontend: plantillas, Bootstrap, estilos y admin |
| LÓPEZ OSORNIO Joaquín | 37114 | JoaquinLopezOsornio | Testing y documentación: tests, `cargar_demo` y README |

> Los roles indican quién coordinó cada área. Como pide la metodología de la
> cátedra, todos los integrantes participan del código, la revisión y la
> integración, y todos pueden explicar el proyecto completo.

## 3. Estructura del proyecto

Se sigue el **molde común** de la cátedra (personas → recursos → operaciones):

| App | Rol en el molde | Entidades | Equivale en el BANCO a |
| --- | --- | --- | --- |
| `clientes` | Personas | `Cliente` | `Persona` |
| `servicios` | Recursos | `Servicio`, `Estilista` | `Cuenta` |
| `turnos` | Operaciones | `Turno` | `Movimiento` |

Las dependencias van en una sola dirección: **`turnos` → `clientes` y `servicios`**.
`clientes` y `servicios` no se conocen entre sí.

```text
PELUQUERIA_TUP11_G5/
├── manage.py
├── requirements.txt
├── peluqueria/              # configuración del proyecto
│   ├── settings.py
│   ├── urls.py              # rutas principales
│   ├── validadores.py       # validadores de DNI, teléfono y nombre
│   ├── formularios.py       # mixin que aplica Bootstrap a los formularios
│   └── vistas.py            # vistas genéricas reutilizadas (búsqueda, baja protegida)
├── clientes/                # app 1: models, forms, views, urls, admin, tests
├── servicios/               # app 2: Servicio + Estilista (ManyToMany)
├── turnos/                  # app 3: Turno
│   ├── servicios.py         # capa de reglas de negocio
│   └── management/commands/cargar_demo.py
├── templates/               # base.html, includes/, una carpeta por app
└── static/                  # css/estilos.css, img/logo.svg
```

### Modelos y relaciones

```text
Cliente 1 ──── N Turno N ──── 1 Estilista N ──── M Servicio
                    N                                 1
                    └──────────────── 1 ──────────────┘
```

- **`Cliente`**: nombre, apellido, DNI (único), teléfono, email, fecha de alta.
- **`Servicio`**: nombre (único), descripción, duración en minutos (10 a 240), precio (> 0), activo.
- **`Estilista`**: nombre, apellido, teléfono, activo y los **servicios que realiza** (`ManyToManyField`).
- **`Turno`**: cliente, estilista y servicio (`ForeignKey` con `PROTECT`), fecha y hora, estado y observaciones.

Todos los modelos tienen `__str__()`, `Meta` (orden y nombres en español) y migraciones.

### Validaciones en el modelo

Se definen con validadores de campo y `clean()`, por lo que se aplican desde la web, el admin y los tests:

- DNI de 7 u 8 dígitos, sin repetirse.
- Teléfono de 8 a 15 dígitos.
- Nombres y apellidos solo con letras.
- Precio mayor que 0 y duración entre 10 y 240 minutos.
- No se dan ni se reprograman turnos para una fecha pasada.

### Reglas de negocio (`turnos/servicios.py`)

1. **Horario de atención**: el turno empieza a las 9:00 o después y termina a las 20:00 o antes (según la duración del servicio).
2. **El estilista no atiende dos turnos a la vez**: no se superponen turnos activos del mismo estilista.
3. **El estilista debe realizar el servicio** y estar activo.

Además, los estados siguen un orden fijo:
`pendiente → confirmado → completado` (o `cancelado` desde pendiente o confirmado).
Un turno cancelado libera el horario.

## 4. Funcionalidades

| Sección | URL | Qué permite | ¿Login? |
| --- | --- | --- | --- |
| Inicio | `/` | Catálogo de servicios y, con login, agenda e indicadores del día | No |
| Clientes | `/clientes/` | Listado con buscador, alta, detalle con historial, edición y baja | Sí |
| Servicios | `/servicios/` | Catálogo, alta, edición y baja | Solo para modificar |
| Estilistas | `/servicios/estilistas/` | Listado, alta con servicios, edición y baja | Solo para modificar |
| Turnos | `/turnos/` | Listado con filtros, alta, detalle, reprogramación, cambio de estado y baja | Sí |
| Login | `/cuentas/login/` | Ingreso y salida del sistema | — |
| Admin | `/admin/` | Panel de administración personalizado | Staff |

**Diseño**: `base.html` con `{% block %}`, `{% extends %}` en todas las páginas e
`{% include %}` para el menú, los mensajes, el pie, los campos de formulario, el
buscador, la paginación y la tabla de turnos. Se usan Bootstrap 5 (responsive),
Bootstrap Icons, estilos propios en `static/css/estilos.css` y un logo SVG propio.

**Admin personalizado**: `list_display`, `search_fields`, `list_filter`,
`date_hierarchy`, `list_editable`, `filter_horizontal`, `autocomplete_fields` y
acciones para confirmar o cancelar varios turnos a la vez.

## 5. Instalación y ejecución

Requisitos: **Python 3.12 o superior** (probado con 3.14) y **VS Code** con la extensión *Python*.

```powershell
# 1. Entrar a la carpeta del proyecto
cd PROYECTOS/PELUQUERIA_TUP11_G5

# 2. Crear y activar el entorno virtual
py -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Instalar dependencias
pip install -r requirements.txt

# 4. Crear la base de datos
python manage.py migrate

# 5. (Opcional) Cargar datos de ejemplo
python manage.py cargar_demo

# 6. Levantar el servidor
python manage.py runserver
```

Abrir <http://127.0.0.1:8000/>.

`cargar_demo` crea un **usuario de prueba solo para desarrollo** con acceso al admin:

- Usuario: `recepcion`
- Contraseña: `peluqueria2026`

Para empezar de cero: `python manage.py cargar_demo --borrar`.
Para crear un usuario propio: `python manage.py createsuperuser`.

> Si PowerShell no deja activar el entorno (`Activate.ps1`), ejecutar una vez
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, o usar directamente
> `.\.venv\Scripts\python.exe manage.py runserver`.
> En VS Code: `Ctrl+Shift+P` → *Python: Select Interpreter* → elegir `.venv`.

## 6. Tests

```powershell
python manage.py test
```

Hay **48 tests** con `TestCase`, agrupados por app:

- `clientes/tests.py`: validaciones del modelo (casos válidos e inválidos) y el CRUD por la web.
- `servicios/tests.py`: validaciones de `Servicio` y `Estilista`, relación ManyToMany y permisos.
- `turnos/tests.py`: cada regla de negocio (caso válido e inválido), los estados, las vistas, los
  filtros del listado con valores inválidos, que el admin respete las reglas y `cargar_demo`.

Las reglas de negocio se aplican igual desde el sitio y desde el admin: los dos
pasan por `turnos/servicios.py`.

## 7. Dependencias

| Paquete | Versión | Uso |
| --- | --- | --- |
| Django | 6.1.3 | Framework web |
| asgiref, sqlparse, tzdata | ver `requirements.txt` | Dependencias de Django |
| Bootstrap 5.3 y Bootstrap Icons | CDN | Estilos y diseño responsive |

Base de datos: **SQLite** (incluida en Python).
