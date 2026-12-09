## PROYECTO Tienda de ropa

Sistema de gestion para una tienda de ropa, hecho en Django. Permite cargar productos, llevar los clientes y registrar las ventas. 

## como hacerlo andar

Clonar el repositorio y entrar a la carpeta del proyecto:
git clone URL-DEL-REPO
cd 05-programacion-2/PROYECTOS/TIENDA_DE_ROPA_TUP11_G9

Crear el entorno virtual y activarlo:
python -m venv .venv
.venv/Scripts/Activate.ps1

Instalar las dependencias:
pip install -r requirements.txt

Preparar la base de datos y cargar los datos:
python manage.py migrate
python manag4e.py cargar_demo

Levantar el servidor:
python manage.py runserver

y entrar a http://127.0.0.1:800/

Para uysar el panel de administracion hace falta crear un usuario:
python manage.py createsuperuser

despues se entra por http://127.9.9.1:800/admin/


## Integrantes
- Daiana Sandoval
- Magdalena De La Torre
- Milagros Martinez Paniagua

## Apps y entidades

- `clientes`- guarda los datos de las personas que compran: nombre, DNI, Email
- `productos`- guarda la ropa que esta a la venta, con su nombre, talle, precio y stock.
- `ventas`- guarda cada venta hecha: que cliente, que producto, cuantas unidades y cuando. Es la app que conecta las otras dos.

## Reglas del negocio
1. La venta descuenta stock y no puede dejarlo negativo nunca.
2. La cantidad de una venta tiene que ser mayor a 0.
 
## Como correr los test
```
python manage.py test
```