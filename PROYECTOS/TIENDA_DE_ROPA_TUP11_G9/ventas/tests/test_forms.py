from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from ventas.forms import VentaForm

from .helpers import crear_cliente, crear_producto


class VentaFormTests(TestCase):
    def setUp(self):
        self.datos_validos = {
            'cliente': crear_cliente().pk,
            'producto': crear_producto(stock=5).pk,
            'cantidad': 2,
            'fecha': timezone.localdate().isoformat(),
        }

    def _form(self, **cambios):
        return VentaForm(data={**self.datos_validos, **cambios})

    def _assert_error(self, form, campo):
        self.assertFalse(form.is_valid())
        self.assertIn(campo, form.errors)

    def test_datos_validos(self):
        self.assertTrue(self._form().is_valid())

    def test_cantidad_es_obligatoria(self):
        self._assert_error(self._form(cantidad=''), 'cantidad')

    def test_cantidad_no_numerica(self):
        self._assert_error(self._form(cantidad='dos'), 'cantidad')

    def test_cantidad_cero(self):
        self._assert_error(self._form(cantidad=0), 'cantidad')

    def test_stock_insuficiente(self):
        self._assert_error(self._form(cantidad=6), 'cantidad')

    def test_fecha_futura(self):
        manana = timezone.localdate() + timedelta(days=1)
        self._assert_error(self._form(fecha=manana.isoformat()), 'fecha')
