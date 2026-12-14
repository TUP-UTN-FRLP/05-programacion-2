from clientes.models import Cliente
from productos.models import Producto


def crear_cliente(nombre='Ana', dni='30123456', email='ana@example.com'):
    return Cliente.objects.create(nombre=nombre, dni=dni, email=email)


def crear_producto(nombre='Remera', talle='M', precio=18500, stock=5):
    return Producto.objects.create(
        nombre=nombre, talle=talle, precio=precio, stock=stock)
