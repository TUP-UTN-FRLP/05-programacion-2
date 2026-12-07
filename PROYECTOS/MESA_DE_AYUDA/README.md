# TUP11 - Grupo 2
# Proyecto: Mesa de ayuda

Integrantes:

RUBIO Nahuel - 36608 - nahuel-sng

COURTIS Pablo - 36862 - kourtis23

ZUALET Rodolfo - 36622 - rzualet

REYNA Sofia - 36600 - sofiabelenreyna-a11y

## Tema

Sistema web hecho con Django para gestionar pedidos de soporte (tickets).
Los usuarios **externos** ingresan con su legajo y clave, abren tickets a su nombre
y siguen su avance. El personal **interno** de las distintas áreas (Soporte,
Área Administrativa, Compras, …) asigna los tickets, se los deriva entre áreas,
conversa con el usuario mediante comentarios y los resuelve.

## Apps y entidades

| App | Rol | Entidad | Campos |
| --- | --- | --- | --- |
| `usuarios` | personas | `Usuario` | nombre, legajo, email, rol y su cuenta de acceso |
| `usuarios` | personas | `Rol` | nombre, descripción, si es personal interno (por ejemplo "Soporte", "Área Administrativa", "Usuario externo") |
| `categorias` | recursos | `Categoria` | nombre, prioridad (1 Alta, 2 Media, 3 Baja), descripción |
| `tickets` | operaciones | `Ticket` | usuario (solicitante), categoría, asunto, descripción, estado, asignado a, respuesta, fecha, fecha de asignación, fecha de cierre |
| `tickets` | operaciones | `Comentario` | ticket, autor, texto, fecha |
| `tickets` | operaciones | `Asignacion` | historial: ticket, asignado, área en ese momento, quién lo asignó, fecha |

Las dependencias van en un solo sentido: `tickets → usuarios` y `tickets → categorias`.
`usuarios` y `categorias` no se conocen entre sí.

## Reglas de negocio (`tickets/servicios.py`)

1. **Estados con orden fijo:** abierto → en curso → cerrado. No se puede saltear un estado ni volver atrás.
   Un ticket pasa a *en curso* cuando se lo asigna y a *cerrado* cuando se lo resuelve.
2. **No se cierra un ticket sin respuesta.**

Las vistas no tienen lógica de negocio: llaman a `crear_ticket`, `asignar_ticket`, `comentar`,
`resolver_ticket` y `cambiar_estado`. Si algo no se cumple se lanza `ValidationError` y la vista
lo muestra con `messages`.

## Ingreso y permisos (extra)

La consigna no pide login; lo agregamos como extra.

- Se ingresa con **legajo y clave** (`/ingresar/`). Las cuentas las da de alta el personal de soporte.
- **Usuario externo:** abre tickets siempre a su nombre, ve solo los suyos, lee las respuestas y comentarios
  y puede contestar en sus tickets mientras no estén cerrados.
- **Usuario interno** (cualquier rol marcado como "personal interno"): ve todos los tickets, los asigna
  a sí mismo o los **deriva** a otra persona de su área o de otra, comenta y los resuelve.
  También administra usuarios, roles y categorías.
- Cada asignación o derivación queda en el historial del ticket con el área de ese momento, así el usuario
  ve por qué instancias pasó su pedido (por ejemplo: Soporte → Área Administrativa → resuelto).
- Los permisos se controlan en los servicios y en las vistas (`mesaayuda/permisos.py`).

## Validaciones en el modelo

- `Usuario`: legajo numérico de 4 a 8 dígitos (`RegexValidator`) y único; email válido y único; nombre obligatorio (mínimo 3 caracteres) en `clean()`.
  La clave pasa por los validadores de contraseña de Django.
- `Rol`: nombre obligatorio y único; no se puede cambiar de interno a externo (o al revés) si ya tiene usuarios.
- `Categoria`: prioridad entre 1 y 3 (`MinValueValidator` / `MaxValueValidator`); nombre obligatorio y único.
- `Ticket`: asunto obligatorio, descripción de al menos 10 caracteres, la fecha no puede ser futura,
  las fechas de asignación y de cierre no pueden ser anteriores a la de apertura, solo se asigna a un interno,
  un ticket en curso o cerrado tiene que estar asignado y un ticket cerrado debe tener respuesta.
- `Comentario`: el texto no puede estar vacío.
- `Asignacion`: solo se registra para usuarios internos.

## Funcionalidades

- CRUD completo (alta, listado, detalle, modificación y baja) de usuarios, roles y categorías.
- Alta, listado y detalle de tickets. El listado se filtra por estado y, para el personal interno, por "asignados a mí", "de mi área" y "sin asignar".
- Detalle del ticket con su seguimiento (abierto → asignado → derivado a otras áreas → resuelto), la solución y los comentarios.
- Plantillas con `base.html` (`extends`), menú según el rol y mensajes.
- Interfaz con **Bootstrap 5.3** (incluido en `static/vendor/bootstrap/`, funciona sin internet). Los formularios toman las clases de Bootstrap con `BootstrapFormMixin` (`mesaayuda/formularios.py`).
- Diseño de portal: portada con fondos que se funden (carousel `carousel-fade` de Bootstrap), menú tipo píldora
  montado sobre la portada que queda fijo arriba al hacer scroll (`sticky-top`), avisos, saludo con iniciales
  y tarjetas de acceso con **Bootstrap Icons** (en `static/vendor/bootstrap-icons/`).
  Los fondos están en `static/img/portada/` (`fondo1.jpeg` a `fondo3.jpeg`): se pueden reemplazar por fotos propias
  con el mismo nombre (conviene que sean apaisadas, de unos 1920 × 560 px).
- Admin configurado para las tres apps (incluye los comentarios).
- No se puede eliminar un usuario o una categoría que tenga tickets (`on_delete=PROTECT`).

## Cómo correrlo

Desde la raíz del repositorio:

```bash
cd PROYECTOS/MESA_DE_AYUDA
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux / Mac
source .venv/bin/activate

pip install -r requirements.txt
python manage.py migrate
python manage.py cargar_demo          # datos de ejemplo (usar --borrar para empezar de cero)
python manage.py runserver
```

Abrir <http://127.0.0.1:8000/> e ingresar con alguno de los usuarios de ejemplo.
Todos tienen la clave **`Ayuda2026!`**:

| Legajo | Nombre | Rol / área |
| --- | --- | --- |
| 20003 | Rodolfo Zualet | Soporte |
| 20001 | Nahuel Rubio | Soporte |
| 20002 | Pablo Courtis | Área Administrativa |
| 20004 | Sofia Reyna | Compras |
| 10234 | Ana Pérez | Usuario externo |
| 10567 | Juan Gómez | Usuario externo |
| 11002 | María López | Usuario externo |
| 11345 | Carlos Díaz | Usuario externo |

Algunos tickets de ejemplo pasan por varias áreas: la impresora va de Soporte a Compras,
y el alta en el sistema de sueldos va de Soporte al Área Administrativa, que lo resuelve.

Para entrar al admin (`/admin/`) hay que crear un superusuario con `python manage.py createsuperuser`.
Esa cuenta no tiene perfil en la Mesa de ayuda; si se quiere usarla también en el sistema, se le crea
un `Usuario` desde el admin.

## Tests

```bash
python manage.py test
```

Hay 64 tests con `TestCase`, separados por app: 22 en `usuarios/tests.py`, 6 en `categorias/tests.py`
y 36 en `tickets/tests.py`. Cubren cada validación (caso válido e inválido), cada regla de negocio,
los permisos y las vistas principales.

## Estructura

```text
PROYECTOS/MESA_DE_AYUDA/
├── manage.py
├── requirements.txt
├── mesaayuda/          # configuración (settings, urls, vista de inicio),
│                       # permisos.py, formularios.py, context_processors.py
├── templates/          # TODAS las plantillas, con una carpeta por app
│   ├── base.html, inicio.html, sin_perfil.html, confirmar_baja.html
│   ├── includes/       # form.html (formulario con Bootstrap)
│   ├── registration/   # login.html
│   ├── usuarios/       # listado, detalle, form  ·  roles/: listado, detalle, form
│   ├── categorias/     # listado, detalle, form
│   └── tickets/        # listado, detalle, form, _tabla
├── static/
│   ├── css/            # estilos.css (ajustes propios)
│   ├── img/portada/    # fondos de la portada
│   └── vendor/         # Bootstrap 5.3.3 y Bootstrap Icons 1.11.3
├── usuarios/           # models (Usuario, Rol), forms, servicios.py, views, urls, admin, tests
├── categorias/         # models, forms, views, urls, admin, tests
└── tickets/            # models (Ticket, Comentario, Asignacion), forms, servicios.py, views, urls,
                        # admin, tests, management/commands/cargar_demo.py
```
