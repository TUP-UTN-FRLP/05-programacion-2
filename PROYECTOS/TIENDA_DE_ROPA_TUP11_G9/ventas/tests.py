from django.core.exceptions import ValidationError
from django.test import TestCase

from clientes.models import Cliente
from productos.models import Producto
from ventas.models import Venta
from ventas.servicios import registrar_venta


class RegistrarVentaTests(TestCase):
    def setUp(self):
        # Ajustá los campos a los de tus compañeras
        self.cliente = Cliente.objects.create(nombre="Ana", dni="12345678", email="ana@mail.com")
        self.producto = Producto.objects.create(nombre="Remera", talle="M", precio=18500, stock=5)

    def test_venta_descuenta_stock(self):
        registrar_venta(self.cliente, self.producto, 2)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 3)

    def test_venta_crea_registro(self):
        registrar_venta(self.cliente, self.producto, 1)
        self.assertEqual(Venta.objects.count(), 1)

    def test_no_permite_stock_negativo(self):
        with self.assertRaises(ValidationError):
            registrar_venta(self.cliente, self.producto, 99)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 5)

    def test_cantidad_cero_rechazada(self):
        with self.assertRaises(ValidationError):
            registrar_venta(self.cliente, self.producto, 0)

    def test_cantidad_negativa_rechazada(self):
        with self.assertRaises(ValidationError):
            registrar_venta(self.cliente, self.producto, -3)
