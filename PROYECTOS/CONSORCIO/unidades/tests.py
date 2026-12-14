from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from propietarios.models import Propietario

from .models import Unidad


class PorcentajeMaximoTests(TestCase):
    def setUp(self):
        self.titular = Propietario.objects.create(nombre='Ana', dni='30111222', email='a@a.com')
        self.unidad = Unidad.objects.create(
            piso=0, depto='A', porcentaje=Decimal('60'), titular=self.titular
        )

    def nueva(self, porcentaje, depto='B'):
        return Unidad(piso=0, depto=depto, porcentaje=Decimal(porcentaje), titular=self.titular)

    def test_porcentaje_asignado_suma_todas(self):
        Unidad.objects.create(piso=1, depto='A', porcentaje=Decimal('15.5'), titular=self.titular)
        self.assertEqual(Unidad.porcentaje_asignado(), Decimal('75.50'))

    def test_porcentaje_asignado_sin_unidades_es_cero(self):
        Unidad.objects.all().delete()
        self.assertEqual(Unidad.porcentaje_asignado(), Decimal('0'))

    def test_llegar_justo_a_100_es_valido(self):
        self.nueva('40').full_clean()

    def test_superar_100_es_error_en_porcentaje(self):
        with self.assertRaises(ValidationError) as contexto:
            self.nueva('40.01').full_clean()
        self.assertIn('porcentaje', contexto.exception.message_dict)
        self.assertIn('40.00%', contexto.exception.message_dict['porcentaje'][0])

    def test_editar_no_cuenta_su_propio_porcentaje(self):
        # 60% -> 100%: sola no supera el máximo
        self.unidad.porcentaje = Decimal('100')
        self.unidad.full_clean()

    def test_editar_superando_100_es_error(self):
        Unidad.objects.create(piso=1, depto='A', porcentaje=Decimal('30'), titular=self.titular)
        self.unidad.porcentaje = Decimal('70.01')
        with self.assertRaises(ValidationError):
            self.unidad.full_clean()


class PorcentajeMaximoVistasTests(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create(username='operador', is_staff=True))
        self.titular = Propietario.objects.create(nombre='Ana', dni='30111222', email='a@a.com')
        Unidad.objects.create(piso=0, depto='A', porcentaje=Decimal('90'), titular=self.titular)

    def datos(self, porcentaje):
        return {'piso': 1, 'depto': 'a', 'porcentaje': porcentaje, 'titular': self.titular.pk}

    def test_alta_que_supera_100_muestra_error(self):
        respuesta = self.client.post(reverse('unidades:crear'), self.datos('10.01'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('porcentaje', respuesta.context['form'].errors)
        self.assertEqual(Unidad.objects.count(), 1)

    def test_alta_que_completa_100_se_guarda(self):
        respuesta = self.client.post(reverse('unidades:crear'), self.datos('10'))
        self.assertRedirects(respuesta, reverse('unidades:lista'))
        self.assertEqual(Unidad.porcentaje_asignado(), Decimal('100'))
