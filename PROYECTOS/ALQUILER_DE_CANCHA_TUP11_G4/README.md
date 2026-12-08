# Sistema de Alquiler de Canchas — Programación 2 (TUP - UTN)

Aplicación web desarrollada con **Django 5.2**, **Python 3** y **SQLite** para la gestión integral de alquiler de canchas, estructurada siguiendo el patrón MVT, dividida en aplicaciones por dominio y respetando el estándar de estilo **PEP 8**.

## Comisión y grupo
- **Proyecto:** Alquiler de canchas
- **Comisión y grupo:** TUP 11 — Grupo 4
- **Integrantes:**
  - Ascacibar Franco
  - Balista Matias
  - Carrion Nehuen
  - Villanueva Gonzalo

## Arquitectura y funcionalidades implementadas

- **Proyecto base y autenticación (`alquiler_canchas`):**
  - Configurado en español (`es-ar`), zona horaria `America/Argentina/Buenos_Aires` y base de datos SQLite.
  - Carpeta global `templates/` con plantilla maestra `base.html` basada en **Bootstrap 5**.
  - Acceso público en la portada (`/`) redirigido al formulario abierto de reservas (`reservas:publica`) y acceso administrativo protegido mediante inicio y cierre de sesión (`iniciar-sesion/`, `cerrar-sesion/` y `@login_required` en las vistas internas de gestión).

- **Módulo `clientes`:**
  - Modelo `Cliente` (`nombre`, `telefono`, `dni` único) con migraciones aplicadas y registro en Django Admin (`AdminCliente`).
  - Validaciones personalizadas desacopladas en `clientes/validaciones.py` (`validar_nombre`, `validar_dni`, `validar_telefono`).
  - Formulario `ClienteForm` con estilos de Bootstrap 5 y normalización de datos (`clean_*`).
  - CRUD web completo protegido (`clientes/views.py`), rutas con namespace (`clientes`) y plantillas en `templates/clientes/`.
  - Suite de pruebas unitarias y de vistas en `clientes/tests.py`.

- **Módulo `canchas`:**
  - Herencia multi-tabla en `canchas/models.py` con clase padre concreta `Cancha` (`nombre` único, `precio_hora`, `estado` booleano) y subclases específicas `CanchaBasquet` (10 jugadores fijos, techada por defecto) y `CanchaFutbol` (`cantidad_jugadores` par entre 10 y 22 y condición de techada/descubierta), con propiedades auxiliares (`tipo_deporte`, `capacidad_jugadores`, `es_techada`).
  - Registro en Django Admin (`AdminCancha` con alta directa deshabilitada para evitar registros huérfanos, `AdminCanchaBasquet` y `AdminCanchaFutbol`).
  - Validaciones desacopladas en `canchas/validaciones.py` (`validar_nombre_cancha`, `validar_precio_hora`, `validar_cantidad_jugadores_futbol`).
  - Formulario `CanchaForm` con selección de deporte al crear, bloqueo de cambio de tipo al editar, comportamiento dinámico para cantidad de jugadores y techo, y validación de unicidad sin distinción de mayúsculas/minúsculas.
  - CRUD web completo protegido (`canchas/views.py`), rutas con namespace (`canchas`) y plantillas en `templates/canchas/`.
  - Suite de pruebas unitarias, de herencia y de vistas en `canchas/tests.py`.

- **Módulo `reservas`:**
  - Modelo `Reserva` (`cliente` y `cancha` con `ForeignKey` y `on_delete=models.PROTECT`, `fecha`, `hora_inicio`, `horas` de 1 a 3 y `estado` de pago: `Reservado`, `Pago completo` e `Impago`), con propiedades calculadas `hora_fin` y `monto_total`, y registro en `AdminReserva`.
  - **Capa de servicios (`reservas/servicios.py`):** centraliza las reglas de negocio (`validar_duracion_horas` de 1 a 3 horas, `validar_horario_servicio` de 08:00 a 00:00 hs, `validar_disponibilidad_cancha`, `validar_sin_solapamiento`, `crear_reserva` y `actualizar_reserva`).
  - **Reserva pública sin login (`/reservas/reservar/`):** vista pública (`reserva_publica`) con `ReservaPublicaForm` que permite consultar las canchas disponibles y solicitar un turno aplicando todas las reglas de negocio sin acceder al panel administrativo.
  - CRUD administrativo completo protegido (`reservas/views.py`), rutas con namespace (`reservas`) y plantillas en `templates/reservas/`.
  - Suite de pruebas unitarias, de reglas de negocio y de vistas en `reservas/tests.py`.

## Próximos pasos (cierre de Semana 6)
- Incorporar una vista de calendario o grilla horaria visual para el seguimiento diario de reservas.
- Agregar el comando `cargar_demo` para poblar datos de ejemplo de forma repetible.
- Ampliar las pruebas (portal público y redirecciones sin login) y actualizar este `README.md` al completar esos puntos.

## Puesta en marcha local
```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py test
python manage.py runserver

ALQUILER_DE_CANCHA_TUP11_G4/
├── alquiler_canchas/
│   ├── asgi.py
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── canchas/
│   ├── migrations/
│   ├── admin.py
│   ├── apps.py
│   ├── forms.py
│   ├── models.py
│   ├── tests.py
│   ├── urls.py
│   ├── validaciones.py
│   └── views.py
├── clientes/
│   ├── migrations/
│   ├── admin.py
│   ├── apps.py
│   ├── forms.py
│   ├── models.py
│   ├── tests.py
│   ├── urls.py
│   ├── validaciones.py
│   └── views.py
├── reservas/
│   ├── migrations/
│   ├── admin.py
│   ├── apps.py
│   ├── forms.py
│   ├── models.py
│   ├── servicios.py
│   ├── tests.py
│   ├── urls.py
│   └── views.py
├── templates/
│   ├── canchas/
│   │   ├── confirmar_eliminar.html
│   │   ├── detalle.html
│   │   ├── formulario.html
│   │   └── lista.html
│   ├── clientes/
│   │   ├── confirmar_eliminar.html
│   │   ├── detalle.html
│   │   ├── formulario.html
│   │   └── lista.html
│   ├── cuentas/
│   │   └── iniciar_sesion.html
│   ├── reservas/
│   │   ├── confirmar_eliminar.html
│   │   ├── detalle.html
│   │   ├── formulario.html
│   │   ├── lista.html
│   │   └── publica.html
│   └── base.html
├── .gitignore
├── manage.py
└── README.md