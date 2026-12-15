# Consorcio Sur

Gestión de un consorcio en Django: propietarios, unidades, gastos del edificio,
expensas mensuales con su detalle (y PDF), cupones de pago simulados y un portal
para propietarios e inquilinos.

TUP13 · Grupo 10 · Programación 2

## Requisitos

- Python 3.14 (en Windows, con el lanzador `py`).
- Nada más: las dependencias (Django, ReportLab) se instalan con pip.

## Instalación (Windows)

Desde la carpeta `CONSORCIO`:

```bat
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe manage.py migrate
.venv\Scripts\python.exe manage.py cargar_demo
.venv\Scripts\python.exe manage.py createsuperuser
.venv\Scripts\python.exe manage.py runserver
```

Y abrir http://127.0.0.1:8000/

- `cargar_demo` se puede correr más de una vez: no duplica nada.
- `cargar_demo --borrar` borra todo (propietarios, unidades, gastos, expensas,
  cupones e inquilinos) y vuelve a cargar la demo. Los usuarios no se borran.

## Tests

```bat
.venv\Scripts\python.exe manage.py test
```

## Roles y usuarios de la demo

| Rol | Usuario | Qué puede hacer |
|---|---|---|
| Staff (administración) | el que crees con `createsuperuser` | Todo el sistema: propietarios, unidades, gastos, expensas, pagos y el admin de Django. |
| Propietario | `ana`, `bruno`, `carla`, `diego`, `elena`, `federico` | "Mi cuenta": las expensas de sus unidades, su detalle y PDF, cupones de pago, e invitar o dar de baja inquilinos. |
| Inquilino | `gaston` (alquila el 1° B, de Diego) | "Mi cuenta" de solo lectura con la unidad que alquila (y pagar con cupón). |

Contraseña de todos los usuarios de la demo: `consorcio123`.

> **Las claves son solo para la demo.** No usar estos datos ni esta configuración
> (`DEBUG = True`, `SECRET_KEY` del repositorio) en un servidor real.

## Gastos y expensas: reglas

- El administrador carga los **gastos del edificio** de cada mes (Agua, Luz, Gas,
  Limpieza, Ascensor, Seguro, Sueldos, Administración, Mantenimiento, Otros).
  Con "Otros" la descripción es obligatoria. El monto es mayor a 0.
- **Generar expensas del mes** suma los gastos del período y los reparte entre las
  unidades según su porcentaje. Sin gastos cargados, no genera nada.
- Cada expensa guarda su **detalle**: una copia de cada gasto y de lo que le toca a la
  unidad. La suma del detalle es exactamente el monto de la expensa (los centavos del
  redondeo se reparten entre los renglones). Si después cambia el porcentaje de la
  unidad, el detalle ya emitido no cambia.
- Una vez generadas, los gastos de ese período **no se agregan, editan ni eliminan**.
  Un gasto que llega tarde se carga en el mes siguiente.
- Una expensa con detalle no cambia de unidad, período ni monto: si está impaga, se
  elimina y se vuelve a generar. Una expensa pagada no se modifica ni se borra.
- Las expensas viejas o cargadas a mano siguen funcionando, sin detalle.
- Estas reglas valen también en el admin de Django.
- El PDF de la expensa se descarga desde su detalle (administración y portal). Cada
  vecino solo puede ver y descargar las expensas de sus unidades.

## Mejoras futuras

- **Gasto cargado mientras se generan las expensas.** Guardar un gasto primero
  comprueba que el período no esté emitido y después lo guarda. Si justo en ese
  momento otra persona genera las expensas de ese mes, el gasto podría quedar en un
  período ya emitido. Con SQLite y un solo administrador es muy poco probable. Se
  resolvería bloqueando una fila que represente al período (`select_for_update`)
  tanto al guardar gastos como al generar.
- **`cargar_demo` y un usuario `gaston` ajeno.** Si la base tiene un usuario
  `gaston` que no es el de la demo, que está desactivado y no tiene inquilinos, la
  demo lo reactiva al crear el inquilino. Es un comando solo para desarrollo; se
  resolvería con un nombre de usuario reservado para la demo o pidiendo confirmación.
