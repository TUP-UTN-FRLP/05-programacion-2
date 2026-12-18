from django.test import TestCase
from django.urls import reverse


class PanelDeInicioTest(TestCase):

    def test_la_portada_ya_no_tiene_botones(self):
        respuesta = self.client.get(reverse('inicio'))
        self.assertContains(respuesta, 'Del salón a la cocina.')
        self.assertNotContains(respuesta, 'btn btn-light')
        self.assertNotContains(respuesta, 'btn btn-outline-light')

    def test_los_accesos_rapidos_siguen(self):
        respuesta = self.client.get(reverse('inicio'))
        self.assertContains(respuesta, 'Accesos rápidos')
        self.assertContains(respuesta, 'Ir a mesas')
        self.assertContains(respuesta, 'Ir a platos')
        self.assertContains(respuesta, 'Ir a pedidos')
