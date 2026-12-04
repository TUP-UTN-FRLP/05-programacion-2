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

## Estado actual del proyecto (Semanas 1 y 2 completadas)
- **Proyecto base:** `alquiler_canchas` configurado en español (`es-ar`), zona horaria `America/Argentina/Buenos_Aires` y carpeta global `templates/` con plantilla maestra `base.html` basada en **Bootstrap 5**.
- **Aplicaciones creadas:** `clientes`, `canchas` y `reservas` (con dependencia unidireccional hacia `reservas`).
- **Módulo `clientes` (completado y probado):**
  - Modelo `Cliente` (`nombre`, `telefono`, `dni` único) con migraciones aplicadas en SQLite y registro en el panel de administración (`AdminCliente`).
  - Validaciones personalizadas desacopladas en `clientes/validaciones.py` (`validar_nombre`, `validar_dni`, `validar_telefono`).
  - Formulario `ClienteForm` con estilos de Bootstrap 5 y limpieza de datos (`clean_*`).
  - CRUD web completo (listado, detalle, alta, edición y eliminación con confirmación vía `POST`) en `clientes/views.py`, rutas con namespace (`clientes`) y plantillas en `templates/clientes/`.
  - Suite de 13 pruebas unitarias y de integración en `clientes/tests.py` (`python manage.py test clientes`).
- **Próximos pasos:** desarrollo de los módulos `canchas` (Semana 3) y `reservas` con reglas de negocio en `servicios.py` (Semanas 4 y 5), datos demo y pulido final (Semana 6).

## Estructura de carpetas principal
```text
ALQUILER_DE_CANCHA_TUP11_G4/
├── alquiler_canchas/
├── canchas/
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
│   ├── clientes/
│   │   ├── confirmar_eliminar.html
│   │   ├── detalle.html
│   │   ├── formulario.html
│   │   └── lista.html
│   └── base.html
├── .gitignore
├── manage.py
└── README.md