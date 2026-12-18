# REQUISITOS — CHECKPOINT (Hostel)

> Fuentes: **Guía** = `PROYECTOS_SUGERIDOS.md` del zip (`PS:línea`, versión oficial, más completa que `GUIA_CATEDRA.md`) · **Rúbrica** = `docs/01_consignas/RUBRICA.txt` · **Cátedra** = capítulos/apuntes citados en `docs/00_catedra/DIGEST.md` · **Equipo** = propuesta del equipo (no la pide la guía).
> La guía dice que las reglas de cada proyecto son "el **máximo** que se pide" (`PS:78`). Todo lo marcado **propuesta del equipo** es valor agregado y no puede romper lo obligatorio.

## Requisitos funcionales (RF)
| ID | Requisito | Fuente | Tipo |
|---|---|---|---|
| RF-01 | CRUD completo de `Huesped` (alta, listado, detalle, modificación y baja) | Guía `PS:62` | Obligatorio |
| RF-02 | CRUD completo de `Habitacion` (alta, listado, detalle, modificación y baja) | Guía `PS:62` | Obligatorio |
| RF-03 | Alta, listado y detalle de `Reserva` | Guía `PS:62` | Obligatorio |
| RF-04 | Baja de `Reserva` = **cancelar** (cambio de estado, se conserva el historial) | Equipo, alineado con la baja lógica `cerrar()` de `cap16:574-578` | Propuesta del equipo |
| RF-05 | Baja **lógica** de `Huesped` y `Habitacion` (`activo=False`, por POST con confirmación, reactivable); los inactivos no reciben reservas nuevas (D-05) | Guía `PS:62` + Cátedra `cap16:574-578` | Obligatorio |
| RF-06 | `Comodidad` (N:M con `Habitacion`) y catálogo público de habitaciones filtrable por comodidad | Equipo (M2M: `cap16:253-264`; filtro: `cap18:530-570`) | Propuesta del equipo |
| RF-07 | Portada pública con presentación del hostel y acceso al catálogo | Equipo | Propuesta del equipo |
| RF-08 | Login/logout del personal; toda la gestión requiere login; portada y catálogo públicos. Versión 2: roles **Dueño** y **Recepción** con permiso `oficina.ver_oficina` (D-68) | Equipo + Cátedra `cap21:105-475`; extra permitido (`PS:71-73`); bonus +2 de la rúbrica | Propuesta del equipo (bonus) |
| RF-09 | Admin configurado para las tres entidades | Guía `PS:68` (req. 7) | Obligatorio |
| RF-10 | Admin personalizado (`list_display`, `list_filter`, `search_fields`, `readonly_fields`, inline, marca del sitio) | Rúbrica bonus +2 + Cátedra `cap17:200-368` | Bonus |
| RF-11 | Comando `python manage.py cargar_demo` con datos de ejemplo | Guía `PS:68` (req. 6) | Obligatorio |
| RF-12 | Mensajes de éxito y error al usuario (`messages`) en cada acción | Guía `PS:63` + Cátedra `cap18:645-676` | Obligatorio |
| RF-13 | Búsqueda y filtros en listados (huéspedes por nombre/documento, reservas por estado) | Equipo, Cátedra `cap18:530-570` | Propuesta del equipo |
| RF-14 | Pedido desde la página: el visitante pide una habitación y **no reserva**. El pedido no ocupa lugar; Recepción o el Dueño lo acepta (ahí corre el plazo para pagar) o lo rechaza, y el visitante sigue el estado en su página privada (D-90, D-91) | Equipo (consigna del dueño) | Propuesta del equipo |
| RF-15 | Confirmar una reserva por transferencia exige marcar "Revisé que la plata entró en la cuenta" (D-92) | Equipo | Propuesta del equipo |
| RF-16 | Registrar llegada y salida, y cambiar fechas o habitación de una reserva con el total recalculado (D-93, D-94) | Equipo | Propuesta del equipo |
| RF-17 | Solo Dueño: empleados, sueldos que se suman solos por día trabajado, gastos con categorías propias y anulación, e historial con quién, qué hizo y cuándo (D-84 a D-89, D-101). Recepción recibe 403 | Equipo | Propuesta del equipo |
| RF-18 | Solo Dueño: Números del período (ingresos brutos − gastos totales = resultado neto, con su margen), dos gráficos y filtro Desde–Hasta (D-87, D-115) | Equipo | Propuesta del equipo |
| RF-19 | Catálogo filtrable por **varias comodidades a la vez** (tiene que tener todas) y precio a la vista: uno solo (D-108) | Equipo; amplía RF-06 | Propuesta del equipo |
| RF-20 | Si no hay lugar: otras fechas cercanas con precio y, para un grupo, la combinación más barata de habitaciones. El grupo cierra por WhatsApp (D-95, D-99) | Equipo | Propuesta del equipo |
| RF-21 | Opiniones verificadas: una por estadía terminada, con enlace firmado; el Dueño las publica u oculta (D-96, D-100) | Equipo | Propuesta del equipo |
| RF-22 | Actividades del hostel, de un día o semanales, incluidas o con precio por persona, administradas por el personal y visibles en la página (D-97, D-113) | Equipo | Propuesta del equipo |
| RF-23 | Al cargar una reserva se pregunta si es la primera vez; a quien ya vino se lo busca por nombre, teléfono o documento (D-110) | Equipo | Propuesta del equipo |
| RF-24 | Cambiar el estado de una habitación pide confirmación y avisa si se supone que está ocupada (D-111) | Equipo | Propuesta del equipo |
| RF-25 | Hojas para imprimir: el día (huéspedes, limpieza y desayunos), ficha para firmar y lista para anotarse (D-112) | Equipo | Propuesta del equipo |
| RF-26 | Solo Dueño: promociones por fechas, días con poca gente y mensaje listo por WhatsApp o mail (D-114) | Equipo | Propuesta del equipo |
| RF-27 | Solo Dueño: descuento en pesos sobre una reserva, sin pasar lo ya pagado (D-109) | Equipo | Propuesta del equipo |
| RF-28 | Eventos: muchas personas, varias habitaciones y un titular. Opciones de la más barata a la más cara, o qué otras fechas hay; se cobra, se cancela y se registra la llegada de todo junto (D-116) | Equipo | Propuesta del equipo |
| RF-29 | Nombre, apellido y documento de todos los que se alojan: pegando la respuesta de WhatsApp, de a uno o al llegar (D-117) | Equipo | Propuesta del equipo |
| RF-30 | Si la reserva se cancela o vence sin pago y era la única, el huésped queda de baja; si vuelve, se reactiva (D-118) | Equipo | Propuesta del equipo |
| RF-31 | "Mi página": temática de la portada por época y fechas especiales, para el Dueño y Recepción (D-119) | Equipo | Propuesta del equipo |
| RF-32 | Cierre de caja del efectivo, para Recepción y el Dueño (D-120) | Equipo | Propuesta del equipo |

## Reglas de negocio (RN)
| ID | Regla | Dónde vive | Fuente | Tipo |
|---|---|---|---|---|
| RN-01 | El egreso es posterior al ingreso | `Reserva.clean()` (validación de fechas coherentes) y verificada en el servicio | **Guía `PS:190`** | Obligatoria |
| RN-02 | No se solapan reservas de la misma habitación. Cuentan las confirmadas y las que esperan el pago dentro de su plazo; las canceladas y las vencidas no ocupan lugar | `reservas/servicios.py` | **Guía `PS:190`** | Obligatoria |
| RN-03 | La cantidad de personas no supera la capacidad de la habitación (D-58: una cama matrimonial es para 2) | `reservas/servicios.py` | Equipo | Propuesta del equipo |
| RN-04 | Total = suma del precio de cada noche (cada fecha usa el de su temporada, D-77). Lo calcula el servicio, no lo carga el usuario | `reservas/servicios.py` | Equipo (análogo a "total = días × precio" de otros proyectos de la guía) | Propuesta del equipo |

> **Las 3 reglas de negocio que se presentan (D-104)** son RN-02, RN-03 y RN-04, las tres en `reservas/servicios.py`. RN-01 es la validación de fechas que pide la guía. Todo lo demás (pedidos, pagos, llegada y salida, números, opiniones, actividades) es un extra del equipo.

> Las reglas de servicio lanzan `ValidationError` con mensaje claro y la vista lo muestra con `messages.error` (Cátedra `cap16:915`, `cap18:645-660`).

## Validaciones de modelo (RV) — Guía `PS:64`: "DNI o documento, rangos de números, fechas coherentes, textos obligatorios"
| ID | Validación | Modelo | Mecanismo | Fuente |
|---|---|---|---|---|
| RV-01 | Documento con formato válido (solo dígitos/letras, largo acotado) y único | `Huesped` | validador de campo + `unique` | Guía `PS:64` |
| RV-02 | Nombre obligatorio, sin quedar en blanco | `Huesped` | `clean()` | Guía `PS:64` |
| RV-03 | País obligatorio; si el huésped tiene teléfono, se puede completar al llegar (D-67; vale también para el documento de RV-01) | `Huesped` | campo requerido / `clean()` | Guía `PS:64` |
| RV-04 | Número de habitación entre 1 y 999 y único | `Habitacion` | validadores (`MinValueValidator(1)`, `MaxValueValidator(999)`) + `unique` | Guía `PS:64`; tope 999 por D-50 (auditoría de preentrega m-P1) |
| RV-05 | Camas y capacidad entre 1 y 6 (D-66) | `Habitacion` | `MinValueValidator`/`MaxValueValidator` | Guía `PS:64` |
| RV-06 | Precio por noche mayor que 0 | `Habitacion` | validador de campo | Guía `PS:64` |
| RV-07 | Ingreso no en el pasado (al crear) | `Reserva` | `clean()` | Equipo (fechas coherentes, `PS:64`) |
| RV-08 | Personas ≥ 1 | `Reserva` | validador de campo | Equipo (campo propio para RN-03; rangos `PS:64`) |
| RV-09 | Estadía de 30 noches como máximo y, al crear, ingreso con hasta 365 días de anticipación | `Reserva` | `clean()` | Equipo (fechas coherentes y rangos, `PS:64`; auditoría de mitad B-01, D-45) |
| RV-10 | Monto de un pago mayor que 0 | `Pago` | validador de campo | Guía `PS:64` (rangos) |
| RV-11 | Comprobante: JPG, PNG, WEBP o PDF, hasta 5 MB y con contenido real de ese tipo | `Pago` | validador de campo | Equipo (D-69) |
| RV-12 | Pedido: teléfono obligatorio y fechas coherentes; hasta 2 pedidos sin responder por teléfono y campo trampa para robots | `Pedido`, `reservas/servicios.py`, `PedidoForm` | `clean()` y servicio | Equipo (D-90, D-100) |
| RV-13 | Gasto con monto mayor que 0 y fecha no futura; la categoría "Sueldos" está reservada | `Gasto`, `CategoriaGasto` | validador de campo + `clean()` | Guía `PS:64` (rangos, fechas coherentes) |
| RV-14 | Opinión: puntaje de 1 a 5, nombre y texto obligatorios, y estadía terminada | `Resena` | validadores de campo + `clean()` | Equipo (D-96) |
| RV-15 | Actividad: nombre y lugar obligatorios, precio no negativo y, al crear, un día que no haya pasado | `Actividad` | validador de campo + `clean()` | Guía `PS:64` (rangos, fechas coherentes) |
| RV-16 | Evento: nombre obligatorio, 2 personas o más y las mismas fechas válidas que una reserva | `Evento` | validador de campo + `clean()` | Guía `PS:64` |
| RV-17 | Acompañante: nombre y apellido, documento con formato válido si lo mandó, y nunca más nombres que personas en la reserva | `Acompanante` | validador de campo + `clean()` | Guía `PS:64` |
| RV-18 | Fecha especial: textos obligatorios, salida posterior a la llegada y, al crearla, un día que no haya pasado | `FechaEspecial`, `PaginaWeb` | `clean()` | Guía `PS:64` |
| RV-19 | Cierre de caja: monto no negativo y aclaración obligatoria si no coincide | `CierreCaja` | validador de campo + `clean()` | Guía `PS:64` (rangos) |

## Requisitos técnicos (RT)
| ID | Requisito | Fuente |
|---|---|---|
| RT-01 | 3 apps `huespedes`, `habitaciones`, `reservas`; dependencia solo `reservas` → las otras dos; `huespedes` y `habitaciones` no se importan entre sí. `oficina` (D-65) es un extra del equipo: importa de las 3 y ninguna la nombra | Guía `PS:55-59` |
| RT-02 | Django 5.2 LTS (Python ≥ 3.13; la PC tiene 3.14, soportado desde Django 5.2.8) | Cátedra `cap15:307`, `cap25:167` |
| RT-03 | Vistas FBV, patrón GET/POST con `ModelForm`, `get_object_or_404`, `redirect` tras POST, `messages` | Cátedra `cap18:457-755`, `cap20:562-616` |
| RT-04 | `urls.py` por app con `app_name` y `name`, `include` en el proyecto, `{% url %}` en templates | Cátedra `cap18:244-293` |
| RT-05 | `base.html` con `extends`, blocks, menú, `messages` e includes con prefijo `_` | Guía `PS:63` + Cátedra `cap19:236-766` |
| RT-06 | Validaciones en el modelo: validadores de campo + `clean()` con `ValidationError({"campo": ...})`, nunca solo en el form | Guía `PS:64` + Cátedra `cap16:1043-1076` |
| RT-07 | Reglas de negocio en `reservas/servicios.py`, ninguna en las vistas | Guía `PS:66` |
| RT-08 | ≥ 15 tests `django.test.TestCase` en `tests.py` por app; cada regla y cada validación con caso válido e inválido | Guía `PS:67` + Cátedra `cap22` |
| RT-09 | `SECRET_KEY` y `DEBUG` por `os.environ` + `python-dotenv`; `.env` ignorado; `.env.example` de muestra `[EXTERNO]` | Cátedra `AP/01DJANGOsettings.md:22-48` |
| RT-10 | Bootstrap 5.3 por CDN; bundle JS (navbar móvil) y Bootstrap Icons; sin JavaScript propio | Cátedra `cap19:254-256`, guía `07:59`, `07:150` |
| RT-11 | `LANGUAGE_CODE='es-ar'`, `TIME_ZONE='America/Argentina/Buenos_Aires'`, todo en español | Cátedra `cap15:400-418` |
| RT-12 | Seguridad: CSRF en todo POST, cambios de estado solo por POST, `@login_required` en la gestión, logout por POST. Versión 2: archivos del personal en `privado/`, servidos solo por una vista con permiso (D-69) | Cátedra `cap21:222-475` |
| RT-13 | Modelos con `__str__`, `Meta`, `on_delete=PROTECT` + `related_name` en FK, `choices`, `DecimalField` para dinero; migraciones incluidas | Cátedra `cap16` + Rúbrica criterio 3 |
| RT-14 | README con tema, apps, entidades, reglas de negocio y cómo correr los tests + instalación, ejecución, roles y dependencias | Guía `PS:298` + Rúbrica criterio 1 |
| RT-15 | Trabajo repartido y registrado por integrante (`REPARTO_TAREAS.md`); sin git por decisión del equipo (D-04). La guía pide commits semanales (`PS:299`) | Equipo + Rúbrica criterio 2 |
| RT-16 | Identidad visual propia (logo, favicon, paleta, tipografía, íconos, CSS propio) | Rúbrica bonus +1 |

## Fuera de alcance
API, cobro en línea, envío real de mails y JavaScript propio (Guía `PS:71-73`). El cliente no puede confirmar una reserva (D-90).
