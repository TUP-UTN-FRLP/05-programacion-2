from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from unidades.models import Unidad

from .models import Propietario


class UnidadInlineTests(TestCase):
    def setUp(self):
        self.client.force_login(
            User.objects.create(username='admin', is_staff=True, is_superuser=True)
        )
        self.titular = Propietario.objects.create(nombre='Ana', dni='30111222', email='a@a.com')
        self.url = reverse('admin:propietarios_propietario_change', args=[self.titular.pk])

    def datos(self, *filas):
        """Arma el POST del propietario con las unidades del inline."""
        datos = {
            'nombre': 'Ana', 'dni': '30111222', 'email': 'a@a.com',
            'unidades-TOTAL_FORMS': len(filas), 'unidades-INITIAL_FORMS': 0,
            'unidades-MIN_NUM_FORMS': 0, 'unidades-MAX_NUM_FORMS': 1000,
        }
        for i, (piso, depto, porcentaje) in enumerate(filas):
            datos.update({
                f'unidades-{i}-piso': piso,
                f'unidades-{i}-depto': depto,
                f'unidades-{i}-porcentaje': porcentaje,
            })
        return datos

    def test_alta_de_unidades_desde_el_propietario(self):
        respuesta = self.client.post(self.url, self.datos((0, 'A', '40'), (0, 'B', '60')))
        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(self.titular.unidades.count(), 2)

    def test_dos_filas_que_juntas_superan_100_se_rechazan(self):
        # cada una sola (60%) entra; juntas suman 120%
        respuesta = self.client.post(self.url, self.datos((0, 'A', '60'), (0, 'B', '60')))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, '120.00%')
        self.assertFalse(Unidad.objects.exists())

    def test_cuenta_las_unidades_de_otros_propietarios(self):
        otro = Propietario.objects.create(nombre='Beto', dni='28333444', email='b@b.com')
        Unidad.objects.create(piso=5, depto='A', porcentaje=Decimal('70'), titular=otro)
        respuesta = self.client.post(self.url, self.datos((0, 'A', '20'), (0, 'B', '20')))
        self.assertContains(respuesta, '110.00%')
        self.assertEqual(Unidad.objects.count(), 1)


class UsuarioEnAdminTests(TestCase):
    def test_usuario_editable_con_buscador(self):
        self.client.force_login(User.objects.create(username='admin', is_staff=True, is_superuser=True))
        titular = Propietario.objects.create(nombre='Ana', dni='30111222', email='a@a.com')
        respuesta = self.client.get(reverse('admin:propietarios_propietario_change', args=[titular.pk]))
        self.assertContains(respuesta, 'name="usuario"')
        self.assertContains(respuesta, 'admin-autocomplete')

    def test_asociar_usuario_desde_el_admin(self):
        self.client.force_login(User.objects.create(username='admin', is_staff=True, is_superuser=True))
        vecino = User.objects.create(username='ana')
        titular = Propietario.objects.create(nombre='Ana', dni='30111222', email='a@a.com')
        self.client.post(reverse('admin:propietarios_propietario_change', args=[titular.pk]), {
            'nombre': 'Ana', 'dni': '30111222', 'email': 'a@a.com', 'usuario': vecino.pk,
            'unidades-TOTAL_FORMS': 0, 'unidades-INITIAL_FORMS': 0,
            'unidades-MIN_NUM_FORMS': 0, 'unidades-MAX_NUM_FORMS': 1000,
        })
        titular.refresh_from_db()
        self.assertEqual(titular.usuario, vecino)
