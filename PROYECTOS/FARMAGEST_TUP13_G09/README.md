# 💊 FarmaGest

### Anticipate a los faltantes. Simplificá tus compras.

**Desarrollado por Quad Core.**

FarmaGest es una aplicación web destinada a la gestión de stock de medicamentos en farmacias.

Permite identificar qué medicamentos necesitan reposición, calcular cuántas unidades se necesitan para alcanzar el stock objetivo y consultar qué proveedores están disponibles para abastecerlos. De esta manera, facilitamos la toma de decisiones del responsable de compras.

---

## 👥 Equipo de desarrollo — Quad Core

| Integrante | Responsabilidad principal |
|------------|---------------------------|
| Milagros Brime | Medicamentos y sugerencias de reposición |
| Braian Veloso | Proveedores y carga de datos de demostración |
| Mailen Carrizo | Movimientos de stock |
| Jenaro Ceccacci | Interfaz y panel de inicio |

**Universidad Tecnológica Nacional – Facultad Regional La Plata**

- Carrera: Tecnicatura Universitaria en Programación.
- Materia: Programación II.
- Comisión: TUP13.
- Grupo: 09.
- Año: 2026.

---

## 🎯 Objetivo

Desarrollar una herramienta que permita centralizar la información del inventario, reducir errores en el registro de movimientos, anticipar faltantes y facilitar la planificación de las compras.

El sistema busca responder tres preguntas fundamentales para el responsable de abastecimiento:

- ¿Qué necesito comprar?
- ¿Cuánto necesito comprar?
- ¿A quién se lo puedo comprar?

---

## 🚀 Funcionalidades implementadas

### 💊 Medicamentos

- Alta, consulta, modificación y eliminación de medicamentos.
- Registro de laboratorio y stock inicial.
- Configuración de stock mínimo y stock objetivo.
- Identificación visual de medicamentos con stock bajo.
- Cálculo automático de cantidades sugeridas de reposición.
- Asociación de múltiples proveedores a un medicamento.
- Filtros por proveedor y stock bajo.
- Consulta del detalle de cada medicamento.
- Protección contra la eliminación de medicamentos con movimientos registrados.

### 🚚 Proveedores

- Alta, consulta y modificación de proveedores.
- Registro de razón social, nombre de fantasía y CUIT.
- Validación de CUIT.
- Baja lógica de proveedores.
- Consulta de medicamentos asociados.
- Visualización del stock total de medicamentos asociados.
- Conservación del historial de proveedores inactivos.

### 📦 Movimientos de stock

- Registro de entradas y salidas.
- Actualización automática de existencias.
- Validación de cantidades disponibles.
- Validación de proveedores asociados.
- Historial de movimientos.
- Consulta del detalle de cada operación.
- Advertencias cuando una salida deja el stock por debajo del mínimo.

### 📊 Panel de inicio

- Resumen general del inventario.
- Indicadores de medicamentos y proveedores.
- Identificación de medicamentos con stock bajo.
- Acceso a los diferentes módulos.
- Barra de navegación común.
- Mensajes de confirmación y advertencia.

---

## 🗃️ Entidades del sistema

### Medicamento

Representa cada medicamento registrado en el inventario.

| Campo | Descripción |
|-------|-------------|
| nombre | Nombre del medicamento |
| laboratorio | Laboratorio fabricante |
| stock | Cantidad disponible |
| stock_minimo | Nivel mínimo de existencias |
| stock_objetivo | Cantidad deseada después de una reposición |
| proveedores | Proveedores asociados al medicamento |

### Proveedor

Representa a los proveedores que abastecen a la farmacia.

| Dato | Descripción |
|------|-------------|
| Razón social | Denominación legal del proveedor |
| Nombre de fantasía | Nombre comercial del proveedor |
| CUIT | Identificación tributaria |
| Estado | Activo o inactivo |

### MovimientoStock

Representa cada operación que modifica las existencias de un medicamento.

| Campo | Descripción |
|-------|-------------|
| medicamento | Medicamento involucrado |
| proveedor | Proveedor correspondiente a una entrada |
| tipo | Entrada o salida |
| cantidad | Unidades involucradas |
| fecha | Fecha y hora del movimiento |

---

## 🔗 Relaciones entre entidades

- Un medicamento puede tener varios proveedores.
- Un proveedor puede abastecer varios medicamentos.
- Un medicamento puede registrar múltiples movimientos.
- Cada movimiento corresponde a un único medicamento.
- Un proveedor puede estar asociado a múltiples entradas de stock.

La relación entre Medicamento y Proveedor es de muchos a muchos
(ManyToManyField).

Las relaciones de MovimientoStock con Medicamento y Proveedor
se implementan mediante claves foráneas (ForeignKey).

---

## 📋 Reglas de negocio

### Medicamentos

- El nombre y el laboratorio son obligatorios.
- El stock inicial no puede ser negativo.
- El stock mínimo debe ser mayor a cero.
- El stock objetivo es opcional.
- El stock objetivo debe ser mayor o igual al stock mínimo.
- El stock se considera bajo cuando es inferior al mínimo establecido.
- Cuando el stock es igual al mínimo se considera suficiente.
- Después del alta, el stock se modifica mediante movimientos.
- No se permite eliminar medicamentos con movimientos registrados.

### Proveedores

- El CUIT debe superar las validaciones correspondientes.
- La baja de un proveedor es lógica.
- Los proveedores inactivos conservan su historial.
- No se pueden registrar nuevas entradas de proveedores inactivos.

### Movimientos

- La cantidad debe ser un número entero mayor a cero.
- Una entrada incrementa el stock disponible.
- Una salida disminuye el stock disponible.
- Una salida no puede generar stock negativo.
- Las entradas requieren un proveedor activo asociado al medicamento.
- Las salidas se registran sin proveedor.
- La fecha del movimiento no puede ser futura.
- Si una salida deja el stock por debajo del mínimo, se genera una advertencia.

---

## 🛒 Gestión inteligente de reposición

FarmaGest incorpora una funcionalidad adicional destinada a facilitar
la planificación de las compras.

El responsable puede establecer dos valores para cada medicamento:

- **Stock mínimo:** determina cuándo se genera una alerta de reposición.
- **Stock objetivo:** determina cuántas unidades se desea tener disponibles después de realizar una compra.

Cuando el stock actual se encuentra por debajo del mínimo y existe
un stock objetivo configurado, el sistema calcula automáticamente
la cantidad sugerida de compra.

### Fórmula

```text
Compra sugerida = Stock objetivo - Stock actual
```

### Ejemplo de funcionamiento

| Medicamento | Stock actual | Mínimo | Objetivo | Compra sugerida |
|-------------|:------------:|:------:|:--------:|:---------------:|
| Paracetamol | 4 | 5 | 20 | 16 unidades |
| Ibuprofeno | 10 | 5 | 20 | No requiere |
| Amoxicilina | 0 | 10 | 40 | 40 unidades |
| Loratadina | 7 | 10 | 40 | 33 unidades |

La sugerencia se calcula por medicamento, independientemente de la
cantidad de proveedores asociados.

El usuario puede consultar los proveedores disponibles y decidir
cómo realizar el abastecimiento.

Esta funcionalidad permite:

- Anticipar faltantes.
- Reducir cálculos manuales.
- Facilitar la planificación de compras.
- Contribuir a evitar situaciones de sobrestock.
- Centralizar la información necesaria para tomar decisiones.

---

## 🛠️ Tecnologías utilizadas

| Tecnología | Uso |
|------------|-----|
| Python | Lenguaje de programación |
| Django | Framework de desarrollo web |
| SQLite | Base de datos |
| Django ORM | Gestión de datos y relaciones |
| HTML5 | Estructura de la interfaz |
| CSS3 | Estilos personalizados |
| Bootstrap 5 | Diseño de la interfaz |
| Bootstrap Icons | Iconografía |
| Git | Control de versiones |
| GitHub | Repositorio y trabajo colaborativo |

---

## 📂 Estructura del proyecto

```text
stock-farmacia-tup13-g09/
│
├── config/
│   ├── settings.py
│   ├── urls.py
│   ├── views.py
│   └── tests.py
│
├── medicamentos/
│   ├── management/
│   │   └── commands/
│   │       └── cargar_demo.py
│   ├── migrations/
│   ├── templates/
│   ├── models.py
│   ├── forms.py
│   ├── views.py
│   ├── urls.py
│   ├── tests.py
│   └── tests_cargar_demo.py
│
├── proveedores/
│   ├── migrations/
│   ├── templates/
│   ├── models.py
│   ├── forms.py
│   ├── views.py
│   ├── urls.py
│   └── tests.py
│
├── movimientos/
│   ├── migrations/
│   ├── templates/
│   ├── models.py
│   ├── forms.py
│   ├── servicios.py
│   ├── views.py
│   ├── urls.py
│   └── tests.py
│
├── templates/
│   ├── includes/
│   ├── base.html
│   └── inicio.html
│
├── static/
│   └── css/
│
├── manage.py
├── requirements.txt
└── README.md
```

---

## ⚙️ Instalación y ejecución

### Requisitos previos

- Python 3.12 o superior.
- Git.
- Conexión a Internet para instalar las dependencias y cargar
  los recursos de Bootstrap desde la CDN.

### 1. Clonar el repositorio

```bash
git clone https://github.com/MiliBrime/stock-farmacia-tup13-g09.git
cd stock-farmacia-tup13-g09
```

### 2. Crear el entorno virtual

```powershell
py -m venv .venv
```

### 3. Activar el entorno virtual en Windows

```powershell
.\.venv\Scripts\Activate.ps1
```

### 4. Instalar las dependencias

```powershell
python -m pip install -r requirements.txt
```

### 5. Aplicar las migraciones

```powershell
python manage.py migrate
```

### 6. Verificar la configuración

```powershell
python manage.py check
```

### 7. Cargar datos de demostración (opcional)

```powershell
python manage.py cargar_demo
```

### 8. Iniciar el servidor

```powershell
python manage.py runserver
```

### 9. Acceder al sistema

Abrir en el navegador:

http://127.0.0.1:8000/

---

## 🧪 Datos de demostración

El proyecto incluye un comando personalizado de Django que permite
generar datos de ejemplo para explorar las funcionalidades del sistema.

```powershell
python manage.py cargar_demo
```

Sobre una base de datos vacía, el comando genera:

| Dato | Cantidad |
|------|:--------:|
| Proveedores | 8 |
| Proveedores activos | 6 |
| Proveedores inactivos | 2 |
| Medicamentos | 30 |
| Entradas | 25 |
| Salidas | 20 |
| Medicamentos con stock bajo | 5 |
| Medicamentos sin stock | 3 |
| Medicamentos justo en el mínimo | 1 |

Los medicamentos sin stock están incluidos dentro de los
medicamentos con stock bajo.

Los movimientos se generan mediante los servicios de la aplicación,
respetando las reglas de negocio.

El comando es idempotente. Al ejecutarlo nuevamente sobre la misma
carga, no duplica los registros ni modifica los saldos existentes.

Si la base de datos ya contiene información, los totales pueden variar.

---

## ✅ Pruebas automatizadas

El proyecto cuenta con pruebas automatizadas desarrolladas mediante
el framework de testing de Django.

Se verifican, entre otros aspectos:

- Validaciones de modelos.
- Validaciones de formularios.
- Funcionamiento de las vistas.
- Operaciones de alta, consulta, modificación y baja.
- Relaciones entre medicamentos y proveedores.
- Filtros de búsqueda.
- Control de stock mínimo.
- Cálculo de compra sugerida.
- Registro de entradas y salidas.
- Prevención de stock negativo.
- Carga de datos de demostración.
- Navegación y panel de inicio.

### Ejecutar todas las pruebas

```powershell
python manage.py test
```

### Ejecutar pruebas por módulo

```powershell
python manage.py test medicamentos
```

```powershell
python manage.py test proveedores
```

```powershell
python manage.py test movimientos
```

```powershell
python manage.py test config
```

Django genera una base de datos de prueba temporal, independiente
de los datos utilizados durante el uso de la aplicación.

---

## 💻 Ejemplo de uso

Partiendo de una base nueva con los datos de demostración:

1. Ingresar al módulo Medicamentos.
2. Consultar Paracetamol 500 mg de Laboratorio Austral.
3. Verificar que posee 20 unidades, un mínimo de 20 y un objetivo de 80.
4. Registrar una salida de una unidad desde Movimientos.
5. Observar la advertencia de stock bajo.
6. Regresar al listado de medicamentos.
7. Aplicar el filtro de stock bajo.
8. Verificar que el sistema recomienda comprar 61 unidades.
9. Consultar los proveedores activos asociados.
10. Registrar una entrada de 61 unidades con un proveedor válido.

El medicamento alcanzará nuevamente su stock objetivo de 80 unidades
y dejará de presentar la alerta de stock bajo.

---

## 🤝 Metodología de trabajo

El proyecto fue desarrollado de manera colaborativa mediante
Git y GitHub.

Cada integrante trabajó en ramas independientes según las
responsabilidades asignadas.

### Ramas principales de trabajo

| Rama | Responsabilidad |
|------|-----------------|
| main | Versión final del proyecto |
| integracion/farmagest | Integración y pruebas generales |
| feature/medicamentos | Gestión de medicamentos |
| feature/proveedores | Gestión de proveedores |
| feature/movimientos | Gestión de movimientos |
| feature/interfaz-inicio | Interfaz y panel de inicio |

Los cambios se integran mediante Pull Requests, permitiendo
la revisión del código, la resolución de conflictos y la
verificación del funcionamiento conjunto de las aplicaciones.

---

## 🔮 Mejoras futuras

- Generación de pedidos de compra agrupados por proveedor.
- Exportación de pedidos en formato PDF.
- Incorporación de códigos de barras.
- Gestión de lotes y fechas de vencimiento.
- Reportes estadísticos de consumo.
- Sugerencias de reposición basadas en el historial de ventas.
- Gestión de usuarios y permisos según sus responsabilidades.
- Administración de múltiples sucursales.

---

## 🏫 Información académica

Proyecto integrador desarrollado para la materia Programación II
de la Tecnicatura Universitaria en Programación.

Universidad Tecnológica Nacional  
Facultad Regional La Plata  
Comisión TUP13 – Grupo 09  
2026

---

**FarmaGest — Anticipate a los faltantes. Simplificá tus compras.**

Desarrollado por **Quad Core**.