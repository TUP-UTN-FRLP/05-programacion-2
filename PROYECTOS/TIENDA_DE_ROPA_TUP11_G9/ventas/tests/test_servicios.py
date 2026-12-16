from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from ventas.models import Venta
from ventas.servicios import registrar_venta

from .helpers import crear_cliente, crear_producto


class RegistrarVentaTests(TestCase):
    def setUp(self):
        self.cliente = crear_cliente()
        self.producto = crear_producto(stock=5)

    def _vender(self, cantidad, **extra):
        return registrar_venta(self.cliente, self.producto, cantidad, **extra)

    def _assert_rechazada(self, cantidad, **extra):
        # Una venta rechazada no guarda nada ni toca el stock.
        ventas_antes = Venta.objects.count()
        self.producto.refresh_from_db()
        stock_antes = self.producto.stock

        with self.assertRaises(ValidationError):
            self._vender(cantidad, **extra)

        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, stock_antes)
        self.assertEqual(Venta.objects.count(), ventas_antes)

    def test_guarda_la_venta(self):
        venta = self._vender(2)
        venta.refresh_from_db()
        self.assertEqual(venta.cliente, self.cliente)
        self.assertEqual(venta.producto, self.producto)
        self.assertEqual(venta.cantidad, 2)
        self.assertEqual(venta.fecha, timezone.localdate())

    def test_descuenta_stock(self):
        self._vender(2)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 3)

    def test_vender_todo_deja_stock_en_cero(self):
        self._vender(5)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 0)

    def test_no_permite_stock_negativo(self):
        self._assert_rechazada(6)

    def test_segunda_venta_respeta_el_stock_restante(self):
        self._vender(4)
        self._assert_rechazada(2)

    def test_cantidad_cero(self):
        self._assert_rechazada(0)

    def test_cantidad_negativa(self):
        self._assert_rechazada(-3)

    def test_fecha_futura(self):
        manana = timezone.localdate() + timedelta(days=1)
        self._assert_rechazada(1, fecha=manana)
