## PROYECTO Tienda de ropa

Proyecto integrador de programacion II - TUP11, grupo 9.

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