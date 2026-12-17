from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from ventas.models import Venta
from ventas.servicios import registrar_venta

from .helpers import crear_cliente, crear_producto


class VentaAdminTests(TestCase):
    def setUp(self):
        admin = User.objects.create_superuser('admin', 'admin@example.com', 'clave1234')
        self.client.force_login(admin)
        self.cliente = crear_cliente()
        self.producto = crear_producto(stock=10, precio=1000)

    def _venta(self, cantidad=3):
        return registrar_venta(self.cliente, self.producto, cantidad)  # stock: 10 - cantidad

    def _datos(self, cantidad):
        return {'cliente': self.cliente.pk, 'producto': self.producto.pk,
                'cantidad': cantidad, 'fecha': timezone.localdate().isoformat()}

    def _stock(self):
        self.producto.refresh_from_db()
        return self.producto.stock

    def test_listado(self):
        respuesta = self.client.get(reverse('admin:ventas_venta_changelist'))
        self.assertEqual(respuesta.status_code, 200)

    def test_alta_descuenta_stock(self):
        respuesta = self.client.post(reverse('admin:ventas_venta_add'), self._datos(2))
        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(Venta.objects.count(), 1)
        self.assertEqual(self._stock(), 8)

    def test_alta_sin_stock_muestra_error(self):
        respuesta = self.client.post(reverse('admin:ventas_venta_add'), self._datos(11))
        self.assertContains(respuesta, 'No hay stock suficiente')
        self.assertEqual(Venta.objects.count(), 0)
        self.assertEqual(self._stock(), 10)

    def test_edicion_ajusta_el_stock(self):
        venta = self._venta(3)
        respuesta = self.client.post(
            reverse('admin:ventas_venta_change', args=[venta.pk]), self._datos(5))
        self.assertEqual(respuesta.status_code, 302)
        venta.refresh_from_db()
        self.assertEqual(venta.cantidad, 5)
        self.assertEqual(self._stock(), 5)

    def test_edicion_sin_stock_muestra_error(self):
        venta = self._venta(3)
        respuesta = self.client.post(
            reverse('admin:ventas_venta_change', args=[venta.pk]), self._datos(11))
        self.assertContains(respuesta, 'No hay stock suficiente')
        self.assertEqual(self._stock(), 7)

    def test_borrar_devuelve_el_stock(self):
        venta = self._venta(3)
        self.client.post(
            reverse('admin:ventas_venta_delete', args=[venta.pk]), {'post': 'yes'})
        self.assertEqual(Venta.objects.count(), 0)
        self.assertEqual(self._stock(), 10)

    def test_borrado_en_masa_devuelve_el_stock(self):
        v1 = self._venta(2)
        v2 = self._venta(3)
        self.client.post(reverse('admin:ventas_venta_changelist'), {
            'action': 'delete_selected',
            '_selected_action': [v1.pk, v2.pk],
            'post': 'yes',
        })
        self.assertEqual(Venta.objects.count(), 0)
        self.assertEqual(self._stock(), 10)
