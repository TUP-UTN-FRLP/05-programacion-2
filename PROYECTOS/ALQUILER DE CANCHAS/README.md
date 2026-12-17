# CanchaLibre

Sistema web para administrar canchas deportivas y gestionar reservas, desarrollado como proyecto final de Programación II (TUP UTN FRLP).

## Integrantes

- Camila Tisera — Líder técnica
- Manuel Lorea
- Joaquín Tovio

## Funcionalidades

- Catálogo público de canchas habilitadas, con filtro por deporte.
- Registro e inicio de sesión con correo electrónico.
- Administración de usuarios, canchas y deportes para personal staff.
- Alta de reservas con confirmación inmediata.
- Validación de fecha, horario operativo, cancha habilitada y superposición.
- Consulta de disponibilidad por deporte, cancha y fecha.
- Agenda diaria para staff, con filtros y detalle de reservas.
- Cancelación de reservas y liberación de los horarios cancelados.
- Carga y visualización de fotografías de canchas.

> El proyecto no posee todavía un modelo ni un flujo persistente de pagos. La agenda muestra el importe calculado a partir del precio por hora de la cancha.

## Roles y accesos

| Rol | Accesos principales |
| --- | --- |
| Visitante | Inicio, catálogo, disponibilidad y registro. No puede confirmar reservas. |
| Cliente autenticado | Crear y cancelar sus propias reservas, consultar disponibilidad y ver sus reservas. |
| Staff activo | Administración de usuarios, canchas, deportes, reservas y agenda. Puede cancelar reservas de cualquier cliente. |

Una cuenta con `is_active=False` no puede autenticarse y recibe un mensaje para contactar soporte. Las rutas administrativas se protegen en el backend mediante `staff_required`.

## Requisitos

- Python 3.8 o superior
- MySQL 8
- Dependencias de [`requirements.txt`](requirements.txt)

## Instalación

Ejecutar los comandos desde la carpeta que contiene `manage.py`.

```bash
cd "PROYECTOS/ALQUILER DE CANCHAS"
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

En Windows PowerShell, activar el entorno con:

```powershell
.venv\Scripts\Activate.ps1
```

### Variables de entorno

Crear `.env` a partir de `.env.example`:

```env
SECRET_KEY=clave_secreta
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

DATABASE_NAME=alquiler_de_canchas
DATABASE_USER=usuario_local
DATABASE_PASSWORD=contraseña_local
DATABASE_HOST=127.0.0.1
DATABASE_PORT=3306
```

Crear previamente la base de datos:

```sql
CREATE DATABASE IF NOT EXISTS alquiler_de_canchas
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;
```

### Migraciones y ejecución

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

La migración `canchas.0005_remove_reserva_unique_reserva_cancha_fecha_hora` es necesaria para que una reserva cancelada libere una franja que luego pueda volver a reservarse.

## Rutas relevantes

| Ruta | Uso |
| --- | --- |
| `/` | Inicio. |
| `/canchas/` | Catálogo público. |
| `/ingresar/` | Inicio de sesión. |
| `/usuarios/registrarme/` | Registro de clientes. |
| `/reservas/disponibilidad/` | Disponibilidad por fecha. |
| `/reservas/nueva/` | Crear reserva; requiere autenticación. |
| `/reservas/mis-reservas/` | Reservas propias. |
| `/reservas/agenda/` | Agenda diaria; requiere staff. |
| `/reservas/administracion/` | Administración de reservas; requiere staff. |
| `/usuarios/` | Administración de usuarios; requiere staff. |
| `/canchas/gestion/` | Administración de canchas; requiere staff. |
| `/admin/` | Administración estándar de Django. |

## Reglas de reservas

- Las reservas se realizan entre las **08:00** y las **23:00**.
- La fecha debe ser actual o futura.
- Solo se puede reservar una cancha habilitada.
- Una reserva nueva queda en estado `Confirmada`.
- Las reservas `Pendiente` y `Confirmada` bloquean franjas que se superponen, incluso parcialmente.
- Las reservas `Cancelada` no bloquean disponibilidad.
- Al crear una reserva se vuelve a consultar la disponibilidad dentro de una transacción y se bloquea la cancha con `select_for_update()`, compatible con MySQL.

## Pruebas

La configuración de producción usa MySQL. Para ejecutar la suite de forma aislada, el proyecto incluye `config.settings_test`, que utiliza SQLite en memoria:

```bash
python manage.py test --settings=config.settings_test
```

La suite cubre autenticación, permisos, CRUD de usuarios/deportes/canchas, disponibilidad, agenda, privacidad de datos, reservas, cancelaciones y solapamientos.

También son útiles:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
```

## Documentación técnica

La arquitectura, modelo de datos, decisiones técnicas, seguridad, agenda y estrategia de pruebas se describen en [docs/tecnica.md](docs/tecnica.md).

## Estructura principal

```text
config/       Configuración de Django y settings de pruebas
core/         Inicio, autenticación y autorización común
usuarios/     Usuario personalizado y administración de usuarios
canchas/      Deportes, canchas, imágenes y modelo de Reserva
reservas/     Disponibilidad, agenda y circuito de reservas
templates/    Template base compartido
static/       Hojas de estilo
media/        Fotografías cargadas localmente (no versionadas)
```
