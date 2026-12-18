from ventas.servicios import registrar_venta
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from ventas.models import Venta

from .helpers import crear_cliente, crear_producto


class VentaModeloTests(TestCase):
    def setUp(self):
        self.cliente = crear_cliente()
        self.producto = crear_producto(stock=5)

    def _venta(self, **cambios):
        datos = {'cliente': self.cliente, 'producto': self.producto, 'cantidad': 1}
        datos.update(cambios)
        return Venta(**datos)

    def _assert_error(self, venta, campo):
        with self.assertRaises(ValidationError) as contexto:
            venta.full_clean()
        self.assertIn(campo, contexto.exception.message_dict)

    def test_venta_valida(self):
        self._venta().full_clean()

    def test_cantidad_igual_al_stock_es_valida(self):
        self._venta(cantidad=5).full_clean()

    def test_fecha_pasada_es_valida(self):
        ayer = timezone.localdate() - timedelta(days=1)
        self._venta(fecha=ayer).full_clean()

    def test_cantidad_cero(self):
        self._assert_error(self._venta(cantidad=0), 'cantidad')

    def test_cantidad_negativa(self):
        self._assert_error(self._venta(cantidad=-3), 'cantidad')

    def test_stock_insuficiente(self):
        self._assert_error(self._venta(cantidad=6), 'cantidad')

    def test_fecha_futura(self):
        manana = timezone.localdate() + timedelta(days=1)
        self._assert_error(self._venta(fecha=manana), 'fecha')

    def test_cliente_es_obligatorio(self):
        self._assert_error(self._venta(cliente=None), 'cliente')

    def test_producto_es_obligatorio(self):
        self._assert_error(self._venta(producto=None), 'producto')

class VentaEdicionModeloTests(TestCase):
    def setUp(self):
        cliente = crear_cliente()
        self.producto = crear_producto(stock=10)
        self.otro = crear_producto(nombre='Jean', talle='L', stock=4)
        # Vende 3: el stock del producto queda en 7.
        registrar_venta(cliente, self.producto, 3)
        self.venta = Venta.objects.get()

    def test_puede_subir_hasta_el_stock_total(self):
        # 7 en stock + las 3 de esta venta = 10.
        self.venta.cantidad = 10
        self.venta.full_clean()

    def test_no_puede_pasar_el_stock_total(self):
        self.venta.cantidad = 11
        with self.assertRaises(ValidationError) as contexto:
            self.venta.full_clean()
        self.assertIn('cantidad', contexto.exception.message_dict)

    def test_cambiar_a_producto_sin_stock_suficiente(self):
        self.venta.producto = self.otro
        self.venta.cantidad = 5
        with self.assertRaises(ValidationError) as contexto:
            self.venta.full_clean()
        self.assertIn('cantidad', contexto.exception.message_dict)