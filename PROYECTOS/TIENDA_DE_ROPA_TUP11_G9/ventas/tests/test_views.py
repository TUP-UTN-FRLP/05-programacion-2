from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from ventas.models import Venta
from ventas.servicios import registrar_venta

from .helpers import crear_cliente, crear_producto


class VentaVistasTests(TestCase):
    def setUp(self):
        self.cliente = crear_cliente()
        self.producto = crear_producto(stock=5)

    def _datos(self, cantidad):
        return {
            'cliente': self.cliente.pk,
            'producto': self.producto.pk,
            'cantidad': cantidad,
            'fecha': timezone.localdate().isoformat(),
        }

    def test_listado_vacio(self):
        respuesta = self.client.get(reverse('ventas:listar'))
        self.assertContains(respuesta, 'Todavía no hay ventas registradas.')

    def test_listado_muestra_la_venta(self):
        venta = registrar_venta(self.cliente, self.producto, 1)
        respuesta = self.client.get(reverse('ventas:listar'))
        self.assertContains(respuesta, reverse('ventas:detalle', args=[venta.pk]))

    def test_detalle(self):
        venta = registrar_venta(self.cliente, self.producto, 1)
        respuesta = self.client.get(reverse('ventas:detalle', args=[venta.pk]))
        self.assertContains(respuesta, 'Remera')

    def test_detalle_inexistente_da_404(self):
        respuesta = self.client.get(reverse('ventas:detalle', args=[999]))
        self.assertEqual(respuesta.status_code, 404)

    def test_formulario_de_alta(self):
        respuesta = self.client.get(reverse('ventas:crear'))
        self.assertEqual(respuesta.status_code, 200)

    def test_alta_valida(self):
        respuesta = self.client.post(
            reverse('ventas:crear'), self._datos(2), follow=True)
        venta = Venta.objects.get()
        self.assertRedirects(respuesta, reverse('ventas:detalle', args=[venta.pk]))
        self.assertContains(respuesta, 'Venta registrada.')
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 3)

    def test_alta_sin_stock_muestra_error(self):
        respuesta = self.client.post(reverse('ventas:crear'), self._datos(6))
        self.assertContains(respuesta, 'No hay stock suficiente')
        self.assertEqual(Venta.objects.count(), 0)
