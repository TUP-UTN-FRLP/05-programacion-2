# GymUp

Sistema de gestión de socios y cuotas para un gimnasio.
Proyecto integrador de **Programación 2** - Tecnicatura Universitaria en
Programación - UTN Facultad Regional La Plata.

**Equipo DevRock - TUP13, Grupo 7:** Laureano Massa, Valentina Balsa y
Tobias Veiga.

## Qué hace

- **Socios:** alta, listado con búsqueda por DNI, nombre o apellido, detalle,
  edición y baja lógica (el socio se desactiva, no se borra).
- **Cuotas:** alta, listado con filtro (todas, pendientes o pagadas),
  edición, registro de pago y eliminación.
- **Portada:** resumen con socios activos, socios con cuotas vencidas y
  cuotas sin pagar.
- **Panel de administración** de Django con búsqueda y filtros.

## Apps y entidades

| App | Contenido |
| --- | --- |
| `gym_con` | Configuración del proyecto (`settings.py`, `urls.py`). |
| `usuarios` | Modelos, formularios, servicios, vistas y plantillas de socios y cuotas. |

- **Socio:** DNI, nombre, apellido, email, teléfono, fecha de nacimiento,
  fecha de alta y activo. Calcula su `edad` y si `es_deudor`.
- **Cuota:** socio, período (MM/AAAA), monto, fecha de vencimiento, pagada y
  fecha de pago. Calcula si `esta_vencida`.

Un socio tiene muchas cuotas (`ForeignKey` con `related_name='cuotas'`).
Se usa `on_delete=PROTECT` para que borrar un socio no borre su historial
de pagos.

## Reglas de negocio

Están en `usuarios/servicios.py`, fuera de las vistas:

1. No se generan cuotas para un socio dado de baja.
2. Un socio no puede tener dos cuotas del mismo período (también lo controla
   la base de datos con una restricción única).
3. Una cuota pagada no se vuelve a cobrar.

## Validaciones

Se validan en el modelo, así se cumplen también desde el admin, y en los
formularios, para mostrar el error junto a cada campo:

- DNI de 7 u 8 dígitos.
- Nombre y apellido con letras, espacios, apóstrofes o guiones.
- Fecha de nacimiento y fecha de pago que no sean futuras.
- Período con formato MM/AAAA.
- Monto mayor que cero.
- Una cuota pagada tiene fecha de pago, y una fecha de pago implica que la
  cuota está pagada.

## Cómo instalarlo y correrlo

Requiere Python 3.12 o superior. Desde esta carpeta (donde está `manage.py`):

```powershell
python -m venv .venv
.venv\Scripts\Activate
pip install -r requirements.txt
python manage.py migrate
python manage.py cargar_demo
python manage.py createsuperuser
python manage.py runserver
```

- Sistema: <http://127.0.0.1:8000/>
- Panel de administración: <http://127.0.0.1:8000/admin/>

`cargar_demo` carga 10 socios de ejemplo con cuotas de los últimos tres
meses. Se puede correr más de una vez sin duplicar datos.

## Pruebas

```powershell
python manage.py test usuarios
```

- `usuarios/tests.py`: validaciones de los modelos (caso válido e inválido),
  reglas de negocio de `servicios.py` y comando `cargar_demo`.
- `usuarios/test_vistas.py`: cada página se muestra con su plantilla y los
  botones de alta, baja y pago hacen lo esperado.

## Estructura

```text
GymUp/
├── gym_con/              configuración del proyecto
├── usuarios/
│   ├── management/commands/cargar_demo.py
│   ├── migrations/
│   ├── templates/usuarios/   páginas de socios y cuotas
│   ├── admin.py
│   ├── forms.py
│   ├── models.py
│   ├── servicios.py          reglas de negocio
│   ├── validaciones.py
│   ├── views.py
│   ├── urls.py
│   ├── tests.py
│   └── test_vistas.py
├── templates/            base.html e index.html
├── static/css/estilos.css
├── manage.py
└── requirements.txt
```

## Tecnologías

Python, Django 6.1, SQLite y Bootstrap 5.3 (desde CDN).
