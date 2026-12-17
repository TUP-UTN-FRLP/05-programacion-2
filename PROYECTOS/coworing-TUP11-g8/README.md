# Coworing TUP11 G8

Sistema local de gestión de espacios de coworking con Django.

## Inicio local

La aplicación usa SQLite local (`db.sqlite3`), sin una base de datos remota.

```powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py cargar_demo
.\.venv\Scripts\python.exe manage.py runserver
```

Ejecute `cargar_demo` solo para la carga inicial de espacios y cuentas de prueba.

La portada muestra los espacios disponibles y permite solicitar un alquiler.
Las fotos del catálogo están en `static/img/espacios/`; se pueden reemplazar
manteniendo los nombres `puesto-flex.jpg`, `oficina-privada.jpg` y
`sala-reuniones.jpg`.
La solicitud requiere iniciar sesión y queda pendiente hasta su aprobación
por Administración. El panel administrativo también permite crear reservas
confirmadas a nombre de usuarios comunes. El Superadministrador puede crear
Administradores y darles de baja conservando el historial de actividad.

Las reservas guardan fecha, hora de inicio y duración. El sistema rechaza
reservas en el pasado, fuera del horario de atención de la sede o superpuestas
con otra reserva aceptada del mismo espacio, y una petición ya resuelta no
puede volver a evaluarse. El Usuario puede cancelar sus peticiones pendientes
y ve el precio estimado (tarifa × horas). La página `/espacios/disponibilidad/`
muestra la ocupación por espacio y hora de cada día. Administración gestiona
los espacios (alta, edición, habilitación y baja) desde `/espacios/gestion/`
y filtra y pagina el registro de peticiones y el padrón de usuarios.

El acceso se realiza con correo electrónico y contraseña. Después de iniciar
sesión, cada cuenta se dirige al panel correspondiente a su rol: Usuario,
Administrador o Superadministrador.

## Organización del frontend (Bootstrap 5.3)

```
static/
├── css/
│   ├── tema.css            # Variables del tema futurista y ajustes globales de Bootstrap
│   ├── componentes.css     # Navbar, botones interactivos, tarjetas, formularios, tablas, alertas
│   └── paginas/
│       └── landing.css     # Carrusel de bienvenida y catálogo de la portada
├── js/
│   └── interacciones.js    # Efectos visuales: halo que sigue al cursor, onda al clic, tarjetas 3D
└── img/
    ├── carrusel/           # slide-1.jpg, slide-2.jpg, slide-3.jpg (imágenes del carrusel)
    └── espacios/           # Fotos del catálogo de espacios

templates/
├── base.html               # Layout general (carga Bootstrap CSS/JS y los estilos propios)
├── parciales/              # _navbar.html, _mensajes.html, _footer.html
├── base/  usuarios/  peticiones/
```

Para cambiar las imágenes del carrusel, reemplace los archivos de
`static/img/carrusel/` manteniendo los nombres (se recomiendan imágenes
horizontales de al menos 1600 px de ancho).
