# Documentación técnica — CanchaLibre

## Arquitectura

CanchaLibre es una aplicación monolítica Django organizada por dominios:

| Aplicación | Responsabilidad |
| --- | --- |
| `core` | Páginas públicas, autenticación, cierre de sesión y autorización compartida. |
| `usuarios` | Modelo de usuario personalizado, registro y CRUD administrativo. |
| `canchas` | Deportes, canchas, imágenes y modelo canónico de `Reserva`. |
| `reservas` | Formularios, disponibilidad, agenda, creación, cancelación y listado administrativo. |

Los templates heredan de `templates/base.html`. Los estilos generales se cargan desde `static/css/estilos.css` y los ajustes de componentes desde `static/css/ajustes.css`.

## Modelo de datos

### Usuario

`usuarios.Usuario` hereda de `AbstractUser`, reemplaza `username` por `email` como identificador y conserva los campos de Django `is_active`, `is_staff` e `is_superuser`.

Los datos personales incluyen nombre, apellido, DNI, teléfono y fecha de nacimiento. El gestor `AdministradorDeUsuarios` crea usuarios y superusuarios usando email.

### Deporte y cancha

`canchas.Deporte` almacena disciplinas con nombre único, normalizado y validado.

`canchas.Cancha` pertenece a un deporte y tiene tipo, nombre, precio por hora, fotografía y estado `Habilitada` o `Deshabilitada`. La combinación `deporte`, `tipo` y `nombre` es única.

### Reserva

`canchas.Reserva` es el único modelo persistente de reservas; el módulo `reservas` no declara una tabla duplicada. Sus estados son:

| Estado | Efecto en disponibilidad |
| --- | --- |
| `Pendiente` | Bloquea horario. |
| `Confirmada` | Bloquea horario. |
| `Cancelada` | Libera horario. |

La reserva contiene cancha, usuario, nombre del cliente, fecha, hora de inicio, hora de fin y estado.

No se usa una restricción única por intervalo exacto, porque impediría crear nuevamente la misma franja tras una cancelación. La regla de no superposición se implementa en el modelo, formulario y vista transaccional.

## Flujo de reserva

1. La disponibilidad muestra franjas de una hora entre las 08:00 y 23:00.
2. El cliente elige una franja libre y accede a `/reservas/nueva/` con cancha, deporte, fecha y horarios precargados.
3. `ReservaForm` verifica fecha, rango horario, estado de cancha y ausencia de superposición con reservas activas.
4. `crear_reserva` abre una transacción, bloquea la fila de la cancha con `select_for_update()` y consulta otra vez solapamientos activos.
5. Si no existe conflicto, guarda la reserva como `Confirmada`.

El solapamiento se detecta con la condición:

```text
reserva_existente.hora_inicio < hora_fin_solicitada
AND reserva_existente.hora_fin > hora_inicio_solicitada
```

Esto también cubre solapamientos parciales.

## Disponibilidad y agenda

### Disponibilidad

La vista `reservas.disponibilidad` es de consulta pública. Muestra solo canchas habilitadas y no expone nombre, email ni otros datos de los clientes que reservaron una franja. La creación posterior exige autenticación.

El selector de canchas contiene metadatos de deporte y se filtra en el navegador; el servidor vuelve a aplicar el filtro al consultar, por lo que no depende de JavaScript para ser correcto.

### Agenda de reservas

La vista `reservas.agenda` requiere staff activo. Recupera únicamente las reservas activas de la fecha solicitada mediante `select_related`, las agrupa por cancha y genera bloques consecutivos para reservas de más de una hora.

La agenda adapta su representación a los datos existentes, sin añadir estados persistentes:

| Representación | Condición |
| --- | --- |
| Disponible | Franja futura sin reserva activa. |
| Reservada | Reserva activa futura. |
| En juego | Hora actual dentro del intervalo reservado. |
| Finalizada | Reserva de fecha u horario anterior. |
| Vencida | Franja sin reserva que ya pasó. |
| No habilitada | Cancha deshabilitada. |

El detalle de una reserva, con datos del cliente e importe calculado, se entrega solamente en la agenda staff. No existe módulo de pagos; por eso no se persiste ni muestra un estado de pago ficticio.

## Autorización y seguridad

- `core.auth.es_staff` exige autenticación, `is_active` e `is_staff`.
- `staff_required` protege vistas administrativas también frente a accesos directos por URL.
- Las reservas propias se filtran por `usuario`; un cliente no puede cancelar reservas ajenas.
- La redirección posterior al login se valida con `url_has_allowed_host_and_scheme` para evitar redirecciones abiertas.
- Para una cuenta inhabilitada se muestra un mensaje de soporte solo cuando la contraseña también es correcta; con una contraseña incorrecta se conserva un mensaje genérico.
- Las fotos de canchas aceptan JPG, PNG y WEBP válidos de hasta 5 MB.

## Archivos estáticos y media

`STATIC_URL` es `static/` y `STATICFILES_DIRS` incluye el directorio `static/`. La carga puede comprobarse con:

```bash
python manage.py findstatic css/ajustes.css --first
```

Las fotos de canchas se guardan bajo `MEDIA_ROOT/canchas/`; `MEDIA_URL` es `/media/`.

Cuando se cambia `ajustes.css`, `templates/base.html` actualiza el parámetro de versión del enlace para evitar que el navegador conserve una hoja de estilos desactualizada.

## Migraciones

Las migraciones están en cada aplicación. La migración más reciente de reservas es:

```text
canchas/0005_remove_reserva_unique_reserva_cancha_fecha_hora.py
```

Elimina la restricción única de horario exacto, incompatible con liberar horarios cancelados. Aplicar con:

```bash
python manage.py migrate
```

## Pruebas automatizadas

`config.settings_test` hereda la configuración general y reemplaza exclusivamente la base por SQLite en memoria. Esto permite ejecutar pruebas sin depender de MySQL:

```bash
python manage.py test --settings=config.settings_test
```

La suite actual cubre:

- validaciones y CRUD de usuarios, deportes y canchas;
- inicio de sesión, cuentas inhabilitadas y redirecciones seguras;
- permisos de staff y clientes;
- creación, confirmación, cancelación y privacidad de reservas;
- filtros de disponibilidad y agenda;
- superposiciones completas y parciales;
- liberación de horarios cancelados.

La protección transaccional está implementada para MySQL. Una prueba de concurrencia real debe ejecutarse contra MySQL con dos conexiones independientes, porque SQLite no reproduce el bloqueo de filas de `select_for_update()`.

## Operación

Comandos habituales:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate
python manage.py runserver
```

Para verificar la conexión de producción:

```bash
python manage.py shell -c "from django.db import connection; connection.cursor().execute('SELECT 1'); print('Conexión OK')"
```
