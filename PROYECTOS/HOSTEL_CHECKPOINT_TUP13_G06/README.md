# CHECKPOINT — Sistema de gestión de un hostel

Trabajo Final Integrador de **Programación 2** · Comisión TUP13, Grupo 6 · Proyecto 11 de la guía de la cátedra: *Hostel*.
Equipo: **Julián**, **Lucio** y **Kevin**.

![Portada de CHECKPOINT](docs/03_testing/evidencia/v2_fase4/1366_portada.jpg)

## 1. Qué es

CHECKPOINT es una aplicación web hecha con **Django 5.2** para un hostel ficticio de San Carlos de Bariloche: 22 habitaciones y 68 plazas, con habitaciones de hasta 6 personas. La usan tres tipos de persona:

| Quién | Qué hace |
|---|---|
| **Visitante** (sin cuenta) | Mira habitaciones y precios, busca por fechas y **manda un pedido**. Nunca confirma una reserva: el pedido no ocupa la habitación |
| **Recepción** (con login) | Responde pedidos, carga reservas y eventos, registra pagos (efectivo o transferencia), llegadas y salidas, marca habitaciones, imprime las hojas del día, cambia los precios por fechas, arregla la portada de la página y cierra la caja |
| **Dueño** (con login) | Todo lo anterior, más descuentos sobre una reserva, empleados, sueldos, gastos, números del negocio, promociones, opiniones e historial |

| "Hoy", la pantalla de trabajo | Números, solo para el Dueño |
|---|---|
| ![Hoy](docs/03_testing/evidencia/v2_fase4/1366_hoy.jpg) | ![Números](docs/03_testing/evidencia/v2_fase4/1366_numeros.jpg) |

## 2. El recorrido de una reserva

1. El visitante elige fechas, ve el total y manda un **pedido**.
2. Recepción lo acepta y elige cuánto tiempo guarda el lugar (2 o 24 horas). Recién ahí la habitación queda tomada, en estado *Esperando el pago*.
3. Llega la transferencia. Para registrarla hay que marcar **"Revisé que la plata entró en la cuenta"**. Con eso la reserva queda **confirmada**.
4. Si el plazo pasa sin pago, el lugar se libera solo. Si era la única reserva de esa persona, queda de baja; si vuelve, se reactiva.
5. Recepción registra la llegada y la salida. Después le puede mandar al huésped un enlace para dejar su opinión.

También se puede cargar una reserva directo desde el mostrador, en 3 pasos: fechas, habitación, y huésped con su pago. El tercer paso pregunta **"¿Es la primera vez que se aloja acá?"**: si ya vino, se lo busca escribiendo su nombre, teléfono o documento.

**Los datos del huésped y de quienes lo acompañan** se piden por WhatsApp con un botón: sale un mensaje para completar, la persona contesta y en recepción se pega la respuesta. El sistema llena los campos solo. También se pueden escribir a mano o completar cuando llegan.

**Un evento** (un cumpleaños, un viaje de egresados) son muchas personas a nombre de una sola. Se escribe qué festejan, qué días y cuántos son, y el sistema muestra las combinaciones de habitaciones, **de la más barata a la más cara**. Se cobra, se cancela y se registra la llegada de todo junto.

Solo se paga con **efectivo o transferencia** y hay **un solo precio**: el total es la suma de las noches. Un descuento sobre una reserva lo hace únicamente el Dueño.

> Para entender cómo funciona el código de punta a punta, empezá por la [guía de cómo funciona el código](docs/05_manual/COMO_FUNCIONA_EL_CODIGO.md).

## 3. Apps, entidades y reglas

### 3.1 Apps y dependencias

```
huespedes     habitaciones        (no se importan entre sí)
      ↖         ↗
       reservas                   (importa de las dos)
          ↑
       oficina                    (importa de las tres; ninguna la nombra)
```

| App | Qué contiene |
|---|---|
| `huespedes` | `Huesped` y su CRUD |
| `habitaciones` | `Habitacion`, `Comodidad`, `Temporada` (precios por fechas), `FotoHabitacion` y el catálogo público |
| `reservas` | `Reserva`, `Evento`, `Acompanante`, `Pago`, `Pedido`, `Resena`, las **reglas de negocio** (`servicios.py`), la portada y el panel "Hoy" |
| `oficina` | La administración: `Empleado`, `CambioSueldo`, `Gasto`, `CategoriaGasto`, `Actividad`, `Promocion`, `PaginaWeb`, `FechaEspecial`, `CierreCaja`, `RegistroCambio`, y el comando `cargar_demo` |

`huespedes`, `habitaciones` y `reservas` son las 3 apps que pide la guía. `oficina` es un agregado del equipo. La dirección de los imports se controla con un test (`oficina/tests.py`, `DireccionDeImportsTest`).

### 3.2 Reglas de negocio (`reservas/servicios.py`)

| Regla | Función |
|---|---|
| **1.** Una habitación no puede tener dos reservas que se crucen en las fechas. Se puede ingresar el día en que otra persona se va | `validar_disponibilidad` |
| **2.** No pueden entrar más personas que la capacidad de la habitación | `validar_capacidad` |
| **3.** El total lo calcula el sistema: suma el precio de cada noche, con el ajuste de la temporada de ese día. Hay un solo precio, sin importar si se paga en efectivo o por transferencia | `calcular_total` |

El código las nombra RN-02, RN-03 y RN-04. `crear_reserva` las aplica en orden dentro de una transacción. Si una no se cumple, lanza un `ValidationError`, no se guarda nada y la pantalla muestra el mensaje.

### 3.3 Validaciones en los modelos

| Modelo | Qué controla |
|---|---|
| `Huesped` | Documento de 6 a 15 letras o números y único · nombre y país con texto · teléfono válido · alergias de hasta 30 letras |
| `Habitacion` | Número de 1 a 999 y único · de 1 a 6 camas y personas · precio mayor que 0 · foto de hasta 3 MB |
| `Reserva` | **Egreso posterior al ingreso** · ingreso que no esté en el pasado · hasta 30 noches y un año de anticipación · huésped y habitación activos |
| `Evento`, `Acompanante` | De 2 personas en adelante · nombre y apellido de cada uno · nunca más nombres que personas |
| `Pago` | Monto mayor que 0 · comprobante JPG, PNG, WEBP o PDF, de hasta 5 MB y con contenido real de ese tipo |
| `Gasto`, `Empleado`, `Actividad`, `Resena` | Montos, fechas y textos obligatorios · DNI · puntaje de 1 a 5 |
| `FechaEspecial`, `CierreCaja` | Fechas en orden y que no hayan pasado · aclaración obligatoria si la caja no coincide |

La lista completa, con su fuente, está en [`REQUISITOS.md`](docs/01_consignas/REQUISITOS.md).

### 3.4 Extras del equipo

Eventos, nombres de todos los que se alojan, portada por época, cierre de caja, precios por temporada, pedidos desde la página, pagos con comprobante privado, descuento del Dueño (permiso `reservas.hacer_descuento`), otras fechas cuando no hay lugar, combinación de habitaciones para grupos (cierran por WhatsApp), opiniones de huéspedes que se alojaron, actividades (incluidas en la estadía o con precio), promociones para los días con poca gente, empleados y sueldos, gastos, números e historial de quién hizo cada cosa.

- **"Hoy"** tiene un buscador de reservas, marca **"Falta cobrar"** donde hay saldo y arma un recordatorio de WhatsApp para quien llega mañana. El sistema no manda nada solo: deja el link listo.
- **Cambiar el estado de una habitación** (para limpiar, en mantenimiento, lista) pide confirmación y avisa si se supone que hay alguien adentro.
- **Hojas para imprimir**: la hoja del día (`/hoy/imprimir/`), la ficha para firmar de una reserva (`/reservas/<pk>/imprimir/`) y la lista para anotarse a una actividad (`/actividades/<pk>/lista/`).
- **Promociones** (`/promociones/`, solo Dueño): crean un precio por fechas y preparan el mensaje por WhatsApp o mail para quienes ya se alojaron.
- **Eventos** (`/eventos/`): si no entran todos, dice cuántos lugares quedan y qué otras fechas sirven. Tiene una lista para imprimir con quién duerme en cada habitación.
- **Mi página** (`/mi-pagina/`): 7 temáticas para la portada (verano, otoño, invierno, Navidad, Año Nuevo, fechas patrias y la de siempre) y fechas especiales como "Pasá la Navidad con nosotros", con un botón que busca lugar en esos días.
- **Caja** (`/caja/`): al final del día se cuenta el efectivo y se compara con lo registrado. Si no coincide, pide una aclaración. Las transferencias no se cuentan.
- **Aspecto**: la zona del personal se ve en modo oscuro azul y Números tiene formato de estado de resultados.

## 4. Instalación desde cero

Hace falta **Python 3.13 o superior** (probado con 3.14) e internet: Bootstrap, los íconos y las letras se cargan desde un CDN.

### Windows (PowerShell)

```powershell
cd CHECKPOINT_TUP13_G06
python -m venv .venv
.venv\Scripts\Activate.ps1
# Si PowerShell lo bloquea:  Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
pip install -r requirements.txt
copy .env.example .env
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

### Linux o macOS

```bash
cd CHECKPOINT_TUP13_G06
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

### Completar el `.env`

| Variable | Qué poner |
|---|---|
| `DJANGO_SECRET_KEY` | La clave que imprimió el último comando |
| `DEMO_CLAVE` | Una contraseña a elección: es la de los usuarios de ejemplo `duenio` y `recepcion`. Si queda vacía, no se crean |
| `DJANGO_DEBUG` | `True` para probar en la propia máquina |

Las demás (contacto y datos para transferir) son opcionales y traen valores de ejemplo. El `.env` no se comparte ni va en la entrega.

### Crear la base y entrar

```powershell
python manage.py migrate
python manage.py cargar_demo
python manage.py createsuperuser     # opcional: solo para entrar a /admin/
python manage.py runserver
```

`cargar_demo` crea 22 habitaciones con fotos, 20 huéspedes, reservas con sus pagos, pedidos, 6 empleados, gastos, actividades, una promoción, opiniones, un evento de 26 personas, fechas especiales y un cierre de caja, con fechas relativas a hoy. Se puede ejecutar más de una vez sin duplicar nada.

## 5. Dónde está cada cosa

| Pantalla | Dirección | Quién entra |
|---|---|---|
| Portada | http://127.0.0.1:8000/ | Todos |
| Habitaciones | http://127.0.0.1:8000/catalogo/ | Todos |
| Buscar por fechas | http://127.0.0.1:8000/disponibilidad/ | Todos |
| Ingreso del personal | http://127.0.0.1:8000/accounts/login/ (enlace al pie de la página) | Todos |
| Hoy | http://127.0.0.1:8000/hoy/ | Recepción y Dueño |
| Reservas, eventos, huéspedes, habitaciones | `/reservas/`, `/eventos/`, `/huespedes/`, `/habitaciones/` | Recepción y Dueño |
| Caja y Mi página | `/caja/`, `/mi-pagina/` | Recepción y Dueño |
| Números, empleados, gastos, promociones, historial | `/numeros/`, `/personal/`, `/gastos/`, `/promociones/`, `/historial/` | Solo Dueño (Recepción recibe un 403) |
| Hojas para imprimir | `/hoy/imprimir/`, `/reservas/<pk>/imprimir/`, `/eventos/<pk>/imprimir/`, `/actividades/<pk>/lista/` | Recepción y Dueño |
| Administración de Django | http://127.0.0.1:8000/admin/ | Superusuario |

## 6. Tests

```powershell
python manage.py test                 # los 707 tests
python manage.py test huespedes       #  66
python manage.py test habitaciones    #  88
python manage.py test reservas        # 391
python manage.py test oficina         # 162
```

Usan `django.test.TestCase`, con un grupo por app. Cada regla y cada validación tiene un caso válido y uno inválido. Corren sobre una base temporal y no tocan los datos. La última salida está en [`docs/03_testing/resultados/`](docs/03_testing/resultados/) y el resumen, en el [informe de QA](docs/03_testing/informe_final_qa.md).

## 7. Tecnologías

| Qué | Versión | Para qué |
|---|---|---|
| Django | 5.2.20 | Framework |
| python-dotenv | 1.2.4 | Leer el `.env` |
| Pillow | 13.0.0 | Fotos de las habitaciones y control de los comprobantes |
| SQLite | la de Python | Base de datos |
| Bootstrap y Bootstrap Icons | 5.3.3 y 1.11.3, por CDN | Estilos, menú e íconos |

No hay JavaScript propio: solo el archivo de Bootstrap.

## 8. Carpetas

```
CHECKPOINT_TUP13_G06/
├── manage.py · requirements.txt · .env.example
├── config/          configuración y URLs raíz
├── huespedes/ · habitaciones/ · reservas/ · oficina/
│                    cada app: models, forms, views, urls, admin, tests y migrations
├── templates/       base.html, partes compartidas (_*.html) y una carpeta por app
├── static/          CSS propio, logo y fotos
├── media/           fotos cargadas (la crea cargar_demo)
├── privado/         comprobantes de pago, sin dirección pública (se crea sola)
└── docs/            requisitos, decisiones, manual técnico y pruebas
```

## 9. Bonus

1. **Login y logout** con dos roles. El permiso se controla en cada vista, no solo en el menú.
2. **Admin personalizado**: columnas, filtros, búsqueda, acciones, tablas internas y marca propia.
3. **Identidad visual propia**: logo, favicon, colores, tipografías y CSS, pensados para el celular.

## 10. Límites conocidos

- No hay cobro en línea: los pagos los registra una persona después de revisar la cuenta.
- Los mails de recuperación de clave salen por la consola (modo desarrollo).
- El sistema no manda mensajes solo: arma el texto, abre WhatsApp o el mail y la persona aprieta Enviar.
- Si se achica la capacidad de una habitación, las reservas ya hechas no cambian.
- El hostel, las personas, los teléfonos y los datos bancarios son ficticios.
- Para publicarlo en internet hay que ajustar la configuración de HTTPS (ver el manual técnico, sección 7).

## 11. Documentación

| Documento | Para qué |
|---|---|
| [Cómo funciona el código](docs/05_manual/COMO_FUNCIONA_EL_CODIGO.md) | Guía para entender y defender el sistema, de lo general al detalle |
| [Manual técnico](docs/05_manual/MANUAL_TECNICO.md) | Referencia de cómo está hecho por dentro |
| [Requisitos](docs/01_consignas/REQUISITOS.md) y [matriz de cumplimiento](docs/01_consignas/MATRIZ.md) | Qué pide la guía y dónde se cumple |
| [Decisiones](docs/02_planificacion/DECISIONES.md) | Por qué se eligió cada cosa |
| [Trazabilidad](docs/00_catedra/TRAZABILIDAD.md) | Qué sale de la cátedra y qué es externo |
| [Pruebas](docs/03_testing/) | Plan, matriz, resultados y capturas |
| [Reparto de tareas](docs/02_planificacion/REPARTO_TAREAS.md) | Quién hizo qué |

## 12. Equipo

| Integrante | Rol | Responsable de |
|---|---|---|
| **Julián** | Backend | Configuración, `huespedes`, `oficina`, login y admin |
| **Lucio** | Frontend y experiencia de uso | Identidad visual, templates, `habitaciones` y catálogo |
| **Kevin** | QA y testing | `reservas`, `servicios.py`, tests y `cargar_demo` |

El trabajo se hizo en una sola máquina y sin git (decisión D-04): el registro de quién hizo cada tarea es el reparto de tareas.

## 13. Créditos

- Material de la cátedra de Programación 2 (manual, apuntes y el proyecto BANCO como molde) y documentación oficial de Django y Bootstrap.
- Fotos de [Unsplash](https://unsplash.com), con autor y enlace en [`CREDITOS.md`](static/img/fotos/CREDITOS.md). Letras National Park y Schibsted Grotesk, de Google Fonts. Mapa de Google Maps.
- Proyecto desarrollado con asistencia de Claude Code (Anthropic). Las decisiones del equipo están en `DECISIONES.md`.
