from decimal import Decimal
from io import StringIO

from django.contrib.auth.models import User
from django.core.management import CommandError, call_command
from django.db.models import Sum
from django.test import TestCase
from django.urls import reverse

from propietarios.models import Propietario
from unidades.models import Unidad

from .models import Expensa


def cargar(*args):
    salida = StringIO()
    call_command('cargar_demo', *args, stdout=salida)
    return salida.getvalue()


class CargarDemoTests(TestCase):
    def test_carga_datos_y_porcentajes_suman_100(self):
        cargar()
        self.assertEqual(Propietario.objects.count(), 6)
        self.assertEqual(Unidad.objects.count(), 8)
        self.assertEqual(Expensa.objects.count(), 24)
        self.assertEqual(Unidad.porcentaje_asignado(), Decimal('100'))

    def test_es_idempotente(self):
        cargar()
        cargar()
        self.assertEqual(Unidad.objects.count(), 8)
        self.assertEqual(Expensa.objects.count(), 24)

    def test_borrar_elimina_datos_previos(self):
        otro = Propietario.objects.create(nombre='Otro', dni='12345678', email='o@o.com')
        Unidad.objects.create(piso=9, depto='Z', porcentaje=Decimal('5'), titular=otro)
        cargar('--borrar')
        self.assertFalse(Propietario.objects.filter(dni='12345678').exists())
        self.assertEqual(Unidad.porcentaje_asignado(), Decimal('100'))

    def test_expensas_cargadas_son_validas(self):
        cargar()
        for expensa in Expensa.objects.all():
            expensa.full_clean()

    def test_cada_mes_suma_el_gasto_del_edificio(self):
        cargar()
        totales = Expensa.objects.values('mes', 'anio').annotate(t=Sum('monto'))
        for total, esperado in zip(totales.order_by('anio', 'mes'), ['800000', '840000', '880000']):
            self.assertEqual(total['t'], Decimal(esperado))

    def test_si_supera_100_falla_sin_cargar_nada(self):
        otro = Propietario.objects.create(nombre='Otro', dni='12345678', email='o@o.com')
        Unidad.objects.create(piso=9, depto='Z', porcentaje=Decimal('50'), titular=otro)
        with self.assertRaisesMessage(CommandError, '--borrar'):
            cargar()
        self.assertEqual(Unidad.objects.count(), 1)
        self.assertEqual(Propietario.objects.count(), 1)  # se deshicieron también los propietarios

    def test_avisa_si_no_suman_100(self):
        otro = Propietario.objects.create(nombre='Otro', dni='12345678', email='o@o.com')
        # reusa la unidad PB A con 5% en vez de 12,50%: total 92,50%
        Unidad.objects.create(piso=0, depto='A', porcentaje=Decimal('5'), titular=otro)
        salida = cargar()
        self.assertIn('Atención', salida)
        self.assertEqual(Unidad.porcentaje_asignado(), Decimal('92.50'))


class CargarDemoUsuariosTests(TestCase):
    def test_crea_un_usuario_por_propietario_y_lo_asocia(self):
        salida = cargar()
        self.assertEqual(Propietario.objects.filter(usuario__isnull=False).count(), 6)
        ana = Propietario.objects.get(dni='30111222')
        self.assertEqual(ana.usuario.username, 'ana')
        self.assertTrue(ana.usuario.check_password('consorcio123'))
        self.assertFalse(User.objects.filter(username='ana', is_staff=True).exists())
        self.assertIn('contraseña: consorcio123', salida)

    def test_usuarios_idempotentes_y_no_cambia_claves(self):
        cargar()
        ana = User.objects.get(username='ana')
        ana.set_password('otra-clave-propia')
        ana.save()
        cargar()
        self.assertEqual(User.objects.count(), 7)  # 6 propietarios + el inquilino gaston
        ana.refresh_from_db()
        self.assertTrue(ana.check_password('otra-clave-propia'))

    def test_no_asocia_un_usuario_staff_con_el_mismo_nombre(self):
        User.objects.create(username='ana', is_staff=True)
        salida = cargar()
        self.assertIn('es un usuario staff', salida)
        self.assertIsNone(Propietario.objects.get(dni='30111222').usuario)

    def test_borrar_conserva_los_usuarios_y_los_vuelve_a_asociar(self):
        cargar()
        cargar('--borrar')
        self.assertEqual(User.objects.count(), 7)  # 6 propietarios + el inquilino gaston
        self.assertEqual(Propietario.objects.filter(usuario__isnull=False).count(), 6)

    def test_el_vecino_de_la_demo_entra_a_mi_cuenta(self):
        cargar()
        respuesta = self.client.post(reverse('login'), {'username': 'bruno', 'password': 'consorcio123'})
        self.assertRedirects(respuesta, reverse('portal:mi_cuenta'))
