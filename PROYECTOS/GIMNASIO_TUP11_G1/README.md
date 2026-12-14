# GymControl - Sistema de gestión integral para gimnasios

Desarrollado por **Pochina Labs** (TUP 11 - Grupo 1) para **UTN Fitness**.

Proyecto integrador de Programación 2 (UTN FRLP).

Sistema web en Django para administrar un gimnasio: socios, clases semanales con su entrenador, inscripciones y avisos. Tiene dos partes:

- **Gestión**, para el personal del gimnasio (staff y entrenadores).
- **Sistema del socio**, donde cada socio ve su semana y se inscribe a clases.

## Integrantes y roles

| Integrante | Rol |
|---|---|
| CINALLI, Guadalupe | Backend - Socios, usuarios, roles y permisos, avisos, sistema del socio, tests, colaboración en el frontend |
| GREGORI, Ariel | Backend - Clases, inscripciones, bajas, panel de administración |
| CANALES, Ignacio | Frontend - Diseño de página, base del diseño del sitio |
| BARRIENTOS, Raquel | Marketing, planificación y testing |

## Funciones principales

**Gestión (personal)**
- Socios: alta, modificación, baja y reactivación. Búsqueda por DNI, apellido o teléfono, y filtro de activos e inactivos.
- Clases: alta, modificación y cancelación. Cada clase tiene actividad, horario, cupo, uno o más días y un entrenador a cargo. Al cancelar una clase o cambiarle el día o el horario, se avisa automáticamente a sus inscriptos. Un entrenador no puede tener dos clases que se superpongan (todas duran una hora).
- Inscripciones: alta y baja de socios en clases, controlando el cupo y que el socio esté activo y que no tenga otra clase en el mismo horario. También se puede dar de baja a todos los inscriptos de una clase, avisándoles el motivo.
- Avisos: se envían mensajes a todos los socios o a los de una clase. Llegan a las notificaciones del socio.
- Listas paginadas de a 10, con columnas que se ordenan.

**Sistema del socio**
- Mi semana: sus clases de lunes a domingo y cuál es la próxima.
- Inscribirme: elige un día y, con "Ver clase", ve los días, el horario y el profesor antes de inscribirse.
- Puede cancelar su inscripción.
- Notificaciones que llegan sin recargar la página.
- Mi cuenta: cambiar usuario y contraseña.

## Roles del sistema

| Rol | Qué puede hacer |
|---|---|
| Administrador | Todo. Desde `/admin/` crea usuarios, los asigna a un grupo y puede cambiar los permisos de cada grupo |
| Staff | Socios, clases (de cualquier entrenador), inscripciones y avisos de cualquier tipo |
| Entrenadores | Ven todas las clases, pero solo crean, editan, cancelan y ven inscriptos de las suyas. Mandan avisos del tipo "Mensaje" a los inscriptos de sus clases|
| Socio | Su propio sistema: Mi semana, Inscribirme y Mi cuenta |

Staff y Entrenadores son grupos de Django con sus permisos (`gimnasio/roles.py`).
Se crean solos al correr `migrate`. Cada pantalla de Gestión pide un permiso, y el
menú muestra solo lo que cada usuario puede usar.

## Modelos

| Modelo | App | Relaciones |
|---|---|---|
| `Socio` | socios | Uno a uno con `User` de Django |
| `Dia` | clases | Días de la semana, de lunes a domingo |
| `Clase` | clases | Muchos a muchos con `Dia` y clave foránea a `User` (el entrenador a cargo) |
| `Inscripcion` | inscripciones | Clave foránea a `Socio` y a `Clase`: une socios y clases en una relación muchos a muchos. Un socio no se puede inscribir dos veces a la misma clase |
| `Aviso` | avisos | El mensaje que escribe el personal |
| `Notificacion` | avisos | Clave foránea a `Aviso` y a `Socio`: cada socio recibe su copia del aviso y se guarda si la leyó |

## Estructura

```
GIMNASIO_TUP11_G1/
├── gimnasio/        Configuración, URLs, roles y permisos, paginación e inicio de sesión
├── socios/          Modelo, formularios y vistas de socios
├── clases/          Modelo, formularios y vistas de clases y días
├── inscripciones/   Inscripciones de Gestión y vistas del socio
├── avisos/          Avisos y notificaciones
├── templates/       Plantillas HTML: base.html y base_gestion.html, con extends, block e include
└── static/          CSS, JavaScript, imágenes y letras
```

## Dependencias

- Python 3.13
- Django 6.1.4, con `asgiref`, `sqlparse` y `tzdata` (están en `requirements.txt`)
- Base de datos SQLite
- Incluidas en `static/vendor`, funcionan sin internet: driver.js (guía de cada pantalla) y Tom Select (buscadores)

## Instalación

Desde la carpeta `GIMNASIO_TUP11_G1`, en PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
```

El usuario creado con `createsuperuser` es el administrador.

Si PowerShell no deja activar el entorno ("running scripts is disabled"), correr antes:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

## Ejecución

Cada vez que se abre una terminal nueva, hay que activar el entorno con `.venv\Scripts\Activate.ps1`.

```powershell
python manage.py runserver
```

| Dirección | Qué es |
|---|---|
| http://127.0.0.1:8000/ | Página del gimnasio |
| http://127.0.0.1:8000/ingresar/ | Inicio de sesión |
| http://127.0.0.1:8000/gestion/ | Gestión (solo personal) |
| http://127.0.0.1:8000/admin/ | Panel de administración |

## Usuarios

- **Administrador:** el que se crea con `createsuperuser`.
- **Staff y entrenadores:** el administrador los crea en `/admin/` → Usuarios. En cada uno marca
  **Activo** y **Es staff**, y lo agrega al grupo **Staff** o **Entrenadores**.
- **Socios:** al dar de alta un socio en Gestión se crea su usuario. El usuario y la contraseña
  iniciales son su DNI. La primera vez que entra, el sistema le pide cambiar la contraseña.
- Un socio dado de baja ya no puede ingresar: el sistema le avisa que su cuenta está dada de baja. Las páginas de Gestión no dejan entrar a los socios.

## Datos de demostración

Para probar el sistema con datos de ejemplo (socios, clases, inscripciones y avisos):

```powershell
python manage.py cargar_demo
```

Se puede correr más de una vez: lo que ya existe no se duplica. Para empezar de cero,
borrar `db.sqlite3` y correr `migrate`, `createsuperuser` y `cargar_demo`.

| Usuario | Contraseña | Rol |
|---|---|---|
| `recepcion` | `Gimnasio.2026` | Staff |
| `entrenador` | `Gimnasio.2026` | Entrenador |
| `entrenadora` | `Gimnasio.2026` | Entrenadora |
| `30111222` | `Gimnasio.2026` | Socia con clases y notificaciones (Lucía Fernández) |
| `31222333` | `31222333` | Socio nuevo: al entrar, el sistema le pide cambiar la contraseña (Martín Gómez) |
| `32333444` | `Gimnasio.2026` | Socio dado de baja: no puede ingresar (Diego Ruiz) |

Son datos de prueba: no usar estas contraseñas en un sistema real.

## Tests

```powershell
python manage.py test
```