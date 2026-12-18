# Canchero — Sistema de Alquiler de Canchas (Programación 2 - TUP - UTN)

Aplicación web desarrollada por el equipo **CraftCode** con **Django 5.2**, **Python 3** y **SQLite** para la gestión integral de alquiler de canchas, estructurada siguiendo el patrón MVT, dividida en aplicaciones por dominio y respetando el estándar de estilo **PEP 8**.

## Comisión y equipo de desarrollo
- **Nombre del proyecto:** Canchero (Alquiler de canchas)
- **Equipo de desarrollo:** CraftCode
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
  - Portada (`/`) redirigida al portal público de reservas (`reservas:publica`) y acceso administrativo protegido mediante inicio y cierre de sesión (`iniciar-sesion/`, `cerrar-sesion/` y `@login_required` en las vistas internas de gestión).

- **Módulo `clientes`:**
  - Modelo `Cliente` (`nombre`, `telefono`, `dni` único) con migraciones aplicadas y registro en Django Admin (`AdminCliente`).
  - Validaciones personalizadas desacopladas en `clientes/validaciones.py` (`validar_nombre`, `validar_dni`, `validar_telefono`).
  - Formulario `ClienteForm` con estilos de Bootstrap 5 y normalización de datos (`clean_*`).
  - CRUD web completo protegido (`clientes/views.py`), rutas con namespace (`clientes`) y plantillas en `templates/clientes/` (incluyendo confirmación de borrado diferenciando reservas activas e históricas).
  - Suite de pruebas unitarias y de vistas en `clientes/tests.py`.

- **Módulo `canchas`:**
  - Herencia multi-tabla en `canchas/models.py` con clase padre concreta `Cancha` (`nombre` único, `capacidad_jugadores`, `precio_hora`, `monto_sena`, `es_techada`, `estado`) y subclases específicas `CanchaBasquet` (10 jugadores fijos, techada por defecto) y `CanchaFutbol` (`cantidad_jugadores` par entre 10 y 22 y condición de techada/descubierta), con propiedades auxiliares (`tipo_deporte`, `monto_sena_formateado`).
  - Registro en Django Admin (`AdminCancha` con alta directa deshabilitada para evitar registros huérfanos, `AdminCanchaBasquet` y `AdminCanchaFutbol`).
  - Validaciones desacopladas en `canchas/validaciones.py` (`validar_nombre_cancha`, `validar_precio_hora`, `validar_cantidad_jugadores_futbol`).
  - Formulario `CanchaForm` con selección de deporte al crear, bloqueo de cambio de tipo al editar, comportamiento dinámico para cantidad de jugadores y techo, configuración de seña y validación de unicidad sin distinción de mayúsculas/minúsculas.
  - CRUD web completo protegido (`canchas/views.py`), rutas con namespace (`canchas`) y plantillas en `templates/canchas/` (incluyendo confirmación de borrado mostrando reservas asociadas).
  - Suite de pruebas unitarias, de herencia y de vistas en `canchas/tests.py`.

- **Módulo `reservas`:**
  - Modelos `Reserva` (`cliente` con `on_delete=models.SET_NULL`, `null=True`, `blank=True`; `cancha` con `on_delete=models.PROTECT`; `fecha`, `hora_inicio`, `horas` de 1 a 3 y estados de pago: `Pendiente de seña`, `Reservado con seña` y `Pago completado`, con propiedades `hora_fin`, `monto_total`, `monto_sena` y formateos) y `ConfiguracionHorario` (atención de corrido o con corte al mediodía y reapertura por la tarde, alias de transferencia y contacto de WhatsApp, con método `obtener_activa()`), ambos registrados en Django Admin y respaldados por migraciones (incluida la conversión de estados históricos en `0008_convertir_estados_reserva`).
  - **Capa de servicios (`reservas/servicios.py`):** centraliza las reglas de negocio (`obtener_bloques_horarios`, `obtener_horas_en_punto_disponibles`, `validar_hora_en_punto`, `validar_duracion_horas`, `validar_horario_servicio`, `validar_disponibilidad_cancha`, `validar_sin_solapamiento`, `validar_reserva`, `crear_reserva`, `actualizar_reserva` y `construir_grilla_diaria`).
  - **Grilla horaria (`/reservas/grilla/`):** vista protegida (`reserva_grilla`) y plantilla `templates/reservas/grilla.html` para visualizar reservas diarias por cancha, navegar entre fechas, acceder a crear turnos preseleccionados y ver el resumen de reservas y recaudación estimada del día.
  - **Configuración del complejo (`/reservas/horarios/`):** vista protegida (`configurar_horarios`) con `ConfiguracionHorarioForm` para ajustar apertura, cierre, horario corrido o corte al mediodía, alias para transferencias y WhatsApp.
  - **Reserva pública sin login (`/reservas/reservar/`):** vista pública (`reserva_publica`) con `ReservaPublicaForm` que permite filtrar por deporte, fecha y hora, seleccionar turnos libres desde la grilla interactiva o completar manualmente los datos del turno con sincronización bidireccional con la grilla y consulta de horarios disponibles vía `/reservas/api/horas-disponibles/` (`horas_disponibles_api`), registrar un turno sin registrarse y ver el modal de comprobante con alias y acceso directo a WhatsApp.
  - CRUD administrativo completo protegido (`reservas/views.py`), rutas con namespace (`reservas`) y plantillas en `templates/reservas/`.
  - Suite de pruebas unitarias, de reglas de negocio y de vistas en `reservas/tests.py`.

## Puesta en marcha local
```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py test
python manage.py runserver
```

## Estructura del proyecto
```text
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
│   │   ├── grilla.html
│   │   ├── horarios.html
│   │   ├── lista.html
│   │   └── publica.html
│   └── base.html
├── .gitignore
├── manage.py
└── README.md
```