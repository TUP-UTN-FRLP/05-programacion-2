# Sistema de Gestión para una Tienda de Ropa

## 1. Descripción del proyecto

Desarrollar un sistema web interno para administrar una tienda de ropa
utilizando **Python, Django, SQLite y HTML/CSS**.

El sistema permitirá gestionar productos, variantes, categorías,
inventario y ventas. Su objetivo será centralizar la información del
negocio, facilitar el seguimiento de las operaciones y mantener
actualizado el stock disponible.

La aplicación será de uso privado para el personal de la tienda. No será
una tienda online ni permitirá que los clientes realicen compras desde
internet. Las ventas se registrarán en el sistema una vez realizadas
físicamente en el local.

## 2. Objetivos

-   Gestionar el inventario de prendas.
-   Registrar las ventas realizadas en el local.
-   Mantener actualizado el stock automáticamente.
-   Consultar el historial de ventas.
-   Administrar productos, variantes y categorías.
-   Obtener información sobre las ventas y el movimiento de la tienda.
-   Implementar usuarios con acceso restringido.
-   Aplicar los conceptos de Django: modelos, vistas, URLs, formularios
    y templates HTML.

## 3. Funcionalidades principales

### 3.1. Gestión de productos y variantes

El sistema permitirá administrar los productos que comercializa la
tienda.

Funciones:

-   Registrar nuevos productos.
-   Modificar la información de los productos.
-   Eliminar o desactivar productos.
-   Consultar el listado de productos.
-   Actualizar precios.
-   Asociar productos a categorías.
-   Consultar las variantes disponibles de cada producto.

Un producto representa el modelo general de una prenda. Por ejemplo:
**Remera básica**.

Cada producto podrá tener distintas variantes según sus características,
por ejemplo:

-   Remera básica / talle S / color negro.
-   Remera básica / talle M / color negro.
-   Remera básica / talle S / color blanco.

Cada variante tendrá su propio código y stock. De esta manera, el
inventario de cada talle y color se controla por separado.

**Modelo Producto --- información general:**

  Campo           Tipo sugerido
  --------------- ---------------
  id              AutoField
  nombre          CharField
  descripcion     TextField
  categoria       ForeignKey
  precio_compra   DecimalField
  precio_venta    DecimalField
  activo          BooleanField

**Modelo VarianteProducto --- información específica de cada
combinación:**

  Campo      Tipo sugerido
  ---------- ----------------------
  id         AutoField
  producto   ForeignKey
  codigo     CharField
  talle      CharField
  color      CharField
  stock      PositiveIntegerField

La relación será de uno a muchos: un producto podrá tener varias
variantes y cada variante pertenecerá a un solo producto.

El precio se propone inicialmente en el producto, por lo que todas sus
variantes compartirán el mismo precio. Si más adelante se necesita que
cada talle o color tenga un precio diferente, se podrá trasladar ese
campo a `VarianteProducto`.

### 3.2. Gestión de categorías

Permitirá organizar los productos según su tipo.

Ejemplos:

-   Remeras.
-   Pantalones.
-   Buzos.
-   Camperas.
-   Calzado.
-   Accesorios.

Funciones:

-   Crear categorías.
-   Modificar categorías.
-   Eliminar o desactivar categorías.
-   Consultar productos por categoría.

### 3.3. Control de inventario

Esta será una de las funcionalidades centrales del sistema.

Funciones:

-   Consultar el stock de cada variante.
-   Registrar ingresos de mercadería.
-   Registrar ajustes de stock.
-   Descontar automáticamente el stock al registrar una venta.
-   Consultar variantes con stock bajo.
-   Consultar movimientos de inventario.

Cada movimiento deberá registrar como mínimo:

-   Variante de producto.
-   Tipo de movimiento (entrada, salida o ajuste).
-   Cantidad.
-   Fecha y hora.
-   Usuario responsable.
-   Observación (opcional).

El stock se controlará por variante, no solamente por producto general.
Por ejemplo, se podrá saber cuántas remeras negras talle M quedan
disponibles.

### 3.4. Registro de ventas

El sistema permitirá registrar las ventas que se realizan físicamente en
el local.

Funciones:

-   Crear una nueva venta.
-   Agregar varias variantes de productos a una venta.
-   Indicar cantidades.
-   Calcular subtotales y total.
-   Registrar el medio de pago.
-   Guardar la fecha y hora.
-   Identificar al empleado que registró la operación.
-   Descontar automáticamente las cantidades vendidas del inventario.

Medios de pago iniciales:

-   Efectivo.
-   Transferencia.
-   Tarjeta de débito.
-   Tarjeta de crédito.

El sistema no procesará pagos. Solamente registrará cómo fue realizada
cada venta.

### 3.5. Historial de ventas

Permitirá consultar las operaciones realizadas.

Funciones:

-   Listar las ventas registradas.
-   Consultar el detalle de una venta.
-   Buscar ventas por fecha.
-   Filtrar por medio de pago.
-   Consultar el total vendido en un período.
-   Identificar quién registró cada venta.

### 3.6. Usuarios y permisos

El sistema será de acceso privado. Se utilizará el sistema de
autenticación incorporado en Django.

Roles iniciales:

**Administrador** - Gestionar productos, variantes y categorías. -
Gestionar usuarios. - Consultar y modificar inventario. - Registrar y
consultar ventas. - Consultar reportes.

**Empleado** - Consultar productos y variantes. - Consultar stock. -
Registrar ventas. - Consultar las operaciones permitidas.

Los permisos definitivos se podrán ajustar según las necesidades del
negocio.

### 3.7. Dashboard y reportes

La pantalla principal mostrará información resumida del negocio.

Indicadores propuestos:

-   Cantidad de productos registrados.
-   Cantidad de variantes.
-   Variantes con stock bajo.
-   Ventas del día.
-   Total vendido durante el mes.
-   Cantidad de ventas realizadas.
-   Productos o variantes más vendidos.

Los indicadores se calcularán utilizando la información almacenada en la
base de datos.

## 4. Tecnologías

  Tecnología   Utilización
  ------------ ---------------------------------
  Python       Lenguaje principal
  Django       Framework backend
  SQLite       Base de datos inicial
  HTML5        Estructura de las vistas
  CSS3         Estilos
  Bootstrap    Componentes visuales opcionales
  Git          Control de versiones
  GitHub       Trabajo colaborativo

Se utilizará Django con vistas tradicionales y templates HTML. No se
desarrollará una API REST ni se utilizará React para esta primera
versión.

## 5. División de tareas entre tres integrantes

La división se realizará por módulos funcionales. Antes de comenzar, los
tres integrantes deberán acordar los modelos y sus relaciones, ya que
los módulos dependen unos de otros.

### Integrante 1 --- Productos, variantes e inventario

**Responsabilidad:** administrar los productos y controlar las
existencias.

Tareas:

-   Crear los modelos `Categoria`, `Producto` y `VarianteProducto`,
    coordinando sus campos con el equipo.
-   Implementar el CRUD de productos.
-   Implementar el CRUD de categorías.
-   Implementar la gestión de variantes.
-   Crear las vistas y templates HTML correspondientes.
-   Implementar búsquedas y filtros.
-   Mostrar cantidades disponibles por talle y color.
-   Implementar ingresos y ajustes de stock.
-   Mostrar variantes con stock bajo.

Aplicación Django propuesta: `productos`.

### Integrante 2 --- Ventas e historial

**Responsabilidad:** registrar las operaciones comerciales de la tienda.

Tareas:

-   Crear los modelos `Venta` y `DetalleVenta`.
-   Definir con el equipo cómo se relacionan los detalles con
    `VarianteProducto`.
-   Implementar el registro de ventas.
-   Permitir agregar varias variantes a una venta.
-   Calcular subtotales y total.
-   Registrar el medio de pago.
-   Descontar stock al confirmar una venta.
-   Evitar ventas con cantidades superiores al stock disponible.
-   Crear el historial de ventas.
-   Implementar filtros por fecha y medio de pago.
-   Crear los templates HTML correspondientes.

Aplicación Django propuesta: `ventas`.

### Integrante 3 --- Usuarios, dashboard e integración

**Responsabilidad:** gestionar el acceso al sistema y centralizar la
información.

Tareas:

-   Implementar inicio y cierre de sesión.
-   Configurar permisos de usuarios.
-   Crear el dashboard principal.
-   Mostrar indicadores de ventas.
-   Mostrar variantes con stock bajo.
-   Mostrar productos o variantes más vendidos.
-   Crear la estructura visual general.
-   Implementar el menú de navegación.
-   Integrar las aplicaciones y sus URLs.
-   Verificar el funcionamiento general.

Aplicación Django propuesta: `usuarios`. Los templates compartidos y el
dashboard podrán ubicarse en una estructura común del proyecto.

**Importante:** los tres integrantes deberán coordinar especialmente la
relación entre `Producto`, `VarianteProducto`, `Venta` y `DetalleVenta`.
Una venta debe guardar qué variante se vendió, no solamente el producto
general.

## 6. Diseño inicial de la base de datos

Se proponen las siguientes entidades:

### Categoria

  Campo         Tipo
  ------------- -----------
  id            AutoField
  nombre        CharField
  descripcion   TextField

Una categoría puede tener muchos productos.

### Producto

  Campo           Tipo
  --------------- --------------
  id              AutoField
  nombre          CharField
  descripcion     TextField
  categoria       ForeignKey
  precio_compra   DecimalField
  precio_venta    DecimalField
  activo          BooleanField

Un producto pertenece a una categoría y puede tener muchas variantes.

### VarianteProducto

  Campo      Tipo
  ---------- ----------------------
  id         AutoField
  producto   ForeignKey
  codigo     CharField
  talle      CharField
  color      CharField
  stock      PositiveIntegerField

Cada variante representa una combinación concreta de producto, talle y
color. Su código deberá ser único.

### Venta

  Campo        Tipo
  ------------ ---------------
  id           AutoField
  fecha        DateTimeField
  usuario      ForeignKey
  medio_pago   CharField
  total        DecimalField

Una venta puede contener varios detalles.

### DetalleVenta

  Campo             Tipo
  ----------------- ----------------------
  id                AutoField
  venta             ForeignKey
  variante          ForeignKey
  cantidad          PositiveIntegerField
  precio_unitario   DecimalField
  subtotal          DecimalField

El precio unitario se guardará en el detalle para conservar el precio
histórico, incluso si el precio actual del producto cambia.

### MovimientoStock

  Campo         Tipo
  ------------- ----------------------
  id            AutoField
  variante      ForeignKey
  usuario       ForeignKey
  tipo          CharField
  cantidad      PositiveIntegerField
  fecha         DateTimeField
  observacion   TextField

Permitirá registrar entradas, salidas y ajustes de mercadería sobre una
variante específica.

## 7. Estructura inicial del proyecto

``` text
gestion_tienda/
│
├── manage.py
│
├── config/
│   ├── settings.py
│   └── urls.py
│
├── productos/
│   ├── models.py
│   ├── views.py
│   ├── urls.py
│   └── templates/
│       └── productos/
│
├── ventas/
│   ├── models.py
│   ├── views.py
│   ├── urls.py
│   └── templates/
│       └── ventas/
│
├── usuarios/
│   ├── views.py
│   ├── urls.py
│   └── templates/
│       └── usuarios/
│
├── templates/
│   └── base.html
│
├── static/
│   ├── css/
│   ├── js/
│   └── img/
│
├── db.sqlite3
├── requirements.txt
└── README.md
```

La estructura podrá modificarse según las necesidades que aparezcan
durante el desarrollo.

## 8. Orden de desarrollo

### Etapa 1 --- Planificación y configuración

-   Crear el repositorio en GitHub.
-   Definir responsabilidades.
-   Crear el entorno virtual.
-   Instalar Django.
-   Crear el proyecto.
-   Crear las aplicaciones.
-   Configurar SQLite.
-   Acordar los modelos, campos y relaciones.
-   Definir cómo se identificarán las variantes.

### Etapa 2 --- Modelos y base de datos

-   Crear los modelos de categorías, productos y variantes.
-   Crear los modelos de ventas y detalles.
-   Crear el modelo de movimientos de stock.
-   Configurar las relaciones.
-   Ejecutar migraciones.
-   Registrar los modelos en Django Admin.
-   Cargar datos de prueba.

### Etapa 3 --- Vistas y templates HTML

-   Crear las vistas de cada módulo.
-   Configurar las URLs.
-   Crear los templates.
-   Implementar formularios.
-   Crear la plantilla general `base.html`.
-   Implementar la navegación entre módulos.

### Etapa 4 --- Funcionalidades

-   Completar los CRUD.
-   Implementar ingresos y ajustes de stock.
-   Implementar el registro de ventas.
-   Descontar stock al confirmar una venta.
-   Implementar el historial de ventas.
-   Configurar autenticación y permisos.
-   Implementar el dashboard.

### Etapa 5 --- Integración y pruebas

-   Integrar las ramas de los integrantes.
-   Probar el registro de productos y variantes.
-   Probar movimientos de inventario.
-   Probar el registro de ventas.
-   Verificar que el stock se actualice correctamente.
-   Comprobar permisos.
-   Verificar los reportes.
-   Corregir errores.

## 9. Organización con Git y GitHub

Se utilizará un repositorio compartido.

Estructura de ramas:

``` text
main
│
└── develop
    ├── feature/productos-inventario
    ├── feature/ventas
    └── feature/usuarios-dashboard
```

Reglas:

1.  No trabajar directamente sobre `main`.
2.  Cada integrante trabaja en su rama.
3.  Realizar commits pequeños y descriptivos.
4.  Subir los cambios al repositorio.
5.  Integrar mediante Pull Requests.
6.  Revisar los cambios antes de fusionarlos.
7.  Mantener actualizada la rama de trabajo.

Ejemplos de commits:

``` bash
git commit -m "Crea modelo Producto y VarianteProducto"
git commit -m "Implementa gestion de inventario"
git commit -m "Crea modelos Venta y DetalleVenta"
git commit -m "Implementa registro de ventas"
git commit -m "Agrega autenticacion de usuarios"
git commit -m "Implementa dashboard principal"
```

## 10. Criterios para dar el proyecto por terminado

El sistema estará funcional cuando:

-   Se puedan registrar, modificar y eliminar productos.
-   Se puedan administrar categorías.
-   Un producto pueda tener distintas variantes de talle y color.
-   Cada variante tenga su propio código y stock.
-   Se pueda consultar el inventario por variante.
-   Se puedan registrar ingresos y ajustes de mercadería.
-   Se pueda registrar una venta con varias variantes.
-   El stock se descuente automáticamente al confirmar una venta.
-   No se permita vender cantidades superiores al stock disponible.
-   Se pueda consultar el historial de ventas.
-   Se puedan filtrar ventas por fecha.
-   Se puedan consultar indicadores del negocio.
-   El acceso al sistema requiera autenticación.
-   Los permisos de administrador y empleado funcionen.
-   Las vistas HTML estén integradas.
-   El proyecto pueda ejecutarse siguiendo las instrucciones del README.

## 11. Comandos iniciales

Crear entorno virtual:

``` bash
python -m venv venv
```

Activar en Windows:

``` bash
venv\Scripts\activate
```

Instalar Django:

``` bash
pip install django
```

Crear proyecto:

``` bash
django-admin startproject config .
```

Crear aplicaciones:

``` bash
python manage.py startapp productos
python manage.py startapp ventas
python manage.py startapp usuarios
```

Ejecutar migraciones:

``` bash
python manage.py makemigrations
python manage.py migrate
```

Crear administrador:

``` bash
python manage.py createsuperuser
```

Ejecutar servidor:

``` bash
python manage.py runserver
```

## 12. Acuerdos antes de comenzar

Los tres integrantes deberán definir:

-   Nombre del sistema.
-   Diseño visual.
-   Campos definitivos de cada modelo.
-   Cómo se identificarán los productos y sus variantes.
-   Talles y colores que se manejarán.
-   Cómo se registrarán las entradas de mercadería.
-   Cómo se confirmará una venta.
-   Qué sucede si se anula una venta.
-   Qué permisos tendrá cada usuario.
-   Qué indicadores tendrá el dashboard.

**Regla principal:** primero acordar los modelos y sus relaciones.
Después desarrollar cada módulo y finalmente integrarlos.

El objetivo es construir un sistema interno sencillo y funcional que
permita administrar productos, variantes, inventario y ventas de una
tienda de ropa.
