# CornerUp! — DinaTech

Proyecto final de Programación 2 · UTN FRLP · TUP13, Grupo 2 · Proyecto 17.

CornerUp! organiza el servicio de un restaurante desde que el mozo sienta a un grupo hasta que consulta su cuenta. Reúne el plano del salón, la carta y el seguimiento de los pedidos en cocina.

## Integrantes

| Integrante | Responsabilidad principal |
| --- | --- |
| Santiago Gómez | Portada, navegación e integración de la carta y la personalización de pedidos |
| Camila Harguindeguy | CRUD de mesas, plano del salón y gestión de la ocupación |
| Nicolás Oliva | CRUD de platos, filtros de la carta y disponibilidad |
| Hilda Filardo | Toma de pedidos, seguimiento en cocina y cuenta de la mesa |

## Aplicaciones y funcionalidades

| Aplicación | Entidades | Funcionalidades |
| --- | --- | --- |
| `mesas` | `Mesa`, `ElementoPlano` | Alta, consulta, edición y baja de mesas, armado del salón y ubicación de clientes |
| `platos` | `Plato`, `OpcionPlato` | Alta, consulta, edición y baja de platos, filtros por categoría y nombre, y control de disponibilidad |
| `pedidos` | `Pedido` | Toma y revisión del pedido, personalización y avisos de alergia, comandas por visita, seguimiento en cocina y cuenta de la mesa |

## Reglas principales

- Solo se pueden tomar pedidos en mesas abiertas con clientes sentados. La cantidad de clientes debe respetar la capacidad de la mesa, con hasta dos sillas extra.
- Los pedidos requieren cantidades positivas y platos disponibles. Al confirmar se guarda el precio aplicado, incluidos los recargos de la personalización.
- Los pedidos empiezan en Pendiente y avanzan en orden a En preparación, Listo y Entregado.
- Cada ocupación de una mesa tiene su propia comanda. La cuenta reúne los platos de la visita actual, e indica si quedan platos por entregar o faltan importes históricos.
- Las mesas y los platos vinculados a pedidos se conservan para mantener el historial.

## Instalación en Windows

Usamos **Python 3.14.7**, **Django 5.2.19** y **SQLite**. Ejecutá los comandos en PowerShell desde la carpeta que contiene `manage.py`.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requerimientos.txt
```

## Ejecutar el proyecto

```powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py cargar_demo
.\.venv\Scripts\python.exe manage.py runserver
```

`cargar_demo` carga la carta con precios y personalizaciones. Se puede repetir sin duplicar los datos. Para probar el circuito completo, creá una mesa desde el salón, ubicá a los clientes, tomá un pedido y consultá la comanda en Cocina. Después podés ver la cuenta desde el salón. [Abrir CornerUp!](http://127.0.0.1:8000/)

Para ingresar al panel de administración, creá un usuario con `.\.venv\Scripts\python.exe manage.py createsuperuser`. [Abrir el panel de administración](http://127.0.0.1:8000/admin/)

## Trabajo con Git

Cada integrante trabaja en su rama `nombre-apellido`.

```powershell
git switch main
git pull --ff-only
git switch -c nombre-apellido
```

Si tu rama ya existe, usá `git switch nombre-apellido`. Después de hacer el commit, subila con `git push -u origin nombre-apellido` y abrí el PR hacia `main`.

## Ejecutar las pruebas

Las pruebas usan una base de datos temporal. Ejecutá estos comandos desde la misma carpeta.

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py test
```

## Mejoras futuras

- Incluir mesas y pedidos de ejemplo para facilitar las demostraciones.
- Agregar un historial de cuentas por visita para consultar servicios anteriores.
