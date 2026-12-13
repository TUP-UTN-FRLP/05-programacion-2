from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from propietarios.models import Propietario
from unidades.models import Unidad

from . import servicios
from .models import Expensa


class GenerarExpensasDelMesTests(TestCase):
    def setUp(self):
        titular = Propietario.objects.create(nombre='Ana', dni='30111222', email='a@a.com')
        self.u1 = Unidad.objects.create(piso=0, depto='A', porcentaje=Decimal('50'), titular=titular)
        self.u2 = Unidad.objects.create(piso=1, depto='A', porcentaje=Decimal('30'), titular=titular)
        self.u3 = Unidad.objects.create(piso=2, depto='A', porcentaje=Decimal('20'), titular=titular)

    def test_prorratea_segun_porcentaje(self):
        resultado = servicios.generar_expensas_del_mes(3, 2026, Decimal('100000'))
        self.assertEqual(len(resultado.creadas), 3)
        montos = {e.unidad: e.monto for e in Expensa.objects.filter(mes=3, anio=2026)}
        self.assertEqual(montos[self.u1], Decimal('50000.00'))
        self.assertEqual(montos[self.u2], Decimal('30000.00'))
        self.assertEqual(montos[self.u3], Decimal('20000.00'))

    def test_las_expensas_nacen_impagas(self):
        servicios.generar_expensas_del_mes(3, 2026, Decimal('1000'))
        self.assertFalse(Expensa.objects.filter(pagada=True).exists())

    def test_saltea_unidades_con_expensa_del_periodo_sin_pisarla(self):
        existente = servicios.crear_expensa(self.u1, 3, 2026, Decimal('1'))
        resultado = servicios.generar_expensas_del_mes(3, 2026, Decimal('100000'))
        self.assertEqual(resultado.salteadas, [self.u1])
        self.assertEqual(len(resultado.creadas), 2)
        existente.refresh_from_db()
        self.assertEqual(existente.monto, Decimal('1.00'))

    def test_generar_dos_veces_no_duplica(self):
        servicios.generar_expensas_del_mes(3, 2026, Decimal('1000'))
        resultado = servicios.generar_expensas_del_mes(3, 2026, Decimal('1000'))
        self.assertEqual(resultado.creadas, [])
        self.assertEqual(Expensa.objects.count(), 3)

    def test_otro_periodo_no_cuenta_como_existente(self):
        servicios.generar_expensas_del_mes(3, 2026, Decimal('1000'))
        resultado = servicios.generar_expensas_del_mes(4, 2026, Decimal('1000'))
        self.assertEqual(len(resultado.creadas), 3)

    def test_unidad_con_porcentaje_cero_no_genera_expensa(self):
        self.u3.porcentaje = Decimal('0')
        self.u3.save()
        resultado = servicios.generar_expensas_del_mes(3, 2026, Decimal('1000'))
        self.assertEqual(resultado.sin_porcentaje, [self.u3])
        self.assertFalse(self.u3.expensas.exists())

    def test_gasto_no_positivo_es_error(self):
        with self.assertRaises(ValidationError):
            servicios.generar_expensas_del_mes(3, 2026, Decimal('0'))
        self.assertEqual(Expensa.objects.count(), 0)

    def test_si_una_falla_no_se_crea_ninguna(self):
        # Las dos primeras unidades se crean bien; la última (60%) supera el máximo
        # del campo monto (10 dígitos). La transacción tiene que deshacer las dos primeras.
        Unidad.objects.filter(pk=self.u1.pk).update(porcentaje=Decimal('10'))
        Unidad.objects.filter(pk=self.u3.pk).update(porcentaje=Decimal('60'))
        with self.assertRaises(ValidationError):
            servicios.generar_expensas_del_mes(3, 2026, Decimal('200000000'))
        self.assertEqual(Expensa.objects.count(), 0)

    def test_calcular_monto_redondea_al_centavo(self):
        self.assertEqual(servicios.calcular_monto(Decimal('100'), Decimal('33.33')), Decimal('33.33'))
        self.assertEqual(servicios.calcular_monto(Decimal('0.05'), Decimal('50')), Decimal('0.03'))


class GenerarExpensasViewTests(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create(username='operador', is_staff=True))
        titular = Propietario.objects.create(nombre='Ana', dni='30111222', email='a@a.com')
        Unidad.objects.create(piso=0, depto='A', porcentaje=Decimal('100'), titular=titular)
        self.url = reverse('expensas:generar')

    def test_get_muestra_formulario_y_suma_de_porcentajes(self):
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.context['suma_porcentajes'], Decimal('100'))

    def test_post_valido_genera_y_redirige(self):
        respuesta = self.client.post(self.url, {'mes': 5, 'anio': 2026, 'gasto_total': '1500'})
        self.assertRedirects(respuesta, reverse('expensas:lista'))
        self.assertEqual(Expensa.objects.get().monto, Decimal('1500.00'))

    def test_post_invalido_no_genera(self):
        respuesta = self.client.post(self.url, {'mes': 13, 'anio': 1999, 'gasto_total': '-5'})
        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.context['form'].errors)
        self.assertEqual(Expensa.objects.count(), 0)
