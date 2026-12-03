# Sistema de Alquiler de Canchas — Programación 2 (TUP - UTN)
jeje
Aplicación web en desarrollo con **Django 5.2**, **Python 3** y **SQLite** para la gestión de alquiler de canchas, estructurada siguiendo el patrón MVT y dividida en aplicaciones por dominio.

## Comisión y grupo
- **Proyecto:** Alquiler de canchas
- **Comisión y grupo:** TUP 11 — Grupo 4
- **Integrantes:**
  - Ascacibar Franco
  - Balista Matias
  - Carrion Nehuen
  - Villanueva Gonzalo

## Estado actual y estructura del proyecto
- **Proyecto base:** `alquiler_canchas` configurado en español (`es-ar`), zona horaria `America/Argentina/Buenos_Aires` y carpeta global `templates/` con plantilla maestra `base.html` basada en **Bootstrap 5**.
- **Aplicaciones creadas:** `clientes`, `canchas` y `reservas` (con dependencia unidireccional hacia `reservas`).
- **Avance en `clientes`:** modelo `Cliente` (`nombre`, `telefono`, `dni` único), migración inicial generada y aplicada en SQLite, y registro en el panel de administración (`AdminCliente`).
- **En desarrollo:** CRUD web, validaciones y pruebas de `clientes`, seguido por los módulos de `canchas` y `reservas` junto con la suite de tests.

## Estructura de carpetas principal
```text
ALQUILER_DE_CANCHA_TUP11_G4/
├── alquiler_canchas/
├── canchas/
├── clientes/
├── reservas/
├── templates/
│   └── base.html
├── .gitignore
├── manage.py
└── README.md