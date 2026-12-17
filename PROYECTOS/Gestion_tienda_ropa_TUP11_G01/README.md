# ClosetOS

**ClosetOS** es un sistema web interno para administrar una tienda de ropa: productos, variantes, inventario, ventas y usuarios desde un solo lugar. Registra las ventas que se realizan en el local; no es una tienda online ni procesa pagos.

El proyecto es desarrollado por **Codify**, una startup que brinda soluciones tecnológicas. ClosetOS busca simplificar la gestión diaria de una tienda y mantener ordenada la información de sus productos, existencias y operaciones.

## Funcionalidades

### Productos, categorías y variantes

- Crear, editar, consultar y eliminar productos. Un producto puede desactivarse para conservar sus datos sin ofrecerlo como activo.
- Organizar productos en categorías que se pueden crear, editar y eliminar cuando no tienen productos asociados.
- Registrar y editar variantes por talle y color, con un código único y stock propio.
- Archivar variantes sin borrar el historial relacionado. No se permite archivar una variante mientras conserve stock.
- Buscar productos por nombre y filtrar por categoría y estado.
- Consultar las variantes y existencias de cada producto.

### Inventario

- Registrar ingresos de mercadería por variante. Cada ingreso actualiza el stock y genera un movimiento con fecha, usuario y observación.
- Ajustar las existencias al resultado de un recuento físico, dejando constancia del motivo y del cambio.
- Consultar el historial de movimientos de entrada y ajuste.
- Ver las variantes con stock bajo. El umbral actual es de **5 unidades o menos**; también se muestran las variantes agotadas.
- Descontar automáticamente las unidades al confirmar una venta. El historial de ventas conserva ese registro comercial.

### Ventas e historial

- Registrar una venta con varias variantes, sus cantidades y uno de estos medios de pago: efectivo, transferencia, tarjeta de débito o tarjeta de crédito.
- Calcular los subtotales y el total usando el precio vigente al realizar la venta. Cada detalle conserva el precio unitario histórico.
- Validar el stock disponible antes de confirmar; si no alcanza, no se registra la venta ni se modifica el inventario.
- Guardar fecha y hora, medio de pago y usuario que registró la operación.
- Consultar el historial, filtrarlo por rango de fechas y medio de pago, y abrir el detalle de cada venta.

### Inicio, usuarios y permisos

- Requerir inicio de sesión para utilizar las pantallas internas.
- Iniciar y cerrar sesión mediante el sistema de autenticación incluido en Django.
- Usar los grupos **Administrador** y **Empleado**, creados automáticamente al ejecutar las migraciones.
- Permitir que Administrador gestione productos, categorías, variantes e inventario. Empleado puede consultar productos y stock, y registrar y consultar ventas.
- Aplicar los permisos en el servidor, además de mostrar en la navegación solo las secciones que correspondan al usuario.

### Dashboard

La pantalla principal muestra indicadores de ventas del día y del mes, unidades vendidas, los productos más vendidos del mes, variantes con stock bajo y las últimas ventas.

## Tecnologías

| Tecnología | Uso |
|---|---|
| Python 3.12–3.15 | Lenguaje de programación. La versión exacta debe ser compatible con Django 6.1.4. |
| Django 6.1.4 | Aplicación web, ORM, formularios, plantillas, autenticación, permisos y panel de administración. |
| SQLite | Base de datos local inicial; viene incluida con Python. |
| HTML5 | Estructura de las páginas. |
| CSS3 | Diseño adaptable y estilos de ClosetOS. |
| JavaScript | Interacciones puntuales del formulario de ventas, como agregar renglones de productos. |
| Git | Control de versiones y trabajo colaborativo. |

El proyecto usa las plantillas de Django y vistas tradicionales. No utiliza React, Bootstrap ni una API REST. Las dependencias de Python están fijadas en [`requirements.txt`](requirements.txt). Django 6.1 requiere Python 3.12 o posterior; consultá la [tabla oficial de compatibilidad](https://docs.djangoproject.com/en/6.1/releases/6.1/#python-compatibility) si necesitás elegir otra versión de Python.

## Requisitos

- Python 3.12, 3.13, 3.14 o 3.15 instalado.
- Git para clonar el repositorio.
- Windows, macOS o Linux.

## Instalación y ejecución en Windows

Abrí PowerShell en la carpeta del proyecto y ejecutá:

```powershell
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Para cargar el catálogo de demostración con productos, variantes y stock inicial, ejecutá en otra terminal con el entorno virtual activado:

```powershell
python manage.py cargar_catalogo_demo
```

El comando es idempotente: se puede volver a ejecutar sin duplicar los productos, variantes ni movimientos que ya creó. Los precios y las existencias son datos ficticios para desarrollo y demostración.

Si tenés instalada otra versión compatible de Python, reemplazá `3.12` en el primer comando por esa versión. Para activar el entorno desde Símbolo del sistema (CMD), usá `venv\Scripts\activate.bat`.

Abrí `http://127.0.0.1:8000/`. La aplicación te va a pedir iniciar sesión. El panel de administración de Django está en `http://127.0.0.1:8000/admin/`.

## Instalación y ejecución en macOS o Linux

Desde la carpeta del proyecto:

```bash
python3.12 -m venv venv
source venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Para detener el servidor, presioná `Ctrl+C`. Para salir del entorno virtual, ejecutá `deactivate`.

## Crear usuarios y asignar roles

`createsuperuser` crea una cuenta con acceso completo al panel de administración y a la aplicación. Para agregar empleados o administradores:

1. Iniciá sesión en `/admin/` con el superusuario.
2. Abrí **Users** y creá el usuario.
3. En **Groups**, asignale el grupo `Empleado` o `Administrador`.
4. El usuario inicia sesión desde `/login/`.

Las migraciones crean los dos grupos y sus permisos. Los usuarios de la aplicación no necesitan ser superusuarios. Para entrar al panel `/admin/`, una cuenta también debe tener habilitado el acceso al administrador de Django.

## Rutas principales

| Ruta | Función |
|---|---|
| `/` | Dashboard con resumen e indicadores. |
| `/login/` | Inicio de sesión. |
| `/logout/` | Cierre de sesión. |
| `/admin/` | Administración de Django. |
| `/productos/` | Listado, búsqueda y filtros de productos. |
| `/productos/categorias/` | Administración de categorías. |
| `/productos/stock-bajo/` | Variantes con stock bajo o agotado. |
| `/productos/inventario/ingreso/` | Registrar ingreso de mercadería. |
| `/productos/inventario/ajuste/` | Ajustar stock contado. |
| `/productos/inventario/movimientos/` | Historial de movimientos de inventario. |
| `/ventas/` | Historial y filtros de ventas. |
| `/ventas/nueva/` | Registrar una venta. |

## Estructura del proyecto

```text
config/                 Configuración y rutas principales de Django
productos/              Productos, categorías, variantes e inventario
ventas/                 Registro, detalle e historial de ventas
usuarios/               Autenticación, roles, permisos y dashboard
templates/              Plantilla general, página 403 y estilos compartidos
static/                 CSS compartido
GUIA_ESTILOS.md          Guía visual y componentes del sistema
requirements.txt         Dependencias de Python
manage.py                Comandos de administración de Django
```

## Documentación relacionada

- [Guía de estilos](GUIA_ESTILOS.md): paleta, tipografía, componentes y criterios visuales.
- [Planificación original del proyecto](PLANIFICACION_PROYECTO.md): alcance y planificación inicial del equipo.

## Equipo

**Codify** — startup que brinda soluciones tecnológicas.

**ClosetOS** — software de gestión para tiendas de ropa.

### Participantes

- Gonzalo Cayssials
- Valentin Suarez
- Helen Coello
