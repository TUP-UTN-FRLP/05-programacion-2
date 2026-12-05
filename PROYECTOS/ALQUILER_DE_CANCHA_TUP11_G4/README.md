# Sistema de Alquiler de Canchas — Programación 2 (TUP - UTN)

Aplicación web en desarrollo con **Django 5.2**, **Python 3** y **SQLite** para la gestión de alquiler de canchas, estructurada siguiendo el patrón MVT y dividida en aplicaciones por dominio.

## Comisión y grupo
- **Proyecto:** Alquiler de canchas
- **Comisión y grupo:** TUP 11 — Grupo 4
- **Integrantes:**
  - Ascacibar Franco
  - Balista Matias
  - Carrion Nehuen
  - Villanueva Gonzalo

## Estado actual del proyecto (Semanas 1 a 4 completadas)
- **Proyecto base:** `alquiler_canchas` configurado en español (`es-ar`), zona horaria `America/Argentina/Buenos_Aires`, carpeta global `templates/` con plantilla maestra `base.html` basada en **Bootstrap 5**, redirección de la ruta raíz (`/`) hacia el listado de reservas y revisión de estilo PEP 8 (límite de 79 caracteres).

- **Aplicaciones creadas:** `clientes`, `canchas` y `reservas`.

- **Módulo `clientes` (completado y probado):**
  - Modelo `Cliente` (`nombre`, `telefono`, `dni` único) con migraciones aplicadas en SQLite y registro en el panel de administración (`AdminCliente`).
  - Validaciones personalizadas desacopladas en `clientes/validaciones.py` (`validar_nombre`, `validar_dni`, `validar_telefono`).
  - Formulario `ClienteForm` con estilos de Bootstrap 5 y limpieza de datos (`clean_*`).
  - CRUD web completo (listado, detalle, alta, edición y eliminación con confirmación vía `POST`) en `clientes/views.py`, rutas con namespace (`clientes`) y plantillas en `templates/clientes/`.
  - Suite de pruebas unitarias y de integración en `clientes/tests.py` (`python manage.py test clientes`).

- **Módulo `canchas` (completado y probado):**
  - Herencia multi-tabla en `canchas/models.py` con clase padre concreta `Cancha` (`nombre` único, `precio_hora`, `estado` booleano) y subclases específicas `CanchaBasquet` (10 jugadores fijos, techada por defecto) y `CanchaFutbol` (`cantidad_jugadores` variable y condición de techada/descubierta), con propiedades auxiliares (`tipo_deporte`, `capacidad_jugadores`, `es_techada`).
  - Registro en el panel de administración (`AdminCancha` con alta directa deshabilitada para evitar registros huérfanos, `AdminCanchaBasquet` y `AdminCanchaFutbol`).
  - Validaciones desacopladas en `canchas/validaciones.py` (`validar_nombre_cancha`, `validar_precio_hora`, `validar_cantidad_jugadores_futbol`).
  - Formulario `CanchaForm` con selección de deporte al crear, bloqueo de cambio de tipo al editar, comportamiento dinámico para cantidad de jugadores y condición de techada, estilos Bootstrap 5 y validación de unicidad sin distinción de mayúsculas/minúsculas.
  - CRUD web completo en `canchas/views.py`, rutas con namespace (`canchas`) y plantillas en `templates/canchas/` (`lista.html`, `detalle.html`, `formulario.html`, `confirmar_eliminar.html`).
  - Suite de pruebas unitarias, de herencia y de integración en `canchas/tests.py` (`python manage.py test canchas`), sumando **29 pruebas** en el módulo.

- **Módulo `reservas` (CRUD base completado y probado):**
  - Modelo `Reserva` (`cliente` y `cancha` con `ForeignKey` y `on_delete=models.PROTECT`, `fecha`, `hora_inicio`, `horas` de 1 a 3 horas y `estado` de pago: `Reservado`, `Pago completo` e `Impago`), con propiedades calculadas `hora_fin` y `monto_total`, migraciones aplicadas y registro en `AdminReserva`.
  - Formulario `ReservaForm` con estilos Bootstrap 5, selector de duración de 1 a 3 horas y filtrado de canchas disponibles.
  - CRUD web completo en `reservas/views.py`, rutas con namespace (`reservas`) y plantillas en `templates/reservas/` (`lista.html`, `detalle.html`, `formulario.html`, `confirmar_eliminar.html`).
  - Suite de pruebas del modelo y del CRUD en `reservas/tests.py` (`python manage.py test reservas`), alcanzando **36 pruebas automatizadas en total** en todo el proyecto (`python manage.py test`).

- **Próximos pasos:**
  - **Semana 5:** incorporar `reservas/servicios.py` con las reglas de negocio (duración de 1 a 3 horas, prevención de solapamiento de horarios en la misma cancha, disponibilidad de cancha), mensajes de error y tests de las reglas.
  - **Semana 6:** pulido final (`cargar_demo`, actualización del `README.md`, revisión integral de tests y defensa), además de evaluar una vista de calendario/grilla interactiva para reservas.

## Puesta en marcha local
```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py test
python manage.py runserver

ALQUILER_DE_CANCHA_TUP11_G4/
├── alquiler_canchas/
├── canchas/
│   ├── migrations/
│   ├── admin.py
│   ├── forms.py
│   ├── models.py
│   ├── tests.py
│   ├── urls.py
│   ├── validaciones.py
│   └── views.py
├── clientes/
│   ├── migrations/
│   ├── admin.py
│   ├── forms.py
│   ├── models.py
│   ├── tests.py
│   ├── urls.py
│   ├── validaciones.py
│   └── views.py
├── reservas/
│   ├── migrations/
│   ├── admin.py
│   ├── forms.py
│   ├── models.py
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
│   ├── reservas/
│   │   ├── confirmar_eliminar.html
│   │   ├── detalle.html
│   │   ├── formulario.html
│   │   └── lista.html
│   └── base.html
├── .gitignore
├── manage.py
└── README.md