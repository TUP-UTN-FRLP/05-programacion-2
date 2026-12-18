# Cómo funciona el código de CHECKPOINT

Guía para Julián, Lucio y Kevin, y para quien evalúe el trabajo. Está pensada para alguien que cursó Programación 2: primero se ve el panorama general y después el detalle. Todo lo que se dice acá se puede encontrar en el código. Se cita por **archivo y nombre de función**, no por número de línea, porque las líneas cambian.

Esta guía explica **cómo funciona**. Para instalar y correr el sistema está el [`README.md`](../../README.md). Para la referencia técnica (URLs, formularios, seguridad) está el [`MANUAL_TECNICO.md`](MANUAL_TECNICO.md). El porqué de cada elección está en `docs/02_planificacion/DECISIONES.md`.

Índice: 1 Qué es · 2 El recorrido de un pedido · 3 Carpetas · 4 Las apps · 5 Modelos · 6 Dónde se valida · 7 Reglas de negocio · 8 Vida de una reserva · 8 bis Eventos y nombres · 9 El precio · 10 Pagos y comprobantes · 11 Estado de las habitaciones · 12 Templates · 13 Login y permisos · 14 Oficina · 15 `cargar_demo`, admin y tests · 16 Cómo agregar algo · 17 Si quiero cambiar X, toco Y · 18 Glosario y preguntas de la defensa.

---

## 1. Qué es el sistema

CHECKPOINT es una aplicación web hecha con Django 5.2 y SQLite para un hostel ficticio de Bariloche. Tiene una parte pública (portada, catálogo, búsqueda por fechas, pedido, opiniones, actividades) y una parte privada para el personal (panel "Hoy", reservas, pagos, huéspedes, habitaciones, y para el Dueño las cuentas del negocio).

| Quién | Qué puede hacer |
|---|---|
| **Visitante** (sin cuenta) | Mirar habitaciones y precios, buscar lugar por fechas y **mandar un pedido**. Un pedido no ocupa ninguna habitación |
| **Recepción** (con login) | Responder pedidos, cargar reservas, cobrar y devolver plata, registrar llegadas y salidas, marcar habitaciones, cambiar los precios por fechas, administrar actividades |
| **Dueño** (con login) | Todo lo de Recepción, más: descuentos, Números, empleados y sueldos, gastos, promociones, opiniones e historial |

La idea central: **el cliente nunca confirma una reserva**. Solo manda un pedido. Confirma el personal, cuando ve la plata en la cuenta.

---

## 2. El recorrido de un pedido web

### 2.1 Panorama general

Cada vez que alguien abre una dirección, Django hace siempre lo mismo:

```
Navegador ──► config/urls.py ──► <app>/urls.py ──► vista (función)
                                                      │
                          formulario ◄────────────────┤  valida lo que escribió la persona
                          servicio   ◄────────────────┤  aplica las reglas de negocio
                          modelo     ◄─ ORM ─► SQLite │  guarda y valida otra vez
                                                      ▼
                       context processors + contexto ──► template ──► HTML
```

1. **`config/urls.py`** recibe la dirección y busca en las apps con `include`.
2. **`<app>/urls.py`** asocia la dirección con una función (`path("reservas/nueva/", views.crear_reserva, name="crear_reserva")`).
3. **La vista** es una función. Recibe el `request` y devuelve una respuesta. No decide reglas.
4. **El formulario** (`forms.py`) revisa lo que escribió la persona: tipos, campos obligatorios, combinaciones.
5. **El servicio** (`servicios.py`) aplica las reglas de negocio y arma todo dentro de una transacción.
6. **El modelo** (`models.py`) tiene los campos, `clean()` y las propiedades calculadas. Con el ORM se guarda en SQLite.
7. **El template** recibe un diccionario (el *contexto*) y devuelve HTML. Los *context processors* le suman datos comunes a todos.

### 2.2 Un ejemplo completo: "Recepción carga una reserva"

Recepción entra a **Nueva reserva** (`/reservas/nueva/`). Son 3 pasos en la misma dirección. No hay JavaScript: lo que se eligió viaja en la barra de direcciones (`?ingreso=...&egreso=...&personas=2&habitacion=5`).

**Paso 0: la dirección.** `config/urls.py` incluye `reservas.urls` en `""`. En `reservas/urls.py` la ruta `reservas/nueva/` apunta a `views.crear_reserva`, con el nombre `reservas:crear_reserva`.

**Paso 1: la vista.** `reservas/views.py`, función `crear_reserva`, decorada con `@login_required`. Decide en qué paso está:

| Qué hay en la dirección | Qué hace |
|---|---|
| No hay `ingreso` | Muestra el paso 1: el buscador de fechas (`BusquedaDisponibilidadForm`) |
| Hay fechas, no hay habitación | Paso 2: llama a `servicios.habitaciones_disponibles` y muestra las libres con su total |
| Hay fechas y habitación | Paso 3: `_huesped_y_pago` |

Si la habitación elegida ya no está libre, avisa con `messages.error` y vuelve al paso 2.

**Paso 2: el formulario.** En el paso 3, `_huesped_y_pago` arma `DatosReservaForm` (`reservas/forms.py`). Ese formulario pregunta **"¿Es la primera vez que se aloja acá?"**:

- Si dice que sí, exige nombre y WhatsApp (`_controlar_huesped_nuevo`).
- Si dice que ya vino, se lo busca escribiendo (`_encontrar_huesped`, que usa `Huesped.buscar`). Si coincide más de una persona, se pide elegir.
- Si paga por transferencia, hay que tildar "Revisé que la plata entró en la cuenta".

**Paso 3: el servicio.** Con el formulario válido, la vista llama al servicio y atrapa el error:

```python
    form = DatosReservaForm(request.POST or None, request.FILES or None, initial=inicial)
    if request.method == "POST" and form.is_valid():
        try:
            reserva = servicios.reservar_desde_formulario(
                form.cleaned_data, habitacion, datos["ingreso"], datos["egreso"], datos["personas"],
            )
        except ValidationError as error:
            mostrar_errores(request, error)
```

Atención con los nombres: `views.crear_reserva` es la **pantalla**; `servicios.crear_reserva` es la **operación** que valida y guarda. Son dos funciones distintas.

`servicios.reservar_desde_formulario` (con `@transaction.atomic`) busca o crea al huésped (`Huesped.por_telefono`), anota las alergias, llama a `crear_reserva` y, si ya pagó, a `registrar_pago`. Es todo o nada: si falla el pago, no queda ni el huésped nuevo.

**Paso 4: la regla.** `servicios.crear_reserva` hace seis cosas en orden:

```python
    reserva.full_clean(exclude=["total"])                # 1. validaciones del modelo
    validar_capacidad(habitacion, personas)              # 2. RN-03
    validar_disponibilidad(habitacion, ingreso, egreso)  # 3. RN-02
    reserva.total = reserva.total_lista = calcular_total(reserva)  # 4. RN-04
    reserva.full_clean()                                 # 5. defensa en profundidad (incluye total)
    reserva.save()                                       # 6. recién acá se guarda
```

**Paso 5: el modelo y la base.** `Reserva.clean()` controla que el egreso sea posterior al ingreso, que el ingreso no esté en el pasado y que el huésped y la habitación estén activos. `save()` hace el `INSERT` en SQLite.

**Paso 6: la respuesta.** La vista arma un mensaje (`messages.success`) y hace `redirect(reserva)`. Django usa `Reserva.get_absolute_url` y llega a `detalle_reserva`, que renderiza `templates/reservas/detalle_reserva.html`. Ese patrón se llama **PRG** (*Post, Redirect, Get*): después de guardar se redirige, para que apretar F5 no repita el alta.

Si algo falla en el camino, hay un `ValidationError`, no se guarda nada y la pantalla muestra el mensaje en rojo (`_mensajes.html`).

---

## 3. Mapa de carpetas

```
CHECKPOINT_TUP13_G06/
├── manage.py            comandos de Django (runserver, migrate, test...)
├── requirements.txt     Django, python-dotenv, Pillow
├── .env / .env.example  secretos (el .env no se comparte)
├── config/              settings.py, urls.py raíz, context_processors.py, almacenamiento.py
├── huespedes/ habitaciones/ reservas/ oficina/    las 4 apps
├── templates/           base.html, partes _*.html, una carpeta por app
├── static/              css/checkpoint.css, css/admin.css, logo, favicon, fotos
├── media/               fotos subidas (las crea cargar_demo)
├── privado/             comprobantes de pago (sin dirección pública)
└── docs/                requisitos, decisiones, manuales, pruebas
```

Qué hay en cada archivo típico de una app:

| Archivo | Qué tiene |
|---|---|
| `models.py` | Campos, `__str__`, `Meta`, `clean()`, propiedades calculadas y pequeñas acciones (`cancelar`, `dar_de_baja`) |
| `validaciones.py` | Validadores de campo: funciones que reciben un valor y lanzan `ValidationError` |
| `forms.py` | `ModelForm` y `Form`: lo que se le pide a la persona |
| `views.py` | Funciones que atienden las direcciones |
| `urls.py` | `app_name` y la lista de `path(...)` |
| `servicios.py` | Reglas de negocio (solo `reservas` y `oficina`) |
| `admin.py` | Pantallas del admin de Django |
| `tests.py` | Pruebas con `TestCase` |
| `migrations/` | Historial de cambios de la base. Las crea `makemigrations` |

Archivos especiales: `habitaciones/precios.py` (precio por día y cómo se escribe la plata), `reservas/eventos.py` (varias habitaciones juntas), `huespedes/mensajes.py` (lee la respuesta de WhatsApp), `oficina/tematicas.py` (temáticas de la portada), `oficina/numeros.py` (cuentas), `oficina/historial.py` (señales y middleware), `oficina/permisos.py` (grupos), `reservas/context_processors.py` y `oficina/context_processors.py`, y `oficina/management/commands/cargar_demo.py`.

---

## 4. Las 4 apps y las dependencias

```
huespedes        habitaciones        (no se importan entre sí)
       ↖            ↗
          reservas                   (importa de las dos)
             ↑
          oficina                    (importa de las tres)
```

| App | Qué resuelve |
|---|---|
| `huespedes` | La persona que se aloja (`Huesped`) y su CRUD |
| `habitaciones` | `Habitacion`, `Comodidad`, `Temporada`, `FotoHabitacion`, el catálogo público y los precios por fechas |
| `reservas` | `Reserva`, `Evento`, `Acompanante`, `Pago`, `Pedido`, `Resena`, las reglas de negocio, la portada, la búsqueda y el panel "Hoy" |
| `oficina` | La administración: `Empleado`, `CambioSueldo`, `Gasto`, `CategoriaGasto`, `Actividad`, `Promocion`, `PaginaWeb`, `FechaEspecial`, `CierreCaja`, `RegistroCambio`, y el comando `cargar_demo` |

**Por qué en una sola dirección.** Una reserva necesita saber de huéspedes y de habitaciones. Un huésped o una habitación no necesitan saber de reservas. Si dos apps se importaran entre sí habría un *import circular* y no se podría probar una sin la otra. Con una dirección sola, `huespedes` y `habitaciones` se entienden y se prueban aislados.

`oficina` es un agregado del equipo (D-65). Importa de las tres porque suma plata (`numeros.py` lee `Pago` y `Reserva`), crea `Temporada` para las promociones y busca `Huesped`. Ninguna de las otras tres la nombra en su código Python. Lo controla `DireccionDeImportsTest`, en `oficina/tests.py`.

Los templates sí pueden enlazar a cualquier página con `{% url %}`. Un enlace no es un `import`.

Hay una excepción pensada: `config/settings.py` registra context processors de `oficina` y `reservas`. Eso es configuración del proyecto, no una app que importa a otra.

---

## 5. Los modelos y sus relaciones

| Modelo (app) | Qué guarda | Se relaciona con |
|---|---|---|
| `Huesped` (huespedes) | Nombre, documento (único), país, teléfono, mail, alergias, `activo` | Lo apuntan `Reserva` y `Evento` |
| `Habitacion` (habitaciones) | Número (único), camas, capacidad, precio por noche, foto, `activo`, marca `excepcion` | N:M con `Comodidad`; la apuntan `Reserva`, `Pedido`, `FotoHabitacion` |
| `Comodidad` | Nombre e ícono | N:M con `Habitacion` |
| `Temporada` | Un rango de fechas y un ajuste en % | Ninguna (la usa `precios.py`); `Promocion` la crea |
| `FotoHabitacion` | Foto extra de la galería | FK a `Habitacion` con `CASCADE` |
| `Reserva` (reservas) | Fechas, personas, forma de pago, total, estado, plazo, marcas de llegada y salida | FK a `Huesped` y `Habitacion` (`PROTECT`) |
| `Evento` | Qué festejan, fechas y cuántos son. El total y el estado se calculan | FK a `Huesped` (el titular); lo apuntan sus `Reserva` |
| `Acompanante` | Nombre, apellido y documento | FK a `Reserva` |
| `Pago` | Un cobro o una devolución, con medio, monto y comprobante | FK a `Reserva` (`PROTECT`) |
| `Pedido` | Lo que manda el visitante | FK a `Habitacion`; `OneToOne` opcional a `Reserva` |
| `Resena` | Opinión de una estadía terminada | `OneToOne` a `Reserva` |
| `Empleado` (oficina) | Persona del personal, puesto, sueldo inicial | `OneToOne` opcional al usuario de Django |
| `CambioSueldo` | Un aumento desde un día | FK a `Empleado` |
| `CategoriaGasto`, `Gasto` | Para qué fue la plata y cuánta | `Gasto` apunta a la categoría |
| `Actividad` | Asado, caminata, etc. | Ninguna |
| `Promocion` | Un descuento por fechas | `OneToOne` a `Temporada` con `SET_NULL` |
| `PaginaWeb`, `FechaEspecial` | La temática de la portada y las invitaciones por fechas | Ninguna |
| `CierreCaja` | El efectivo contado al final del día | Ninguna |
| `RegistroCambio` | Una línea del historial | Ninguna |

### `on_delete=PROTECT`

`Reserva.huesped` y `Reserva.habitacion` usan `PROTECT`. Django **no deja borrar** un huésped o una habitación que tiene reservas. Para sacarlos de circulación se usa una **baja lógica**: `activo=False` (métodos `dar_de_baja` y `reactivar`). Así el historial queda completo. `FotoHabitacion` usa `CASCADE` porque una foto sin su habitación no sirve para nada.

### `choices`

Son listas de tuplas `(valor guardado, texto para mostrar)`. Por ejemplo, en `Reserva`:

```python
    PENDIENTE = "pendiente"
    CONFIRMADA = "confirmada"
    CANCELADA = "cancelada"
    ESTADOS = [
        (PENDIENTE, "Esperando el pago"),
        (CONFIRMADA, "Confirmada"),
        (CANCELADA, "Cancelada"),
    ]
```

Django rechaza en `full_clean()` cualquier valor que no esté en la lista. El código usa las constantes (`Reserva.CONFIRMADA`), nunca el texto suelto.

### La relación N:M `Habitacion` ↔ `Comodidad`

Una habitación tiene muchas comodidades y una comodidad está en muchas habitaciones. Django crea la tabla intermedia solo: `comodidades = models.ManyToManyField(Comodidad, blank=True, related_name="habitaciones")`. Se usa para **filtrar el catálogo** (`habitaciones/views.py`, función `catalogo`). Hay un filtro por cada comodidad elegida, así que la habitación tiene que tenerlas todas:

```python
    for comodidad in elegidas:
        # Un filtro por cada una: la habitación tiene que tenerlas todas
        habitaciones = habitaciones.filter(comodidades=comodidad)
        filtrando = True
```

### Lo que se guarda y lo que se calcula

`Reserva` guarda solo tres estados: `pendiente`, `confirmada`, `cancelada`. "Venció el plazo", "Próxima", "En curso" y "Finalizada" **se calculan** con la fecha (propiedades `vencida` y `etapa`). Así nunca quedan desactualizados. Lo mismo pasa con `pagado`, `saldo` y `descuento`: se calculan a partir de los pagos y del total.

---

## 6. Dónde se valida cada cosa

Hay cuatro lugares. Cada uno tiene su trabajo.

| Lugar | Qué controla | Ejemplo del proyecto |
|---|---|---|
| **Validador de campo** | Un valor suelto | `validar_documento` (6 a 15 letras o números), `validar_precio_positivo`, `validar_comprobante` |
| **`clean()` del modelo** | Combinaciones de campos de una misma fila | `Reserva.clean()`: egreso posterior al ingreso, hasta 30 noches, sin ingreso en el pasado |
| **Formulario** | Lo que escribe la persona en esa pantalla | `DatosReservaForm.clean`: primera vez o ya vino, transferencia verificada |
| **Servicio** | Reglas que miran otras filas de la base | `validar_disponibilidad`: ¿hay otra reserva que se cruza? |

Un validador de campo se pone en el modelo, por ejemplo en `Huesped.documento`: `validators=[validar_documento]`. Un `clean()` lanza errores por campo:

```python
        if self.ingreso and self.egreso and self.egreso <= self.ingreso:
            errores["egreso"] = "El egreso tiene que ser posterior al ingreso."
        elif (
            self.ingreso and self.egreso
            and (self.egreso - self.ingreso).days > self.ESTADIA_MAXIMA_NOCHES
        ):
            errores["egreso"] = f"La estadía máxima es de {self.ESTADIA_MAXIMA_NOCHES} noches."
```

**Por qué en el modelo y no solo en el formulario.** "El formulario protege a la persona; el modelo protege al sistema". Una reserva también se puede crear desde el admin, desde un servicio, desde `cargar_demo` o desde la consola. Si la regla estuviera solo en un formulario, esos caminos la saltearían. Por eso los servicios llaman a `full_clean()` antes de cada `save()`: `full_clean()` corre los validadores de campo y `clean()`.

Dos detalles útiles:

- El `ModelForm` ya ejecuta `full_clean()` solo al validar (`form.is_valid()`), así que `HuespedForm` no repite nada.
- `BusquedaDisponibilidadForm` valida solo tipos de dato. Las reglas de fechas las aplica `Reserva(ingreso=..., egreso=...).clean()` dentro del servicio, para no tenerlas escritas en dos lugares.

---

## 7. Las 3 reglas de negocio (`reservas/servicios.py`)

El código las etiqueta RN-02, RN-03 y RN-04. En esta guía y en la exposición son **R1, R2 y R3**.

| Nombre | Código | Función |
|---|---|---|
| R1 | RN-02 | `validar_disponibilidad` |
| R2 | RN-03 | `validar_capacidad` |
| R3 | RN-04 | `calcular_total` |

### R1: no se solapan reservas de la misma habitación

Primero, qué reservas "guardan lugar": las confirmadas y las pendientes con el plazo vigente. Dos estadías se cruzan si `ingreso < otro_egreso` **y** `egreso > otro_ingreso`:

```python
    guardan_lugar = Q(estado=Reserva.CONFIRMADA) | Q(
        estado=Reserva.PENDIENTE, vence_en__gt=timezone.now()
    )
    cruzan = Reserva.objects.filter(guardan_lugar, ingreso__lt=egreso, egreso__gt=ingreso)
```

Con `<` y no `<=`, el intervalo es *semiabierto*: se puede entrar el mismo día en que otra persona se va. La reserva cancelada o con el plazo vencido no bloquea.

`validar_disponibilidad` usa esa consulta y lanza el mensaje:

```python
    otra = reservas_que_se_cruzan(ingreso, egreso, excluir).filter(habitacion=habitacion).first()
    if otra:
        raise ValidationError(
            f"La habitación {habitacion.numero} ya está reservada del "
            f"{otra.ingreso:%d/%m/%Y} al {otra.egreso:%d/%m/%Y}. "
            "Probá con otras fechas o con otra habitación."
        )
```

También rechaza si la habitación sigue en mantenimiento cuando llegaría el huésped (`_en_mantenimiento_en`). El parámetro `excluir` sirve para que al mover una reserva no choque con sí misma.

### R2: no entran más personas que la capacidad

```python
    if personas > habitacion.capacidad:
        raise ValidationError(
            f"La habitación {habitacion.numero} es para {habitacion.capacidad} "
            f"{'persona' if habitacion.capacidad == 1 else 'personas'}: "
            f"no puede alojar a {personas}."
        )
```

`capacidad` es distinta de `camas`: una cama matrimonial es 1 cama y 2 personas. `Habitacion.clean()` exige que la capacidad esté entre las camas y el doble de las camas, y el máximo es 6 (`PLAZAS_MAXIMAS`).

### R3: el total lo calcula el sistema

```python
def calcular_total(reserva):
    """RN-04: el total es la suma de las noches, con el precio de cada día."""
    return cotizar(reserva.habitacion, reserva.ingreso, reserva.egreso)["total"]
```

`cotizar` suma noche por noche. El detalle está en la sección 9. El total **no viene del formulario**: lo calcula `crear_reserva` y queda guardado, con `editable=False`.

### Por qué las reglas viven en `servicios.py`

Si estuvieran en la vista, el admin o `cargar_demo` podrían saltearlas. Con funciones aparte se prueban sin navegador y se reutilizan. La vista solo llama y, si hay `ValidationError`, muestra el mensaje con `mostrar_errores`.

### `transaction.atomic` y `select_for_update`, en palabras simples

- **`@transaction.atomic`** es "todo o nada". Si algo falla a mitad de camino, la base vuelve a como estaba. No queda una reserva sin su pago, ni un huésped nuevo sin reserva.
- **`select_for_update()`** es "me quedo con esta fila hasta terminar". `crear_reserva` bloquea la habitación y `_releer` vuelve a leer la reserva ya bloqueada. Si dos recepcionistas reservan la misma habitación a la vez, el segundo espera al primero y recién entonces mira si hay lugar.
- En SQLite hay un detalle más: en `config/settings.py` la base tiene `"transaction_mode": "IMMEDIATE"`. La transacción toma la base al empezar y no al primer guardado.
- Por eso los servicios guardan con `save()` y no con `update()`: `update()` no corre `clean()` ni dispara las señales del historial. La única excepción es `dar_de_baja_a_quienes_no_pagaron`: lo hace el sistema, y con `save()` quedaría a nombre de quien abrió la página.

---

## 8. La vida de una reserva

```
 Visitante                  Personal
 ─────────                  ────────
 manda un PEDIDO
 (no ocupa lugar)  ──────►  aceptar_pedido
                            │  elige habitación y plazo (2 o 24 horas)
                            ▼
                      PENDIENTE  ("Esperando el pago", guarda el lugar hasta vence_en)
                       │      │
        plazo vencido  │      │ registrar_pago (con la plata verificada)
        sin pago       ▼      ▼
              "Venció el   CONFIRMADA ──► registrar_llegada ──► registrar_salida
               plazo"          │                (En curso)         (Finalizada)
              (recuperar o     │
               liberar)        └──► cancelar_reserva ──► CANCELADA (queda en el historial)
```

Paso por paso:

1. **Pedido.** El visitante usa `reservas:crear_pedido`. El servicio `crear_pedido` valida igual que una reserva (capacidad, lugar, fechas), pone un límite de 2 pedidos sin responder por teléfono y guarda un `Pedido`. **No toca `Reserva`.** El visitante ve su estado con un código secreto (`reservas:estado_pedido`).
2. **Aceptar.** El personal abre el pedido (`responder_pedido`), elige la habitación entre las libres y el plazo. `aceptar_pedido` crea la reserva con `crear_reserva(..., horas=horas)`. La reserva nace `PENDIENTE` con `vence_en` y **guarda el lugar** ese tiempo.
3. **Rechazar.** `rechazar_pedido` deja el pedido como "Sin lugar".
4. **Pago verificado.** `registrar_pago` guarda el `Pago` y, si la reserva estaba pendiente, la pasa a `CONFIRMADA` y borra el plazo. Con transferencia hay que tildar "Revisé que la plata entró en la cuenta".
5. **Plazo vencido.** Si pasa `vence_en` sin pago, la reserva deja de guardar lugar sola (la propiedad `guarda_lugar` es falsa) y aparece como "Venció el plazo". `recuperar_reserva` da un plazo nuevo si el lugar sigue libre. Si el pago llega tarde, `registrar_pago` primero controla que nadie más haya tomado la habitación. Además, si era la única reserva de esa persona, **queda de baja** (`dar_de_baja_a_quienes_no_pagaron`, que se llama al abrir "Hoy" y "Reservas"). Si recupera la reserva, paga o vuelve a reservar, se reactiva sola.
6. **Llegada y salida.** `registrar_llegada` exige que esté confirmada, que hoy sea un día de la estadía y que estén cargados el documento y el país del huésped. `registrar_salida` la cierra. Si el huésped se va antes, el egreso se acorta y las noches quedan libres, pero **el total no cambia**.
7. **Cancelar.** `cancelar_reserva` es un cambio de estado, no un borrado. Solo se puede si no llegó nadie y no terminó (`puede_cancelarse`). Los pagos quedan: si hay que devolver plata, se registra aparte con `registrar_devolucion`.
8. **Opinión.** Cuando la estadía terminó, se puede mandar un enlace firmado (`enlace_para_opinar`, con `signing.dumps`). La opinión nace "Sin revisar" y el Dueño la publica u oculta.

### El cliente nunca confirma

Hay tres cosas del código que lo garantizan:

- `Pedido` es **otro modelo**, no un estado de `Reserva`. No hay forma de que un pedido ocupe lugar por error.
- Las vistas públicas (`crear_pedido`, `estado_pedido`, `opinar`) nunca crean ni cambian `Reserva` ni `Pago`.
- `PedidoNoOcupaLugarTest` y `ConfirmarSoloConPagoTest` (en `reservas/tests.py`) lo prueban.

Una reserva solo se confirma por dos caminos (igual para un evento), los dos del personal: cargarla ya pagada en "Nueva reserva", o registrar un pago sobre una pendiente.

---

## 8 bis. Eventos y nombres de los huéspedes

### Un evento, paso a paso (`reservas/eventos.py`)

Un evento es mucha gente, varias habitaciones y **una sola persona a cargo**. La idea para explicarlo: *un evento no tiene reglas propias; es un grupo de reservas comunes con un nombre*.

1. **Cuántos son** (`EventoForm`): qué festejan, fechas y personas.
2. **Qué habitaciones.** `opciones_para_evento` le pide a `servicios.combinaciones_de_habitaciones` las combinaciones libres más baratas y muestra hasta 5, de menor a mayor precio. Descarta las que tienen una habitación de más. Siempre incluye la que usa menos habitaciones, porque a veces conviene estar juntos. Si no entran, la pantalla dice cuántos lugares quedan y qué otras fechas sirven.
3. **Titular y pago.** Es el mismo formulario de "Nueva reserva". `crear_evento` vuelve a controlar la opción (`armar_opcion`) y llama a `crear_reserva` una vez por habitación, con `@transaction.atomic`: si una ya se ocupó, no se guarda ninguna.

```python
    for fila in opcion["filas"]:
        servicios.crear_reserva(
            evento.titular, fila["habitacion"], ingreso, egreso, fila["personas"],
            forma_pago=datos["forma_pago"], horas=None if ya_pago else int(datos["pago"]), evento=evento,
        )
```

**La plata** se reparte en proporción a lo que falta de cada habitación (`registrar_pago`). Por eso una sola seña confirma todas. Cancelar, recuperar, llegada y salida recorren las habitaciones y usan las funciones de siempre.

### Pegar la respuesta de WhatsApp (`huespedes/mensajes.py`)

El botón "Pedirle los datos" abre WhatsApp con una lista para completar. La persona contesta, en recepción se copia el mensaje, se pega y se toca "Completar los datos".

`leer_respuesta` mira renglón por renglón:

| Si el renglón es… | Hace… |
|---|---|
| `DNI: 30.123.456` | Guarda el documento del titular, sin puntos |
| `1) luis paz 32111222`, debajo de "Acompañantes" | Suma a Luis Paz con su documento |
| `Pedro` | No adivina el apellido: lo devuelve en `sin_leer` y la pantalla lo avisa |

Al cargar la reserva solo **llena el formulario**: se revisa y se guarda con el botón de siempre. En la ficha, `cargar_respuesta` completa al titular sin pisar lo que ya estaba y ubica a los demás en las habitaciones. Pegar dos veces la misma lista no repite a nadie.

---

## 9. El precio

Hay **un solo precio** y se paga con **efectivo o transferencia**. Las formas de pago son solo esas dos (`Reserva.FORMAS_DE_PAGO`). No hay precio de contado, ni descuento por forma de pago, ni tarjeta.

### Noches × precio de la noche

`habitaciones/precios.py` calcula el precio de un día:

```python
    temporada = temporada_del_dia(temporadas, dia)
    ajuste = temporada.ajuste if temporada else 0
    return redondear(habitacion.precio_noche * (100 + ajuste) / 100)
```

`cotizar` (en `reservas/servicios.py`) suma esa cifra por cada noche, de `ingreso` hasta el día anterior a `egreso`:

```python
    for numero in range(max(noches, 0)):
        dia = ingreso + timedelta(days=numero)
        precio = precio_de_la_noche(habitacion, dia, temporadas)
        detalle.append({"dia": dia, "precio": precio, "temporada": temporada_del_dia(temporadas, dia)})
        total += precio
```

Si no hay ninguna temporada, cada noche sale al `precio_noche` de la habitación. Cada noche se redondea a pesos enteros (`redondear`, mitad hacia arriba). El `DecimalField` evita los errores de `float`.

### Temporada

`Temporada` es un rango de fechas con un ajuste en porcentaje (de -50 a +200). Positivo sube el precio y negativo lo baja. Si dos temporadas coinciden un día, rige **la de menos días**; si empatan, la más nueva (`temporada_del_dia`). Se cargan en `/precios/`.

Cuando se crea una reserva, `total_lista` y `total` quedan **congelados**. Cambiar los precios después no toca las reservas ya hechas. `mover_reserva` sí recalcula, con los precios de ese momento.

### Promociones de oficina

Una `Promocion` (solo Dueño) **no tiene su propio cálculo de precio**. Al crearla, `oficina.servicios.crear_promocion` crea una `Temporada` con el precio más barato. De ahí salen todos los precios, así que el descuento vale solo, en la página y en recepción:

```python
    ajuste = math.floor((100 + ajustes.pop()) * (100 - promocion.descuento) / 100 - 100)
    temporada = Temporada(
        nombre=f"Promo: {promocion.nombre}", desde=promocion.desde, hasta=promocion.hasta, ajuste=ajuste,
    )
```

Se parte del ajuste que ya rige esas noches (si la temporada alta suma 25 % y la promoción descuenta 10 %, queda `+12 %`). Si en esas fechas hay noches con ajustes distintos, se rechaza y hay que hacer una promoción por parte. `quitar_promocion` borra la temporada. El descuento de la promoción va entre 5 % y 40 %.

### Descuento del Dueño

Es distinto de la promoción: es un monto en pesos sobre **una reserva**. Lo hace solo quien tiene el permiso `reservas.hacer_descuento` (el Dueño). `servicios.hacer_descuento` valida:

```python
    if monto is None or monto < 0:
        raise ValidationError("El descuento no puede ser menor que 0.")
    if monto >= reserva.total_lista:
        raise ValidationError(f"El total es {en_pesos(reserva.total_lista)}: el descuento tiene que ser menor.")
    if reserva.total_lista - monto < reserva.pagado:
```

y después deja `reserva.total = reserva.total_lista - monto`. Por eso hay dos campos: `total_lista` (la suma de las noches) y `total` (lo que paga). La propiedad `descuento` es la diferencia. Con monto 0 se saca el descuento. Si ya pagó más que el nuevo total, hay que devolver plata primero. Si la reserva se mueve, el descuento se mantiene (`mover_reserva`).

---

## 10. Pagos y comprobantes

- Un `Pago` es un **cobro** o una **devolución** (`Pago.COBRO` y `Pago.DEVOLUCION`), con medio (efectivo o transferencia), monto y fecha.
- El saldo no se guarda: `Reserva.pagado` suma los cobros y resta las devoluciones, y `saldo` es `total - pagado` (nunca menor que 0).
- `registrar_pago` no deja cobrar más que el saldo, ni en una reserva cancelada. Una reserva pendiente **no puede tener pagos** (`Pago.clean`): el primero la confirma, y si pagó con otro medio que el que dijo, queda el medio real.
- La pantalla `reservas/<pk>/pago/` (`views.registrar_pago`) junta tres formularios: cobrar (`PagoForm`), devolver (`DevolucionForm`) y, solo para el Dueño, descontar (`DescuentoForm`). El último se muestra únicamente si `request.user.has_perm("reservas.hacer_descuento")`, y su vista (`hacer_descuento`) además lleva `@permission_required`.
- **Comprobantes privados.** `Pago.comprobante` usa `AlmacenamientoPrivado` (`config/almacenamiento.py`), que guarda en `privado/`, fuera de `media/`. Ninguna URL publica esa carpeta (`url()` lanza un error a propósito). El archivo recibe un nombre al azar (`ruta_comprobante`) y `validar_comprobante` mira el **contenido** real (JPG, PNG, WEBP o PDF, hasta 5 MB).
- Para verlo, `views.ver_comprobante` exige login y el permiso `reservas.view_pago`, y lo entrega con `FileResponse`:

```python
    tipo = mimetypes.guess_type(pago.comprobante.name)[0] or "application/octet-stream"
    respuesta = FileResponse(archivo, content_type=tipo)
    respuesta["X-Content-Type-Options"] = "nosniff"
    respuesta["Cache-Control"] = "private"
    respuesta["Content-Disposition"] = "inline"
    return respuesta
```

---

## 11. El estado de las habitaciones

Las cuatro situaciones del panel "Hoy" son: **Disponible**, **Ocupada**, **En limpieza** y **No disponible**. **Casi no se guardan: se calculan.** Lo único que Recepción toca a mano es una marca en `Habitacion.excepcion`: "Para limpiar" (`SUCIA`) o "En mantenimiento" (`MANTENIMIENTO`, con `excepcion_hasta`).

`estado_de_habitaciones` (en `reservas/servicios.py`) lee las habitaciones activas y las reservas de hoy en **2 consultas** y le pregunta a `_estado_de` por cada una. Orden de precedencia:

1. **No disponible**: tiene la marca de mantenimiento y su último día no pasó (`en_mantenimiento` vence sola).
2. **Ocupada**: una reserva confirmada va desde `HORA_INGRESO` (14) del día de ingreso hasta `HORA_EGRESO` (10) del de egreso. Si el huésped llegó antes, ya cuenta; si ya se registró su salida, no.
3. **En limpieza**: se fue hoy y todavía no son las 14, está marcada "para limpiar", o la estadía de hoy empieza pero la habitación sigue sucia.
4. **Disponible**: todo lo demás. Si alguien llega hoy o hay una reserva pendiente que la guarda, el detalle lo dice.

Los horarios están en `config/settings.py` (`HORA_INGRESO`, `HORA_EGRESO`). Las marcas de llegada y salida (`Reserva.llegada` y `salida`) solo **adelantan** lo que ya se calculaba por hora.

**Confirmación antes de cambiar.** `views.marcar_habitacion` tiene dos pasos. La primera vez que se envía `MarcaForm`, como falta `confirmado` en el `POST`, no guarda nada: muestra `confirmar_marca.html` con lo que va a pasar. Ahí entra `servicios.aviso_al_marcar`:

- Devuelve `{"ocupada": True, "reserva": ...}` si se supone que hay alguien adentro (llegó y no se registró la salida, o está en fecha).
- Devuelve `{"ocupada": False, ...}` si es alguien que llega hoy.
- Devuelve `None` si no hay nada que avisar.

Recién con el segundo envío (`confirmado`) se llama a `habitacion.marcar_sucia()`, `servicios.marcar_mantenimiento(...)` o `habitacion.quitar_excepcion()`. Para mantenimiento, `reservas_durante_mantenimiento` lista las reservas que quedan en esas noches: el sistema **no las cancela**, solo avisa.

Cuando alguien se va después de las 14, `registrar_salida` marca la habitación como sucia.

---

## 12. Templates

### Estructura

- **`templates/base.html`** es el esqueleto. Tiene `{% block titulo %}`, `{% block contenido %}` y `{% block extra_head %}`. Carga Bootstrap 5.3.3 y Bootstrap Icons por CDN, las letras de Google Fonts y `static/css/checkpoint.css`. Incluye `_mensajes.html` para los avisos.
- Cada pantalla empieza con `{% extends "base.html" %}` y rellena los bloques.
- **Lo que se repite se comparte.** `formulario.html` es el formulario de altas y ediciones de todas las apps (recibe `titulo`, `form`, `texto_boton`, `url_volver`). `confirmar_accion.html` es el "¿Seguro?" de todas las bajas.
- **Los includes empiezan con `_`**: `_navbar.html`, `_menu_personal.html`, `_footer.html`, `_campo_formulario.html`, `_paginacion.html`, `_estado_vacio.html`, `_solapas.html`.
- Las plantillas de cada app están en `templates/<app>/`. `settings.TEMPLATES` tiene `DIRS = [BASE_DIR / "templates"]`.

El menú cambia según quién mira. Dentro de `base.html`:

```django
  {% if user.is_authenticated %}{% include "_menu_personal.html" %}{% else %}{% include "_navbar.html" %}{% endif %}
```

### Context processors

Una función que recibe el `request` y devuelve un diccionario que se suma al contexto de **todos** los templates. Están registrados en `settings.TEMPLATES`:

| Función | Qué agrega |
|---|---|
| `config.context_processors.contacto` | Mail, WhatsApp, dirección, horarios y datos para transferir |
| `oficina.context_processors.empleado_actual` | El empleado del usuario con sesión, para mostrar nombre y puesto en el menú |
| `oficina.context_processors.actividades` | Las funciones `proximas_actividades`, `promociones_vigentes`, `portada_de_hoy` y `fechas_especiales` (sin ejecutarlas: la consulta solo se hace si el template las usa) |
| `reservas.context_processors.pedidos_nuevos` | Cantidad de pedidos y opiniones sin responder, solo con login |

### Sin JavaScript propio

El único JavaScript es el bundle de Bootstrap (para que abran los menús). El resto se logra con HTML y CSS:

- **`:has()`** muestra u oculta partes de un formulario según lo elegido. Por ejemplo, "primera vez" muestra nombre y WhatsApp, y "ya vino" muestra el buscador (`form:has(input[name="primera_vez"][value="no"]:checked) ...` en `checkpoint.css`).
- **`<details>`** hace los bloques que se abren y cierran, como "hacer un descuento" en `plata.html`.
- **`<datalist>`** da el autocompletado al buscar un huésped en `nueva_reserva.html`: el navegador filtra la lista mientras se escribe.
- `<meta http-equiv="refresh" content="120">` recarga el panel "Hoy" cada 2 minutos.
- Los gráficos de Números son HTML y CSS.

### Hojas para imprimir

Hay cuatro, todas con login y solo `GET`:

| Hoja | Dirección | Vista |
|---|---|---|
| Hoja del día (llegadas, salidas, quién duerme, limpieza, desayunos) | `/hoy/imprimir/` | `reservas.views.hoja_del_dia` |
| Ficha para firmar de una reserva | `/reservas/<pk>/imprimir/` | `reservas.views.ficha_para_firmar` |
| Lista de un evento: quién duerme en cada habitación | `/eventos/<pk>/imprimir/` | `reservas.views.lista_del_evento` |
| Lista para anotarse en una actividad | `/actividades/<pk>/lista/` | `oficina.views.lista_para_anotarse` |

No hay un PDF: son páginas normales y `@media print` en `checkpoint.css` oculta el menú y los botones y pasa todo a blanco y negro. `_como_imprimir.html` le explica a la persona que use Ctrl + P.

### Estilo

Las variables de color, letra y tamaño están al principio de `static/css/checkpoint.css` (`--cp-*`). Con la sesión iniciada, `<html>` lleva `data-bs-theme="dark"` y `<body>` la clase `es-personal`: **la zona del personal es oscura azul** y la pública, clara. Es solo un cambio de colores; las pantallas son las mismas. Los estados se muestran siempre con color **y** palabra, no solo color.

La pantalla **Números** del Dueño se está ajustando para verse más sobria. Cuando esté cerrada, esa parte de la guía no cambia: lo que se aprende de `oficina/numeros.py` y de `numeros.html` sigue valiendo.

---

## 13. Login, grupos y permisos

- **Login y logout.** `config/urls.py` hace `include("django.contrib.auth.urls")` bajo `accounts/`. La pantalla es `templates/registration/login.html`. Salir es **por POST** (un formulario con botón en `_menu_personal.html`). En `settings.py`: `LOGIN_URL = "login"`, `LOGIN_REDIRECT_URL = "reservas:panel"` y `LOGOUT_REDIRECT_URL = "reservas:portada"`.
- **Qué es público.** La portada, el catálogo, la búsqueda, el pedido (con su código secreto), las opiniones, `opinar` (con enlace firmado) y las actividades. Todo lo demás lleva `@login_required`.
- **Grupos.** `oficina/permisos.py`, función `crear_grupos` (se conecta a `post_migrate` en `OficinaConfig.ready`). Crea:

| Grupo | Permisos |
|---|---|
| `Dueño` | `oficina.ver_oficina`, `reservas.view_pago`, `reservas.change_resena`, `reservas.hacer_descuento` |
| `Recepción` | `reservas.view_pago` |

- **Quién entra al sistema.** `oficina.servicios.sincronizar_acceso` deja al usuario de un `Empleado` en el grupo que corresponde a su puesto. Solo **Dueño** y **Recepción** entran; Limpieza, Mantenimiento y Desayuno no tienen acceso. Si el empleado se da de baja, su usuario se desactiva.
- **Cómo se controla.** Para lo del Dueño se usa el decorador `solo_duenio`:

```python
    @login_required
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if not request.user.has_perm(PERMISO):
            raise PermissionDenied
        return vista(request, *args, **kwargs)
```

- **Qué da 403.** Un anónimo que va a una pantalla del personal es mandado al login (302). Una persona con sesión pero sin permiso recibe **403** (`templates/403.html`). Pasa con Recepción en `/numeros/`, `/personal/`, `/gastos/`, `/historial/`, `/promociones/`, en la revisión de opiniones (`@permission_required("reservas.change_resena", raise_exception=True)`) y al hacer un descuento (`reservas.hacer_descuento`).
- **Ocultar un enlace no alcanza.** El menú esconde lo que no corresponde con `{% if perms.oficina.ver_oficina %}`, pero el control real está en la vista.
- **Comprobantes.** Los ven los dos grupos (`reservas.view_pago`); ver más arriba, sección 10.
- `huespedes.views.destino_seguro` evita redirecciones abiertas: acepta `?next=` solo si apunta al mismo sitio (`url_has_allowed_host_and_scheme`).

---

## 14. Oficina

`oficina` es la app del Dueño. Casi todo es `@solo_duenio`; las actividades, Mi página y la caja son para cualquier persona del personal (solo `@login_required`).

### Números (`oficina/numeros.py`)

Este módulo **solo lee** la base. Calcula cuánto entró, cuánto salió y cuánto quedó en un período.

- **Ingresos**: los `Pago` del rango (por fecha de pago), cobros menos devoluciones, repartidos entre efectivo y transferencia (`_armar_ingresos`).
- **Gastos**: los `Gasto` no anulados, por categoría, más los sueldos.
- **Sueldos**: no se cargan. `sueldo_devengado` los calcula **por día trabajado, hasta hoy**, con el sueldo vigente cada día (sueldo × días trabajados ÷ días del mes). Así un mes recién empezado no da pérdida y un aumento no cambia los meses anteriores.
- **Neto** = ingresos − gastos. Los gráficos se agrupan por semana (hasta 31 días) o por mes (`_cortes`).
- La vista `numeros` usa `RangoForm` (desde y hasta, con atajos "Este mes", "Mes pasado" y "Este año").

### Empleados, sueldos y gastos

- `Empleado` tiene el sueldo con el que entró. Los aumentos son filas de `CambioSueldo` desde un día, y `Empleado.sueldo_en(dia)` busca el vigente.
- Dar de baja es lógico (`activo=False` y `fecha_egreso`). Nadie puede darse de baja a sí mismo. `reactivar` no le paga el tiempo que no estuvo.
- `Gasto` no se borra: se **anula** (`anulado=True`), queda tachado y no suma. No se puede crear una categoría llamada "Sueldos", porque esos se calculan solos.

### Historial con señales y middleware (`oficina/historial.py`)

Responde "quién hizo qué y cuándo" con tres piezas:

1. **Middleware.** `RecordarUsuarioMiddleware` envuelve cada pedido web con `actuando_como(request.user)`, que guarda el usuario en una `ContextVar` (una variable que vale solo durante ese pedido).
2. **Señales.** Django avisa cuando se guarda (`post_save`) o se borra (`post_delete`) algo. `conectar()` engancha `al_guardar` y `al_eliminar` a cada modelo de la lista `MODELOS`.
3. **`anotar`.** Escribe un `RegistroCambio` con el nombre del empleado, la acción (Cargó, Cambió, Eliminó) y el objeto. Si no hay nadie del personal con sesión, no hace nada: lo que hacen los visitantes no se anota.

```python
def al_guardar(sender, instance, created, raw=False, **kwargs):
    """Señal post_save. `raw` es una carga de datos de Django, no alguien trabajando."""
    if not raw:
        anotar(RegistroCambio.ALTA if created else RegistroCambio.CAMBIO, instance)
```

`OficinaConfig.ready` llama a `historial.conectar()`. Por eso en estos modelos hay que guardar con `save()` y no con `.update()`, que no dispara señales. Para anotar otro modelo alcanza con agregarlo a `MODELOS`.

### Actividades

`Actividad` es lo que el hostel organiza (asado, caminata). Tiene `dia`, `hora`, `lugar` y `precio`. **Precio 0 significa "incluida en la estadía"**; si no, tiene precio por persona. Puede ser de un solo día o `semanal`, y `proxima()` calcula la próxima fecha. `servicios.proximas_actividades` las ordena. No se borran: `cambiar_actividad` las oculta (`activa=False`). La lista pública es `/actividades/`, la del personal `/actividades/administrar/`, y cada una tiene una hoja para imprimir.

### Mi página (`PaginaWeb`, `FechaEspecial`)

`/mi-pagina/` deja elegir una de las 7 temáticas de `oficina/tematicas.py`, hasta qué día se ve y, si se quiere, otro título y otro texto. `PaginaWeb` tiene una sola fila (su `save()` pone siempre `pk = 1`). `para_mostrar()` decide qué se ve hoy: si el último día ya pasó, devuelve la de siempre, sin que nadie tenga que acordarse. Las **fechas especiales** son invitaciones con un botón que abre el buscador con esos días. No cambian precios: para eso están las promociones.

### Caja (`CierreCaja`)

`caja_abierta` suma el **efectivo** cobrado menos el devuelto desde el último cierre. La persona cuenta y escribe el total. Si no coincide, `CierreCaja.clean()` pide una aclaración. Si mientras contaba entró otro pago, `cerrar_caja` no cierra y avisa, porque la cuenta ya no vale.

### Promociones y "días con poca gente"

- `servicios.dias_flojos` mira los próximos 30 días y busca tramos de 2 a 7 noches con menos del 40 % de ocupación (`OCUPACION_FLOJA`), con el mismo precio y sin promoción. `/promociones/` los muestra y ofrece crear una promoción con las fechas ya puestas.
- Al crear la promoción (sección 9) se pasa a `enviar_promocion`.
- **El sistema no manda nada solo.** Esa pantalla prepara el mensaje y deja **links**: uno por huésped a WhatsApp (`https://wa.me/<teléfono>?text=...`) y, por mail, un `mailto:` con las direcciones en copia oculta (`bcc`), en tandas de 30 (`MAILS_POR_TANDA`). La persona toca el link y manda el mensaje desde su propio WhatsApp o programa de mail. `a_quienes_ofrecer` deja afuera a quien ya reservó esas fechas y a los dados de baja.
- Lo mismo vale para el **recordatorio** del panel "Hoy": a quien llega mañana y tiene teléfono se le arma un link de WhatsApp con `_mensaje_recordatorio.txt`.

---

## 15. `cargar_demo`, admin y tests

### `cargar_demo`

`python manage.py cargar_demo` (`oficina/management/commands/cargar_demo.py`, clase `Command(BaseCommand)`). Carga comodidades, 22 habitaciones con 68 plazas y fotos, huéspedes, reservas con pagos y fechas relativas a hoy, pedidos sin responder, temporadas, personal, gastos, actividades, una promoción, opiniones, un evento de 26 personas, fechas especiales y un cierre de caja.

- **Idempotente**: se puede repetir sin duplicar (busca antes de crear). Hay un test (`test_cargar_demo_dos_veces_no_duplica`).
- Todo pasa por `full_clean()` y por los servicios (`servicios.crear_reserva`), así que la demo cumple las mismas reglas que el sistema.
- Los usuarios `duenio` y `recepcion` solo se crean si `DJANGO_DEBUG=True` y hay `DEMO_CLAVE` en el `.env`. La clave nunca se muestra.

### Admin

Cada app registra sus modelos con `@admin.register`, `list_display`, `list_filter`, `search_fields`, acciones (dar de baja, reactivar, cancelar) y `TabularInline` (pagos dentro de la reserva). `HuespedAdmin` no permite borrar: `has_delete_permission` devuelve `False`. Pagos, pedidos y opiniones se cargan desde las pantallas, donde corren las reglas.

### Tests

`tests.py` por app, con `django.test.TestCase`. Se corre sobre una **base temporal**: no toca los datos.

| App | Tests |
|---|---|
| `huespedes` | 66 |
| `habitaciones` | 88 |
| `reservas` | 391 |
| `oficina` | 162 |
| **Total** | **707** |

Cómo correrlos:

```
python manage.py test
python manage.py test reservas
python manage.py test reservas.tests.CapacidadTest
```

Los nombres son frases en castellano (`test_personas_mayor_a_camas_lanza_error`). Para cada regla hay un caso válido y uno inválido. Un ejemplo de R2, en `CapacidadTest`:

```python
    def test_personas_igual_a_camas_es_valido(self):
        servicios.validar_capacidad(self.habitacion, 4)
```

```python
    def test_personas_mayor_a_camas_lanza_error(self):
        with self.assertRaises(ValidationError) as ctx:
            servicios.validar_capacidad(self.habitacion, 6)
        mensaje = " ".join(ctx.exception.messages)
```

El válido no debe lanzar nada. El inválido usa `assertRaises(ValidationError)` y además mira el mensaje. Cada clase arma sus datos en `setUp` con funciones auxiliares (`crear_huesped`, `crear_habitacion`, `crear_reserva_directa`).

| Qué se prueba | Clases |
|---|---|
| R1, sin cruces | `DisponibilidadTest`, `DisponibilidadFase2Test` |
| R2, capacidad | `CapacidadTest` |
| R3, total | `TotalTest`, `CotizacionTest`, `PreciosTest` |
| Descuento del Dueño | `DescuentoTest`, `DescuentoVistaTest` |
| El cliente no confirma | `PedidoNoOcupaLugarTest`, `ConfirmarSoloConPagoTest` |
| Aviso al cambiar el estado de una habitación | `AvisoAlMarcarTest`, `MarcarHabitacionVistaTest` |
| Hojas para imprimir | `HojaDelDiaTest` |
| "¿Es la primera vez?" y búsqueda | `HuespedConocidoTest`, `BuscarHuespedTest` |
| Promociones | `PromocionTest`, `PromocionVistasTest`, `DiasFlojosTest` |
| Eventos | `OpcionesParaEventoTest`, `CrearEventoTest`, `PlataDelEventoTest`, `CircuitoDelEventoTest` |
| Respuesta de WhatsApp y nombres | `LeerRespuestaTest`, `CargarRespuestaTest`, `AcompananteTest` |
| Baja automática | `BajaAutomaticaTest` |
| Mi página y caja | `MiPaginaTest`, `FechaEspecialTest`, `CajaTest` |
| Permisos | `PermisosDeOficinaTest`, `PantallasDeRecepcionTest`, `AutenticacionTest` |
| Dirección de los imports | `DireccionDeImportsTest` |
| Cuentas contra un cálculo a mano | `SueldosTest`, `IngresosTest`, `GastosYResumenTest` |

---

## 16. Cómo agregar algo nuevo

### Receta: agregar un campo a `Huesped`

Ejemplo: guardar una observación del huésped (`observaciones`).

1. **Modelo.** En `huespedes/models.py`, dentro de `Huesped`:
   ```python
   observaciones = models.CharField("observaciones", max_length=100, blank=True)
   ```
   Si necesita una regla (por ejemplo, sin espacios sobrantes), va en `Huesped.clean()` o en un validador de `huespedes/validaciones.py`.
2. **Migración.** `python manage.py makemigrations huespedes` y después `python manage.py migrate`. Revisá que el archivo nuevo aparezca en `huespedes/migrations/`.
3. **Formulario.** En `huespedes/forms.py`, sumá `"observaciones"` a `Meta.fields` de `HuespedForm` y su widget con `form-control`.
4. **Template.** Mostralo en `templates/huespedes/detalle_huesped.html`. El formulario de alta y edición ya lo dibuja solo (`formulario.html` recorre `form.visible_fields`).
5. **Admin.** En `huespedes/admin.py`, agregalo a `list_display` o `search_fields` si hace falta.
6. **Tests.** En `huespedes/tests.py`, un caso válido y uno inválido (si tiene regla), y mirá que sigan en verde los de reservas.
7. **Demo.** Si querés que `cargar_demo` lo cargue, sumalo a la lista `HUESPEDES` y a la creación (hoy son 8 valores por fila).
8. **Historial.** No hace falta nada: `Huesped` ya está en `MODELOS`.

Orden general para cualquier cambio: **modelo → migración → formulario → vista → template → admin → test**.

### Agregar una pantalla

Una función en `views.py`, un `path(...)` con `name=` en el `urls.py` de la app, un template que haga `extends "base.html"`, `@login_required` (o `@solo_duenio`), y los enlaces con `{% url 'app:nombre' %}`. Si hay una regla de negocio, va en `servicios.py` y la vista solo la llama.

---

## 17. Si quiero cambiar X, toco Y

| Quiero... | Toco |
|---|---|
| Cambiar la hora de ingreso o de egreso | `HORA_INGRESO` y `HORA_EGRESO` en `config/settings.py` |
| Cambiar los plazos de 2 y 24 horas | `HORAS_DE_PLAZO` en `reservas/servicios.py` (las opciones salen de ahí en `reservas/forms.py`) |
| Cambiar el máximo de noches o la anticipación | `ESTADIA_MAXIMA_NOCHES` y `ANTICIPACION_MAXIMA_DIAS` en `Reserva` |
| Cambiar el máximo de personas por habitación | `PLAZAS_MAXIMAS` en `habitaciones/models.py`, y una migración |
| Cambiar cuántos pedidos sin responder admite un teléfono | `MAX_PEDIDOS_POR_TELEFONO` en `reservas/servicios.py` |
| Cambiar cuándo un día se considera "flojo" | `OCUPACION_FLOJA` en `oficina/servicios.py` |
| Cambiar el rango de una promoción | `MinValueValidator` y `MaxValueValidator` de `Promocion.descuento` |
| Cambiar cómo se calcula el total | `cotizar` (`reservas/servicios.py`) y `precio_de_la_noche` (`habitaciones/precios.py`) |
| Cambiar las formas de pago | `Reserva.FORMAS_DE_PAGO` y una migración (como `0006_dos_formas_de_pago`) |
| Cambiar quién puede hacer descuentos | El permiso `reservas.hacer_descuento` en `crear_grupos` (`oficina/permisos.py`) |
| Dejar una pantalla solo para el Dueño | `@solo_duenio` sobre la vista |
| Anotar otro modelo en el historial | La lista `MODELOS` de `oficina/historial.py` |
| Cambiar una temática de la portada | `TEMATICAS` en `oficina/tematicas.py` |
| Cambiar el mensaje que pide los datos por WhatsApp | `templates/reservas/_mensaje_pedir_datos.txt` |
| Que se entienda otra palabra en la respuesta ("cédula:") | `CAMPOS` en `huespedes/mensajes.py` |
| Cambiar colores y letras | Las variables `--cp-*` al principio de `static/css/checkpoint.css` |
| Cambiar el mensaje de WhatsApp de "llega mañana" | `templates/reservas/_mensaje_recordatorio.txt` |
| Cambiar el mail, el WhatsApp o los datos para transferir | `.env` (`CONTACTO_EMAIL`, `CONTACTO_WHATSAPP`, `PAGO_ALIAS`, `PAGO_TITULAR`) |
| Cambiar un modelo | `makemigrations` y `migrate` |

---

## 18. Glosario y preguntas de la defensa

### Glosario corto

| Término | Qué es |
|---|---|
| **FBV** | *Function-Based View*: una vista escrita como función. Es lo que usa el proyecto, igual que la cátedra |
| **ORM** | La capa que permite hablar con la base con Python (`Reserva.objects.filter(...)`) en vez de SQL |
| **ModelForm** | Un formulario que se arma desde un modelo (`HuespedForm`) |
| **Migración** | Un archivo que describe un cambio en las tablas |
| **`full_clean()`** | Corre los validadores de campo y `clean()` del modelo. El `save()` no lo llama solo |
| **`PROTECT`** | Impide borrar algo que tiene filas que lo apuntan |
| **Baja lógica** | Marcar `activo=False` en vez de borrar |
| **PRG** | Post, Redirect, Get: después de guardar se redirige |
| **Context processor** | Función que suma datos al contexto de todos los templates |
| **Señal** | Aviso que manda Django cuando pasa algo (por ejemplo, `post_save`) |
| **Middleware** | Código que envuelve cada pedido web, antes y después de la vista |
| **Servicio** | Función de `servicios.py` que aplica una regla de negocio |
| **Transacción** | Un grupo de operaciones que se guardan juntas o no se guardan |
| **CSRF** | Ataque con formularios falsos. `{% csrf_token %}` lo evita |

### 18 preguntas típicas

| # | Pregunta | Respuesta corta | Dónde mirar |
|---|---|---|---|
| 1 | ¿Qué pasa cuando alguien abre `/reservas/nueva/`? | La URL va a la vista `crear_reserva`, que decide el paso, usa formularios y servicios y renderiza un template | `reservas/urls.py`, `reservas/views.py` (`crear_reserva`) |
| 2 | ¿Por qué hay 4 apps y no 3? | La guía pide 3. `oficina` es un agregado del equipo para el Dueño y depende de las otras | `config/settings.py` (`INSTALLED_APPS`), `DireccionDeImportsTest` |
| 3 | ¿Por qué `huespedes` y `habitaciones` no se importan? | Para evitar imports circulares y probarlas por separado. La relación la hace `reservas` | `reservas/models.py` |
| 4 | ¿Dónde están las reglas de negocio y por qué ahí? | En `reservas/servicios.py`. Así el admin y la demo no las saltean y se prueban sin navegador | `validar_disponibilidad`, `validar_capacidad`, `calcular_total` |
| 5 | ¿Cómo evitás que dos reservas pisen la misma habitación? | La regla R1 más `transaction.atomic` y `select_for_update`: una operación a la vez por habitación | `servicios.crear_reserva` |
| 6 | ¿Por qué se puede entrar el día en que otro se va? | El intervalo es semiabierto: se compara con `<` y `>`, no con `<=` | `reservas_que_se_cruzan` |
| 7 | ¿Por qué validar en el modelo y no solo en el formulario? | El formulario protege a la persona; el modelo protege al sistema, también desde el admin o la consola | `Reserva.clean`, `full_clean` en `crear_reserva` |
| 8 | ¿Por qué `PROTECT` y baja lógica? | Para no perder el historial: no se puede borrar un huésped o una habitación con reservas | `Reserva.huesped`, `dar_de_baja` |
| 9 | ¿El cliente puede confirmar una reserva? | No. Manda un `Pedido`, que es otro modelo y no ocupa lugar. Confirma el personal al registrar un pago | `servicios.crear_pedido`, `registrar_pago` |
| 10 | ¿Cómo se calcula el total? | Suma noche por noche el precio de la habitación con el ajuste de la temporada de cada día. No sale del formulario | `cotizar`, `precio_de_la_noche` |
| 11 | ¿Cómo funciona una promoción? | Crea una `Temporada` con el precio más barato, y de ahí salen todos los precios | `oficina/servicios.py` (`crear_promocion`) |
| 12 | ¿Quién puede hacer un descuento? | Solo quien tiene el permiso `reservas.hacer_descuento` (el Dueño). Sin él, 403 | `views.hacer_descuento`, `oficina/permisos.py` |
| 13 | ¿Cómo sabés quién cambió algo? | Middleware + señales `post_save` y `post_delete` escriben un `RegistroCambio` | `oficina/historial.py` |
| 14 | ¿Cómo protegés los comprobantes? | Se guardan en `privado/`, sin URL pública, con nombre al azar, validados por su contenido, y los entrega una vista con permiso | `config/almacenamiento.py`, `views.ver_comprobante` |
| 15 | ¿Cómo corrés y qué prueban los tests? | `python manage.py test`: 707 tests sobre una base temporal, con un caso válido y uno inválido por regla | `*/tests.py` |
| 16 | ¿Qué es un evento en el código? | Un nombre, un titular y varias reservas comunes unidas por `Reserva.evento`. No tiene reglas propias ni guarda el total | `reservas/eventos.py` (`crear_evento`) |
| 17 | ¿Cómo entiende el sistema lo que mandan por WhatsApp? | Lee renglón por renglón buscando palabras conocidas y documentos. Lo que no entiende lo muestra para cargarlo a mano | `huespedes/mensajes.py` (`leer_respuesta`) |
| 18 | ¿Qué pasa con quien reserva y no paga? | El lugar se libera al vencer el plazo. Si era su única reserva queda de baja, sin borrarse, y se reactiva si vuelve | `servicios.dar_de_baja_a_quienes_no_pagaron` |
