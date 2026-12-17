# CHECKPOINT — Sistema de gestión de un hostel

Trabajo Final Integrador de **Programación 2** · Comisión TUP13, Grupo 6 · Proyecto 11 de la guía de la cátedra: *Hostel*.
Equipo: **Julián**, **Lucio** y **Kevin**.

## 1. Qué es CHECKPOINT

CHECKPOINT es una aplicación web hecha con **Django 5.2** para el personal de recepción de un hostel. Permite llevar el registro de **huéspedes**, **habitaciones** y **reservas**, y garantiza con reglas de negocio que una habitación nunca se reserve dos veces para las mismas noches, que no se alojen más personas que camas y que el total de la estadía se calcule siempre igual.

Tiene dos caras:

- **Pública** (sin login): portada y catálogo de habitaciones, filtrable por comodidad y por cantidad de personas.
- **Gestión** (con login del personal): CRUD de huéspedes, habitaciones y comodidades, y alta, listado, detalle y cancelación de reservas.

## 2. Funcionalidades

- **Huéspedes**: alta, listado paginado (10 por página) con búsqueda por nombre o documento y filtro por estado, detalle, edición, baja lógica y reactivación.
- **Habitaciones**: alta, listado de gestión, detalle, edición, baja lógica y reactivación; catálogo público con filtro por comodidad y por personas.
- **Comodidades** (relación N:M con habitaciones): listado, alta, edición y eliminación con confirmación.
- **Reservas**: alta con validación de reglas, listado paginado con filtros (estado, habitación, huésped), detalle y **cancelación** (cambio de estado; el historial se conserva).
- **Login y logout del personal** (logout por POST). Toda la gestión exige iniciar sesión.
- **Admin de Django personalizado** para las tres entidades y las comodidades.
- **Identidad visual propia**: logo, favicon, paleta, tipografías y CSS propio sobre Bootstrap 5.3. Diseño responsive. Sin JavaScript propio.
- **Páginas de error propias** (403, 404 y 500).
- Comando `python manage.py cargar_demo` con datos de ejemplo.

## 3. Apps, entidades y reglas

### 3.1 Apps y dependencias

```
reservas ──▶ huespedes
    └──────▶ habitaciones        (huespedes y habitaciones NO se importan entre sí)
```

| App | Qué contiene |
|---|---|
| `huespedes` | Modelo `Huesped`, su CRUD, validador de documento, admin |
| `habitaciones` | Modelos `Habitacion` y `Comodidad`, CRUD, portada y catálogo públicos, admin |
| `reservas` | Modelo `Reserva`, `servicios.py` (reglas de negocio), listado/alta/detalle/cancelación, comando `cargar_demo`, admin |

La dependencia va en **una sola dirección**: `reservas` importa de las otras dos (`reservas/models.py:9-10`, `reservas/forms.py:3-4`; también `reservas/management/commands/cargar_demo.py:8-9` y los tests, `reservas/tests.py:17-18`); `huespedes` y `habitaciones` no importan nada de `reservas` ni entre sí.

### 3.2 Entidades (campos clave)

| Entidad | Campos principales | Notas |
|---|---|---|
| `Huesped` (`huespedes/models.py:8`) | `nombre`, `documento` (único), `pais`, `email` (opcional), `activo` | Baja lógica con `activo` |
| `Habitacion` (`habitaciones/models.py:34`) | `numero` (único, 1 a 999), `camas` (1 a 12), `precio_noche` (decimal), `descripcion`, `comodidades` (N:M), `activo` | Baja lógica con `activo` |
| `Comodidad` (`habitaciones/models.py:11`) | `nombre` (único, sin distinguir mayúsculas) | Es la N:M de `Habitacion`; alimenta el filtro del catálogo |
| `Reserva` (`reservas/models.py:13`) | `huesped` (FK), `habitacion` (FK), `ingreso`, `egreso`, `personas`, `total`, `estado` (`confirmada` / `cancelada`), `creada` | FK con `PROTECT`; `total` se calcula en el servicio y no se carga a mano |

### 3.3 Reglas de negocio (viven en `reservas/servicios.py`, nunca en las vistas)

| ID | Regla | Dónde |
|---|---|---|
| RN-01 | El egreso es posterior al ingreso (regla oficial de la guía) | `Reserva.clean()` (`reservas/models.py:52`); `crear_reserva` la ejecuta con `full_clean()` (`reservas/servicios.py:53`) |
| RN-02 | Una habitación no puede tener dos reservas **confirmadas** con fechas que se solapen (se puede ingresar el día en que otra egresa) | `validar_disponibilidad` (`reservas/servicios.py:20`) |
| RN-03 | Las personas no pueden superar las camas de la habitación | `validar_capacidad` (`reservas/servicios.py:11`) |
| RN-04 | Total = noches × precio por noche, calculado por el sistema | `calcular_total` (`reservas/servicios.py:42`) |

`crear_reserva` (`reservas/servicios.py:47`) las orquesta: valida el modelo, aplica RN-03 y RN-02, calcula el total y recién entonces guarda. Cada regla lanza `ValidationError` con un mensaje claro y la vista lo muestra con `messages.error`.

### 3.4 Validaciones de modelo (red de seguridad aunque se salte el formulario)

| ID | Validación | Dónde |
|---|---|---|
| RV-01 | Documento de 6 a 15 letras o números, único | `huespedes/validaciones.py:8` y `huespedes/models.py:12-17` |
| RV-02 | Nombre obligatorio, no solo espacios | `Huesped.clean()` (`huespedes/models.py:30`) |
| RV-03 | País obligatorio, no solo espacios | `Huesped.clean()` (`huespedes/models.py:36`) |
| RV-04 | Número de habitación entre 1 y 999, único | `habitaciones/models.py:37-43` |
| RV-05 | Camas entre 1 y 12 | `habitaciones/models.py:44-46` |
| RV-06 | Precio por noche mayor que 0 | `habitaciones/validaciones.py:6` |
| RV-07 | Ingreso no puede estar en el pasado (al crear) | `Reserva.clean()` (`reservas/models.py:59-62`) |
| RV-08 | Personas mayor o igual a 1 | `reservas/models.py:33` |
| RV-09 | Estadía de hasta 30 noches e ingreso con hasta 365 días de anticipación (al crear) | `Reserva.clean()` (`reservas/models.py:55-64`) |

Además, `Reserva.clean()` impide reservar con un huésped o una habitación dados de baja (`reservas/models.py:65-68`).

## 4. Tecnologías y dependencias

| Tecnología | Versión | Uso |
|---|---|---|
| Python | 3.13 o superior (verificado con 3.14.7) | Lenguaje |
| Django | 5.2.20 (`requirements.txt`) | Framework |
| python-dotenv | 1.2.4 (`requirements.txt`) | Lee el archivo `.env` |
| SQLite | incluida con Python | Base de datos de desarrollo |
| Bootstrap 5.3.3 y Bootstrap Icons 1.11.3 | por CDN | Estilos, íconos y menú colapsable |
| Google Fonts (Outfit) | por CDN | Tipografía de la identidad visual |

`requirements.txt` tiene solo `Django` y `python-dotenv`. Las dependencias de Django (`asgiref`, `sqlparse`, `tzdata`) se instalan solas. **Se necesita conexión a internet para ver el sitio completo**, porque Bootstrap, los íconos y las fuentes se cargan desde CDN.

## 5. Instalación desde cero

Requisitos previos: Python 3.13 o superior y `pip`. Los comandos se ejecutan en la carpeta donde está `manage.py`.

### 5.1 Windows (PowerShell)

```powershell
# 1. Entrar a la carpeta del proyecto (el zip descomprimido)
cd CHECKPOINT

# 2. Crear y activar el entorno virtual
python -m venv .venv
.venv\Scripts\Activate.ps1
#    Si PowerShell bloquea el script:  Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
#    En cmd.exe se activa con:         .venv\Scripts\activate.bat

# 3. Instalar dependencias
pip install -r requirements.txt

# 4. Crear el archivo .env a partir del ejemplo
copy .env.example .env

# 5. Generar una SECRET_KEY y pegarla en .env (variable DJANGO_SECRET_KEY)
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"

# 6. Crear las tablas
python manage.py migrate

# 7. Cargar datos de ejemplo
python manage.py cargar_demo

# 8. Crear el usuario del personal (pide nombre, mail opcional y contraseña)
python manage.py createsuperuser

# 9. Levantar el servidor
python manage.py runserver
```

### 5.2 Linux y macOS

```bash
cd CHECKPOINT
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
# pegar la clave en .env, en DJANGO_SECRET_KEY=
python manage.py migrate
python manage.py cargar_demo
python manage.py createsuperuser
python manage.py runserver
```

### 5.3 El archivo `.env`

`.env.example` trae tres variables; `.env` **no se incluye en el zip** (tampoco `db.sqlite3` ni `.venv/`) y **nunca se comparte**:

```
DJANGO_SECRET_KEY=<la clave generada en el paso 5>
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
```

Si falta `DJANGO_SECRET_KEY` el proyecto no arranca (falla a propósito: `config/settings.py:20`). Con la clave de ejemplo (`cambiar-por-una-clave-larga-y-aleatoria`) arranca, pero **no hay que usarla** salvo para probar.

### 5.4 Notas importantes

- `cargar_demo` **no crea usuarios**: hace falta `createsuperuser` para entrar a la gestión. Se puede ejecutar más de una vez sin duplicar datos.
- `cargar_demo` crea 6 comodidades, 8 habitaciones (la 8 queda dada de baja a propósito), 10 huéspedes (uno dado de baja) y 8 reservas con fechas relativas a hoy (una cancelada).
- Si cambiás los modelos: `python manage.py makemigrations` y luego `migrate`.

## 6. Ejecución

Con el servidor levantado (`python manage.py runserver`):

| Qué | URL | Acceso |
|---|---|---|
| Portada | http://127.0.0.1:8000/ | Público |
| Catálogo de habitaciones | http://127.0.0.1:8000/catalogo/ | Público |
| Iniciar sesión | http://127.0.0.1:8000/accounts/login/ | Público |
| Reservas (destino tras el login) | http://127.0.0.1:8000/reservas/ | Personal |
| Huéspedes | http://127.0.0.1:8000/huespedes/ | Personal |
| Habitaciones (gestión) | http://127.0.0.1:8000/habitaciones/ | Personal |
| Comodidades | http://127.0.0.1:8000/comodidades/ | Personal |
| Administración de Django | http://127.0.0.1:8000/admin/ | Personal con permiso de staff |

## 7. Tests

La suite usa `django.test.TestCase`, un grupo de tests por app, y cubre cada regla y cada validación con un caso válido y uno inválido.

```bash
python manage.py test                 # toda la suite: 159 tests
python manage.py test huespedes       # 31 tests
python manage.py test habitaciones    # 42 tests
python manage.py test reservas        # 86 tests
```

Resultado esperado: `Ran 159 tests ... OK` (31 + 42 + 86). Las pruebas usan una base de datos temporal; no tocan `db.sqlite3`.

## 8. Estructura de carpetas

```
CHECKPOINT/
├── manage.py
├── requirements.txt
├── .env.example               # plantilla de variables de entorno (.env no se versiona)
├── config/                    # settings.py y urls.py raíz
├── huespedes/                 # app: models, forms, views, urls, admin, validaciones, tests
├── habitaciones/              # app: Habitacion y Comodidad, portada y catálogo públicos
├── reservas/                  # app: Reserva, servicios.py, management/commands/cargar_demo.py
├── templates/                 # base.html, includes "_*.html", una subcarpeta por app,
│                              # registration/ (login) y páginas de error 403/404/500
└── static/                    # css/checkpoint.css, css/admin.css, img/ (logo, isotipo, favicon)
```

## 9. Bonus implementados

1. **Login y logout** del personal: `django.contrib.auth.urls` en `/accounts/`, `@login_required` en la gestión, logout por POST con token CSRF (`templates/_navbar.html:28-31`).
2. **Admin personalizado**: `list_display`, `list_filter`, `search_fields`, `readonly_fields`, `date_hierarchy`, acciones de baja y reactivación, acción de cancelar reservas, `TabularInline`, `filter_horizontal` y marca propia del sitio (`config/urls.py:12-14`, `static/css/admin.css`).
3. **Identidad visual propia**: isotipo, logo y favicon en SVG, tema azul noche propio con variables `--cp-*`, tipografía Outfit y fotos con licencia libre (`static/css/checkpoint.css`, `static/img/fotos/`).

## 10. Limitaciones conocidas

- La capacidad (RN-03) se controla **al crear** la reserva. Si después se reducen las camas de una habitación o se la da de baja, las reservas ya confirmadas no cambian solas (la pantalla de confirmación de la baja lo avisa). Resolverlo obligaría a `habitaciones` a consultar `reservas` y rompería la dirección de dependencias.
- `cargar_demo` no crea reservas "finalizadas", porque todas pasan por `crear_reserva` y RV-07 prohíbe ingresos en el pasado. La etapa "Finalizada" se calcula sola con las fechas y se prueba en los tests.
- **Mails solo por consola**: la recuperación de contraseña existe como rutas de `django.contrib.auth`, pero el envío usa `EMAIL_BACKEND` de consola (`config/settings.py:112`) y no hay enlace desde el login; enviar mails está fuera de alcance.
- No hay reservas online del público ni pagos ni API (fuera de alcance de la guía).
- Es un proyecto de desarrollo: para publicarlo hay que ajustar la configuración de producción.

## 11. Equipo

| Integrante | Rol | Responsable de |
|---|---|---|
| **Julián** | Backend | Configuración del proyecto, app `huespedes`, login y admin; documentación: README y manual técnico |
| **Lucio** | Frontend y UX | Identidad visual, templates, app `habitaciones` y catálogo; presentación y guion de la demo |
| **Kevin** | QA y testing | App `reservas`, `servicios.py`, tests y `cargar_demo`; guiones de defensa, guías por integrante y banco de preguntas |

## 12. Créditos y fuentes

- Material de la cátedra de Programación 2 (manual de Python y Django, apuntes y el proyecto BANCO como molde).
- Documentación oficial de Django 5.2 y de Bootstrap 5.3 para lo que la cátedra no cubre.
- Bootstrap, Bootstrap Icons y Google Fonts (Outfit) por CDN.
- Fotos de [Unsplash](https://unsplash.com) bajo la Licencia Unsplash (uso libre); autor y origen de cada una en `static/img/fotos/CREDITOS.md`.
- Mapa: Google Maps embebido (sin clave de API). Dirección de la UTN Facultad Regional La Plata según su sitio oficial; coordenadas según Wikipedia.
