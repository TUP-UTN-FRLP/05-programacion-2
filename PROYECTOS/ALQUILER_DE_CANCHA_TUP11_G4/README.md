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

## Estado actual del proyecto (Semanas 1, 2 y 3 completadas)
- **Proyecto base:** `alquiler_canchas` configurado en español (`es-ar`), zona horaria `America/Argentina/Buenos_Aires`, carpeta global `templates/` con plantilla maestra `base.html` basada en **Bootstrap 5** y revisión de estilo PEP 8 (límite de 79 caracteres).
- **Aplicaciones creadas:** `clientes`, `canchas` y `reservas` (con dependencia unidireccional hacia `reservas`).
- **Módulo `clientes` (completado y probado):**
  - Modelo `Cliente` (`nombre`, `telefono`, `dni` único) con migraciones aplicadas en SQLite y registro en el panel de administración (`AdminCliente`).
  - Validaciones personalizadas desacopladas en `clientes/validaciones.py` (`validar_nombre`, `validar_dni`, `validar_telefono`).
  - Formulario `ClienteForm` con estilos de Bootstrap 5 y limpieza de datos (`clean_*`).
  - CRUD web completo (listado, detalle, alta, edición y eliminación con confirmación vía `POST`) en `clientes/views.py`, rutas con namespace (`clientes`) y plantillas en `templates/clientes/`.
  - Suite de 13 pruebas unitarias y de integración en `clientes/tests.py` (`python manage.py test clientes`).
- **Módulo `canchas` (completado y probado):**
  - Herencia multi-tabla en `canchas/models.py` con clase padre concreta `Cancha` (`nombre` único, `precio_hora`, `estado` booleano) y subclases específicas `CanchaBasquet` (10 jugadores fijos) y `CanchaFutbol` (`cantidad_jugadores` variable), con propiedades auxiliares (`tipo_deporte`, `capacidad_jugadores`).
  - Registro en el panel de administración (`AdminCancha` con alta directa deshabilitada para evitar registros huérfanos, `AdminCanchaBasquet` y `AdminCanchaFutbol`).
  - Validaciones desacopladas en `canchas/validaciones.py` (`validar_nombre_cancha`, `validar_precio_hora`, `validar_cantidad_jugadores_futbol`).
  - Formulario `CanchaForm` con selección de deporte al crear, bloqueo de cambio de tipo al editar, visualización dinámica de la cantidad de jugadores solo para Fútbol, estilos Bootstrap 5 y validación de unicidad sin distinción de mayúsculas/minúsculas.
  - CRUD web completo en `canchas/views.py`, rutas con namespace (`canchas`) y plantillas en `templates/canchas/`.
  - Suite de 15 pruebas unitarias, de herencia y de integración en `canchas/tests.py` (`python manage.py test canchas`), sumando **28 pruebas automatizadas en total** (`python manage.py test`).
- **Próximos pasos:** desarrollo del módulo `reservas` con reglas de negocio en `servicios.py` (Semanas 4 y 5), datos demo y pulido final con página de inicio (Semana 6).

## Puesta en marcha local
```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py test
python manage.py runserver

## Estructura de carpetas principal
```text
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
│   └── base.html
├── .gitignore
├── manage.py
└── README.md