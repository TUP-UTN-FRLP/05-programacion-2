# MiOfi — Coworking TUP11 G8

Sistema de gestión de espacios de coworking hecho con Django (arquitectura
monolítica MVT, plantillas de Django y Bootstrap 5.3). Las reglas del proyecto
están en `reglas_del_proyecto_miofi.md`.

## Inicio local

La aplicación usa SQLite local (`db.sqlite3`), sin una base de datos remota.

Se necesita Python 3.12 o superior. Desde la carpeta del proyecto, cree el entorno
virtual (solo la primera vez) e instale las dependencias:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py cargar_demo
.\.venv\Scripts\python.exe manage.py runserver
```

Ejecute `cargar_demo` solo para la carga inicial de espacios y cuentas de prueba.
Después de bajar cambios del repositorio, vuelva a correr `migrate`.

Para correr las pruebas:

```powershell
.\.venv\Scripts\python.exe manage.py test
```

## Funcionalidades

- **Portada:** bienvenida institucional (editable por el Superadministrador),
  catálogo de espacios y acceso a la plataforma.
- **Acceso:** inicio de sesión con correo electrónico y contraseña para los tres
  roles (Usuario, Administrador y Superadministrador). Cada cuenta se dirige a
  su Espacio de trabajo. El registro de Usuario está en una página aparte.
- **Reservas:** primero se indican fecha, hora de inicio, duración y cantidad de
  personas, y se muestran solo los espacios libres que cumplen la capacidad.
  El sistema rechaza reservas en el pasado, fuera del horario de atención o
  superpuestas con otra reserva aceptada del mismo espacio. El Usuario ve el
  precio estimado (tarifa × horas) y puede modificar o cancelar sus reservas
  pendientes.
- **Administración:** los Administradores aceptan o deniegan reservas, crean
  reservas confirmadas a nombre de un Usuario, responden consultas y crean o
  dan de baja Usuarios. El Superadministrador además crea y da de baja
  Administradores; las bajas conservan el historial de actividad.
- **Correos:** al aceptar una reserva se envía un correo de confirmación; al
  cancelarla, uno de cancelación; al responder una consulta, un aviso. Por
  defecto los correos se muestran en la consola de `runserver`; para enviarlos
  de verdad se configuran las variables de entorno `EMAIL_BACKEND`,
  `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER` y `EMAIL_HOST_PASSWORD`.
- **Espacios:** `/espacios/disponibilidad/` muestra la ocupación por espacio y
  hora de cada día. Administración gestiona los espacios (alta, edición,
  habilitación y baja) desde `/espacios/gestion/`.

## Organización del proyecto

```
core_coworking/   # settings.py, urls.py, wsgi.py, asgi.py
base/             # Portada, configuración de la empresa y comando cargar_demo
usuarios/         # Usuario personalizado, acceso, registro y permisos por rol
espacios/         # Catálogo de espacios y grilla de disponibilidad
peticiones/       # Reservas, consultas, Espacio de trabajo y correos

static/
├── css/
│   ├── tema.css            # Variables del tema neumórfico y ajustes globales de Bootstrap
│   ├── componentes.css     # Barra, botones, tarjetas, formularios, tablas y alertas
│   └── paginas/
│       └── landing.css     # Carrusel de bienvenida y catálogo de la portada
├── js/
│   └── contrasena.js       # Botón para mostrar u ocultar la contraseña
└── img/
    ├── carrusel/           # slide-1.jpg, slide-2.jpg, slide-3.jpg
    └── espacios/           # puesto-flex.jpg, oficina-privada.jpg, sala-reuniones.jpg

templates/
├── base.html               # Layout general (carga Bootstrap y los estilos propios)
├── parciales/              # _navbar.html, _mensajes.html, _footer.html, _paginacion.html
├── base/  usuarios/  espacios/  peticiones/
└── peticiones/emails/      # Plantillas HTML de los correos
```

Para cambiar las imágenes del carrusel o del catálogo, reemplace los archivos
de `static/img/` manteniendo los nombres (para el carrusel se recomiendan
imágenes horizontales de al menos 1600 px de ancho).
