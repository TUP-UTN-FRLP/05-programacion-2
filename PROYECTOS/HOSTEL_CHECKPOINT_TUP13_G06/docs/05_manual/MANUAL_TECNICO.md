# Manual técnico — CHECKPOINT

Para quien tenga que entender, mantener o defender el proyecto. La instalación y el uso están en el `README.md`; acá se explica cómo está hecho. Para recorrer el código de lo general a lo particular, con un ejemplo completo y preguntas de defensa, está la guía [`COMO_FUNCIONA_EL_CODIGO.md`](COMO_FUNCIONA_EL_CODIGO.md). Las funciones se citan por archivo y nombre, para que la cita siga valiendo aunque cambien las líneas.

Índice: 1 Arquitectura · 2 Modelos · 3 Reglas y servicios · 4 URLs y vistas · 5 Formularios y templates · 6 Roles, historial y números · 7 Seguridad · 8 Admin · 9 Tests · 10 Datos de ejemplo · 11 Cómo hacer cambios comunes.

---

## 1. Arquitectura

```mermaid
flowchart BT
    H["huespedes<br/>Huesped"]
    A["habitaciones<br/>Habitacion · Comodidad · Temporada"]
    R["reservas<br/>Reserva · Evento · Acompanante · Pago · Pedido · Resena<br/>servicios.py"]
    O["oficina<br/>Empleado · Gasto · Actividad · Promocion · Mi página · Caja · historial"]
    R --> H
    R --> A
    O --> R
```

La flecha significa "importa de". Va en una sola dirección: `huespedes` y `habitaciones` no se conocen entre sí, y ninguna de las tres primeras nombra a `oficina` en su código Python. Lo controla `DireccionDeImportsTest`. Los templates sí pueden enlazar a cualquier página con `{% url %}`, porque un enlace no es un import (D-21).

**Recorrido de un pedido web:** `config/urls.py` → `urls.py` de la app → vista (función) → formulario → `servicios.py` → modelo → base. La vista no decide reglas: llama al servicio y, si hay un `ValidationError`, muestra el mensaje.

| Archivo de cada app | Qué tiene |
|---|---|
| `models.py` | Campos, `clean()` y propiedades calculadas |
| `validaciones.py` | Validadores de campo |
| `forms.py`, `views.py`, `urls.py`, `admin.py`, `tests.py` | Lo habitual de Django |
| `reservas/servicios.py` | Reglas de negocio y operaciones con reservas |
| `reservas/eventos.py` | Eventos: las mismas operaciones, para varias habitaciones juntas |
| `huespedes/mensajes.py` | Entiende la respuesta de WhatsApp con los datos |
| `oficina/tematicas.py` | Las temáticas de la portada |
| `habitaciones/precios.py` | Precio por fecha y cómo se escribe la plata |
| `oficina/servicios.py`, `numeros.py`, `historial.py`, `permisos.py` | Personal y gastos, cuentas, historial y roles |

**Configuración** (`config/settings.py`): la clave secreta sale de `.env` y, si falta, el proyecto no arranca. `HORA_INGRESO` (14) y `HORA_EGRESO` (10) se cambian en un solo lugar. No hay precio de contado: solo se paga con efectivo o transferencia y hay un único precio. `DJANGO_DATOS` permite probar con otra base sin tocar la de trabajo.

## 2. Modelos

```mermaid
erDiagram
    HUESPED ||--o{ RESERVA : "reservas (PROTECT)"
    HABITACION ||--o{ RESERVA : "reservas (PROTECT)"
    HABITACION }o--o{ COMODIDAD : "comodidades (N:M)"
    HABITACION ||--o{ FOTOHABITACION : "fotos (CASCADE)"
    HABITACION ||--o{ PEDIDO : "pedidos (PROTECT)"
    HUESPED ||--o{ EVENTO : "eventos (PROTECT)"
    EVENTO |o--o{ RESERVA : "reservas (PROTECT)"
    RESERVA ||--o{ ACOMPANANTE : "acompanantes (PROTECT)"
    RESERVA ||--o{ PAGO : "pagos (PROTECT)"
    RESERVA |o--o| PEDIDO : "pedido (1:1)"
    RESERVA |o--o| RESENA : "resena (1:1)"
    EMPLEADO ||--o{ CAMBIOSUELDO : "cambios_sueldo (PROTECT)"
    CATEGORIAGASTO ||--o{ GASTO : "gastos (PROTECT)"
    USER |o--o| EMPLEADO : "empleado (1:1)"
    TEMPORADA |o--o| PROMOCION : "promocion (1:1, SET_NULL)"
```

`Actividad`, `RegistroCambio`, `PaginaWeb`, `FechaEspecial` y `CierreCaja` no tienen relaciones.

| Modelo | Lo importante |
|---|---|
| `Huesped` | Se identifica por documento (único). Si tiene teléfono, documento y país se pueden completar cuando llega (D-67). `por_telefono()` reconoce por documento, o por teléfono y nombre; si estaba de baja lo reactiva, y si no existe lo crea |
| `Habitacion` | `precio_noche` es por la habitación completa. `capacidad` va entre las camas y el doble de las camas. `excepcion` marca "para limpiar" o "en mantenimiento"; el resto del estado se calcula |
| `Comodidad` | La relación N:M que usa el filtro del catálogo |
| `Temporada` | Un rango de fechas y un porcentaje. Si dos coinciden, vale la más corta (D-71) |
| `Reserva` | Guarda `total_lista` (la suma de las noches) y `total` (lo que paga: igual al anterior salvo que el Dueño haya hecho un descuento). Guarda 3 estados: `pendiente`, `confirmada` y `cancelada`. "Vencida", "En curso" y "Finalizada" se calculan con la fecha (propiedades `vencida` y `etapa`), por eso nunca quedan desactualizadas |
| `Evento` | Nombre, titular, fechas y cuántos son. No guarda total ni estado: los calcula con sus reservas, una por habitación (D-116) |
| `Acompanante` | Nombre, apellido y documento de quien se aloja con el titular (D-117) |
| `Pago` | Cobro o devolución, en efectivo o por transferencia. El saldo de la reserva se calcula sumando sus pagos |
| `Promocion` | Un descuento por fechas (5 a 40 %). No calcula precios: al crearla se carga una `Temporada` con el precio más barato, de donde salen todos los precios (D-114) |
| `Pedido` | Lo que manda el visitante. Es otro modelo, no un estado de `Reserva`: así no puede ocupar lugar ni confirmarse por error (D-91) |
| `Resena` | Una por estadía terminada. Nace sin revisar |
| `Empleado` y `CambioSueldo` | Cada aumento se guarda con su fecha, y los meses pasados no cambian (D-84) |
| `Gasto` | No se borra: se anula (D-86) |
| `PaginaWeb`, `FechaEspecial` | Lo que se puede cambiar de la portada. `PaginaWeb` es una sola fila: se guarda siempre con `pk = 1` (D-119) |
| `CierreCaja` | El efectivo contado contra el registrado (D-120) |

**Por qué `PROTECT`:** no se puede borrar un huésped o una habitación con reservas. La baja es lógica (`activo=False`) y la de una reserva es cancelarla. `FotoHabitacion` usa `CASCADE` porque una foto no tiene sentido sin su habitación.

**Por qué `DecimalField`:** la plata no se guarda en `float`, que pierde centavos.

## 3. Reglas y servicios (`reservas/servicios.py`)

### 3.1 Las 3 reglas de negocio

| Regla | Función | Cómo funciona |
|---|---|---|
| No se cruzan reservas de la misma habitación | `validar_disponibilidad` | Dos estadías se cruzan si `ingreso < otro_egreso` y `egreso > otro_ingreso`. Con `<` y no `<=`, se puede entrar el día en que otra persona se va. Cuentan las confirmadas y las pendientes con plazo vigente |
| Entran tantas personas como la capacidad | `validar_capacidad` | Compara `personas` con `habitacion.capacidad` |
| El total lo calcula el sistema | `calcular_total` | Usa `cotizar`, que suma noche por noche con la temporada de cada día. Hay un solo precio: no depende de cómo se pague |

La regla de la guía "egreso posterior al ingreso" es una validación de fechas y vive en `Reserva.clean()`. El código nombra las tres reglas RN-02, RN-03 y RN-04.

### 3.2 `crear_reserva`, paso a paso

```mermaid
sequenceDiagram
    participant V as Vista
    participant S as servicios.crear_reserva
    participant M as Reserva
    participant DB as Base
    V->>S: huésped, habitación, fechas, personas, forma de pago, horas
    S->>M: full_clean() sin el total (fechas, activos)
    S->>S: validar_capacidad
    S->>DB: validar_disponibilidad
    S->>S: calcular_total
    S->>M: full_clean() completo
    S->>DB: save()
    S-->>V: reserva, o ValidationError y no se guarda nada
```

Todo ocurre dentro de `transaction.atomic()`. SQLite está configurado con `transaction_mode = IMMEDIATE`: la segunda reserva simultánea espera a que termine la primera y recién entonces mira si hay lugar (D-74).

### 3.3 Otras operaciones

| Función | Qué hace |
|---|---|
| `crear_pedido`, `aceptar_pedido`, `rechazar_pedido` | El pedido no toca `Reserva`. Al aceptarlo se crea la reserva con plazo, y se vuelve a controlar el lugar |
| `registrar_pago` | Cualquier pago confirma una reserva pendiente. No deja cobrar de más. Si el plazo venció, primero controla que el lugar siga libre |
| `registrar_devolucion`, `recuperar_reserva`, `cancelar_reserva` | Lo que dice su nombre, cada una con sus controles |
| `hacer_descuento` | El Dueño baja el total en pesos: tiene que ser menor que el total y no dejar al huésped con plata a devolver. Con 0 se saca. `mover_reserva` lo mantiene al recalcular |
| `reservar_desde_formulario` | El alta del mostrador: busca o crea al huésped, crea la reserva y, si ya pagó, el pago. Todo o nada |
| `registrar_llegada`, `registrar_salida`, `mover_reserva` | Si el huésped se va antes, se liberan las noches y el total no cambia |
| `estado_de_habitaciones` | Los 4 colores de "Hoy", calculados con la hora y las reservas |
| `aviso_al_marcar`, `marcar_mantenimiento` | Antes de cambiar el estado de una habitación, avisa si se supone que hay alguien adentro o si llega alguien hoy; el mantenimiento devuelve las reservas afectadas, sin cancelarlas |
| `hoja_del_dia` | Datos de la hoja para imprimir: llegadas, salidas, quién duerme, limpieza y desayunos |
| `habitaciones_disponibles`, `otras_fechas_con_lugar`, `combinar_habitaciones` | La búsqueda por fechas. La combinación busca la opción más barata en la que entra todo el grupo |
| `crear_resena`, `revisar_opinion` | Una opinión por estadía, que publica u oculta el Dueño |
| `dar_de_baja_a_quienes_no_pagaron` | Se llama al abrir "Hoy" y "Reservas": si la reserva venció y era la única, el huésped queda de baja. Cada vencimiento se revisa una vez |

### 3.4 Eventos (`reservas/eventos.py`)

Un evento no agrega reglas. `crear_evento` llama a `servicios.crear_reserva` por cada habitación, dentro de una transacción: si una falla, no queda nada.

| Función | Qué hace |
|---|---|
| `opciones_para_evento` | Hasta 5 combinaciones de habitaciones libres, de la más barata a la más cara. Descarta las que tienen una habitación de más y las que repiten los mismos tamaños, y agrega la que usa menos habitaciones |
| `armar_opcion` | Vuelve a controlar la opción elegida: que siga libre y que entren todos |
| `registrar_pago` | Reparte el pago en proporción a lo que falta de cada habitación. Con una seña quedan todas confirmadas |
| `cancelar_evento`, `recuperar_evento`, `registrar_llegada`, `registrar_salida`, `registrar_devolucion` | Lo mismo que para una reserva, en todas las habitaciones |
| `cargar_respuesta`, `cargar_personas` | Completan al titular y ubican a los demás en orden, hasta llenar cada habitación. Sirven también para una reserva común. Devuelven quiénes no entran |

### 3.5 La respuesta de WhatsApp (`huespedes/mensajes.py`)

`leer_respuesta(texto)` recorre los renglones. Si empieza con un dato conocido ("DNI:", "País:"), lo guarda en su campo; debajo de "Acompañantes", cada renglón es una persona. Acepta puntos en el documento, números adelante, mayúsculas o minúsculas y "Ruiz, Ana". Lo que no entiende vuelve en `sin_leer` y la pantalla lo muestra: **no adivina**. Nada se guarda sin pasar por `full_clean()`.

## 4. URLs y vistas

Todas las vistas son funciones (D-11). El alta y la edición usan una vista para GET y POST, un `ModelForm`, `redirect` después de guardar y `messages`.

| Dirección | Nombre | Acceso |
|---|---|---|
| `/`, `/disponibilidad/` | `reservas:portada`, `disponibilidad` | Público |
| `/catalogo/`, `/catalogo/<pk>/` | `habitaciones:catalogo`, `detalle_habitacion` | Público |
| `/pedir/`, `/pedido/<codigo>/` | `reservas:crear_pedido`, `estado_pedido` | Público; la segunda, con su código secreto |
| `/opiniones/`, `/opinar/<token>/` | `reservas:opiniones`, `opinar` | Público; la segunda, con un enlace firmado |
| `/actividades/` | `oficina:actividades` | Público |
| `/hoy/`, `/hoy/habitaciones/<pk>/marcar/` | `reservas:panel`, `marcar_habitacion` | Personal |
| `/pedidos/<pk>/`, `.../rechazar/` | `reservas:responder_pedido`, `rechazar_pedido` | Personal |
| `/reservas/`, `nueva/`, `<pk>/` | `reservas:listar_reservas`, `crear_reserva`, `detalle_reserva` | Personal |
| `/reservas/<pk>/` + `pago/`, `devolucion/`, `descuento/` | `registrar_pago` (pantalla de plata), `registrar_devolucion`, `hacer_descuento` | Personal; las dos últimas solo por POST, y el descuento solo con el permiso `reservas.hacer_descuento` (Dueño) |
| `/hoy/imprimir/`, `/reservas/<pk>/imprimir/`, `/actividades/<pk>/lista/` | `reservas:hoja_del_dia`, `ficha_para_firmar`, `oficina:lista_actividad` | Personal; hojas para imprimir |
| `/reservas/<pk>/` + `llegada/`, `salida/`, `cambiar/`, `recuperar/`, `cancelar/` | `registrar_llegada`, `registrar_salida`, `mover_reserva`, `recuperar_reserva`, `cancelar_reserva` | Personal |
| `/eventos/`, `nuevo/`, `<pk>/` y `<pk>/` + `imprimir/`, `personas/`, `pago/`, `devolucion/`, `cancelar/`, `recuperar/`, `marcar/` | `reservas:listar_eventos`, `crear_evento`, `detalle_evento`… | Personal |
| `/reservas/<pk>/personas/`, `/personas/<pk>/editar/` y `quitar/` | `cargar_acompanantes`, `editar_acompanante`, `quitar_acompanante` | Personal |
| `/pagos/<pk>/comprobante/` | `reservas:ver_comprobante` | Personal con permiso |
| `/huespedes/` y `/habitaciones/` + `nuevo` o `nueva`, `<pk>/editar/`, `baja/`, `reactivar/` | CRUD de cada app | Personal |
| `/comodidades/`, `/precios/` | Comodidades y temporadas, dentro de Habitaciones | Personal |
| `/actividades/administrar/` y siguientes | `oficina:administrar_actividades`… | Personal |
| `/mi-pagina/`, `/mi-pagina/fechas/…`, `/caja/` | `oficina:mi_pagina`, `crear_fecha_especial`…, `caja` | Personal |
| `/opiniones/revisar/` y `<pk>/revisar/` | `reservas:revisar_opiniones`, `revisar_opinion` | Solo Dueño |
| `/numeros/`, `/personal/`, `/gastos/`, `/historial/` | `oficina:…` | Solo Dueño |
| `/promociones/`, `nueva/`, `<pk>/enviar/`, `<pk>/quitar/` | `oficina:listar_promociones`, `crear_promocion`, `enviar_promocion`, `quitar_promocion` | Solo Dueño |

**Nueva reserva** son 3 pasos en una misma dirección, con los datos en la barra de direcciones y sin JavaScript (D-83). `crear_reserva` decide en qué paso está, `_buscar_lugar` lee la búsqueda y `_huesped_y_pago` atiende el último paso. Ese paso pregunta **"¿Es la primera vez?"**: si es la primera, pide nombre y WhatsApp; si ya vino, se lo busca escribiendo (`Huesped.buscar`, con un `<datalist>` del navegador, sin JavaScript) y, si hay dudas, se elige entre las coincidencias. **Nuevo evento** funciona igual (`crear_evento`): cuántos son, qué habitaciones, y titular y pago, con el mismo formulario. En los dos, el botón "Completar los datos" lee la respuesta pegada y llena el formulario **sin guardar**.

Cambiar el estado de una habitación (`marcar_habitacion`) son dos pasos: se elige y después se confirma, con el aviso de `servicios.aviso_al_marcar`.

## 5. Formularios y templates

- `PagoForm` y `DatosReservaForm` exigen marcar que se revisó la cuenta si el pago es por transferencia (D-92). Las únicas formas de pago son efectivo y transferencia.
- `DescuentoForm` (monto en pesos) solo se muestra a quien tiene el permiso de descuento; la regla está en `servicios.hacer_descuento`.
- `PedidoForm` tiene un **campo trampa** escondido: si viene lleno, lo mandó un robot y no se guarda nada.
- El formulario protege a la persona; el modelo protege al sistema. Las validaciones están en el modelo y valen también desde el admin o la consola.
- `templates/base.html` tiene los bloques `titulo` y `contenido`. `formulario.html` y `confirmar_accion.html` se comparten entre todas las apps. Las partes reutilizables empiezan con `_`.
- `_solapas.html` dibuja las pestañas de Habitaciones, Números y Mi página.
- Los colores, letras y tamaños están al principio de `static/css/checkpoint.css` como variables `--cp-*`. Cada estado se muestra con color **y** palabra. Los gráficos son HTML y CSS. Con sesión iniciada, `<html>` lleva `data-bs-theme="dark"`: la zona del personal está en modo oscuro azul y cambian solo los colores. Las hojas para imprimir usan `@media print` para ocultar el menú y los botones.

## 6. Roles, historial y números

**Roles** (`oficina/permisos.py`). `crear_grupos` crea los grupos Dueño y Recepción al migrar. El Dueño suma los permisos `ver_oficina`, `change_resena` y `reservas.hacer_descuento`; los dos grupos pueden ver comprobantes (`view_pago`). El decorador `solo_duenio` manda al login a quien no entró y responde 403 a quien entró sin permiso. Ocultar un enlace del menú no alcanza: el control está en la vista.

**Historial** (`oficina/historial.py`). Responde quién hizo qué y cuándo. Son tres piezas:
1. `RecordarUsuarioMiddleware` guarda qué usuario está haciendo el pedido web.
2. Django avisa con una señal cada vez que se guarda (`post_save`) o se elimina (`post_delete`) algo de la lista `MODELOS`.
3. `anotar` escribe un renglón, por ejemplo "Paula Quiroga cargó pago: …". Si no hay nadie del personal con sesión, no anota nada.

Por eso en estos modelos no se usa `.update()`, que no dispara señales (D-75). Hay una sola excepción, a propósito: la baja automática de quien no pagó, porque la hace el sistema y no quien abrió la página (D-118).

**Números** (`oficina/numeros.py`). Ganancia = lo cobrado − lo devuelto − los gastos − los sueldos. Los sueldos no se cargan: `sueldo_devengado` los calcula por día trabajado, hasta hoy. Así un mes recién empezado no da pérdida y un aumento no cambia los meses anteriores.

**Mi página.** `PaginaWeb.para_mostrar()` devuelve la foto y los textos de hoy; si ya pasó el último día, devuelve los de siempre. La portada los recibe por `oficina/context_processors.py`, así `reservas` no nombra a `oficina`.

**Caja.** `caja_abierta()` suma los pagos en efectivo desde el último cierre. `cerrar_caja()` compara con lo contado. El total que vio la persona viaja escondido en el formulario: si entró un pago mientras contaba, no cierra y avisa.

## 7. Seguridad

| Riesgo | Cómo se cubre |
|---|---|
| Entrar sin permiso | `@login_required` en toda la gestión y `solo_duenio` en lo del Dueño. Un test recorre las direcciones de `oficina` como visitante y como Recepción |
| Que un visitante confirme una reserva | Ninguna dirección pública crea ni cambia `Reserva` o `Pago`. Hay un test que las recorre |
| Formularios falsos | `{% csrf_token %}` en todos los POST. Los cambios de estado son solo por POST |
| Archivos peligrosos | `validar_comprobante` mira el contenido, no solo el nombre |
| Comprobantes a la vista | Se guardan en `privado/`, sin dirección pública, y los entrega una vista con permiso (`FileResponse`) |
| Pedidos basura | Campo trampa y hasta 2 pedidos sin responder por teléfono |
| Adivinar el pedido de otra persona | Código al azar de `secrets`. El enlace de la opinión va firmado |
| Secretos en el código | `.env`, que no se entrega |

`python manage.py check --deploy` da 4 avisos, todos de HTTPS (W004, W008, W012 y W016). Para publicar hay que poner `DJANGO_DEBUG=False`, definir `SECURE_HSTS_SECONDS`, `SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE` y `CSRF_COOKIE_SECURE`, y hacer que el servidor web entregue `static/` y `media/`, **nunca** `privado/`.

Para ver la página 404 propia, hay que arrancar con `DJANGO_DEBUG=False` y `python manage.py runserver --insecure`.

## 8. Admin

Las entidades están registradas con `list_display`, `list_filter`, `search_fields` y `readonly_fields`. Además hay acciones para dar de baja, reactivar y cancelar; `TabularInline` para las fotos, las comodidades y los pagos; y `date_hierarchy` en las reservas. Pagos, pedidos, opiniones, gastos, cambios de sueldo e historial son **solo de consulta**: se cargan desde las pantallas, donde corren las reglas.

## 9. Tests

707 tests con `django.test.TestCase`: 66 en `huespedes`, 88 en `habitaciones`, 391 en `reservas` y 162 en `oficina`.

| Qué prueba | Clases |
|---|---|
| Regla 1, sin cruces | `DisponibilidadTest`, `DisponibilidadFase2Test` |
| Regla 2, capacidad | `CapacidadTest` |
| Regla 3, total | `TotalTest`, `CotizacionTest`, `PreciosTest` |
| Validaciones de modelo | `HuespedModeloTest`, `HabitacionModeloTest`, `ReservaModeloTest`, `ValidarComprobanteTest`… |
| El cliente no confirma | `PedidoNoOcupaLugarTest`, `ConfirmarSoloConPagoTest` |
| Permisos | `PermisosDeOficinaTest`, `AutenticacionTest` |
| Descuento del Dueño | `DescuentoTest`, `DescuentoVistaTest` |
| Aviso al cambiar una habitación, hojas para imprimir | `AvisoAlMarcarTest`, `HojaDelDiaTest` |
| Promociones | `PromocionTest`, `DiasFlojosTest`, `PromocionVistasTest` |
| Eventos | `OpcionesParaEventoTest`, `CrearEventoTest`, `PlataDelEventoTest`, `CircuitoDelEventoTest`, `EventosVistasTest` |
| Nombres y WhatsApp | `LeerRespuestaTest`, `CargarRespuestaTest`, `AcompananteTest` |
| Baja automática | `BajaAutomaticaTest` |
| Mi página y caja | `MiPaginaTest`, `FechaEspecialTest`, `CajaTest`, `PantallasDeRecepcionTest` |
| Cuentas contra un cálculo a mano | `SueldosTest`, `IngresosTest`, `GastosYResumenTest` |

Las pruebas usan una base temporal. Las que suben archivos usan carpetas temporales que se borran al terminar.

## 10. Datos de ejemplo (`oficina/management/commands/cargar_demo.py`)

22 habitaciones con 68 plazas, 20 huéspedes, reservas con pagos, pedidos sin responder, 6 empleados, gastos, temporadas, actividades, una promoción, opiniones, un evento de 26 personas, dos fechas especiales y un cierre de caja. Las fechas son relativas a hoy. Todo pasa por `full_clean()` y por los servicios, y repetir el comando no duplica nada. Los usuarios `duenio` y `recepcion` solo se crean con `DJANGO_DEBUG=True` y una `DEMO_CLAVE`.

## 11. Cómo hacer cambios comunes

| Quiero… | Dónde |
|---|---|
| Cambiar los horarios de ingreso y egreso | `config/settings.py` |
| Cambiar el plazo para pagar | `HORAS_DE_PLAZO`, en `reservas/servicios.py`, y las opciones en `reservas/forms.py` |
| Cambiar el máximo de personas por habitación | `PLAZAS_MAXIMAS`, en `habitaciones/models.py`, y una migración |
| Anotar otro modelo en el historial | La lista `MODELOS`, en `oficina/historial.py` |
| Dejar una pantalla solo para el Dueño | `@solo_duenio` sobre la vista |
| Cambiar una temática de la portada o sumar otra | `TEMATICAS`, en `oficina/tematicas.py`, y su foto en `static/img/fotos/lugar/` |
| Cambiar cuántas opciones se ofrecen para un evento | `OPCIONES_A_MOSTRAR`, en `reservas/eventos.py` |
| Cambiar el mensaje que pide los datos | `templates/reservas/_mensaje_pedir_datos.txt` |
| Cambiar los colores | Las variables del principio de `static/css/checkpoint.css` |
| Cambiar un modelo | `python manage.py makemigrations` y después `migrate` |
| Cambiar quién puede hacer descuentos | El permiso `reservas.hacer_descuento`, en `crear_grupos` (`oficina/permisos.py`) |
| Cambiar el rango de una promoción | Los validadores de `Promocion.descuento`, en `oficina/models.py` |

Para una explicación de lo general al detalle, con preguntas típicas de la defensa, ver [`COMO_FUNCIONA_EL_CODIGO.md`](COMO_FUNCIONA_EL_CODIGO.md). El porqué de cada elección está en `docs/02_planificacion/DECISIONES.md`, y lo que sale de la cátedra, en `docs/00_catedra/TRAZABILIDAD.md`.
