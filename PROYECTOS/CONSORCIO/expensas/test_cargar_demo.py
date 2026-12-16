from decimal import Decimal
from io import StringIO

from django.contrib.auth.models import User
from django.core.management import CommandError, call_command
from django.db.models import Sum
from django.test import TestCase
from django.urls import reverse

from propietarios.models import Propietario
from unidades.models import Unidad

from . import servicios
from .models import CuponPago, Expensa, Gasto, ItemExpensa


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


class CargarDemoConGastosTests(TestCase):
    def periodos(self):
        from .management.commands.cargar_demo import periodos_recientes
        return periodos_recientes()

    def test_gastos_por_mes_con_los_totales_de_siempre(self):
        cargar()
        descripciones_otros = set()
        for (mes, anio), esperado in zip(self.periodos(), ('800000', '840000', '880000')):
            with self.subTest(periodo=f'{mes:02d}/{anio}'):
                gastos = Gasto.objects.filter(mes=mes, anio=anio)
                self.assertEqual(gastos.aggregate(t=Sum('monto'))['t'], Decimal(esperado))
                otros = gastos.get(categoria=Gasto.Categoria.OTROS)
                self.assertTrue(otros.descripcion)
                descripciones_otros.add(otros.descripcion)
        self.assertEqual(len(descripciones_otros), 3)                   # uno distinto por mes

    def test_cada_expensa_tiene_su_detalle_exacto(self):
        cargar()
        self.assertEqual(Expensa.objects.filter(items__isnull=True).count(), 0)
        for expensa in Expensa.objects.prefetch_related('items'):
            self.assertEqual(len(expensa.items.all()), 10)
            self.assertEqual(sum(i.monto for i in expensa.items.all()), expensa.monto)
            total_edificio = sum(i.monto_gasto for i in expensa.items.all())
            self.assertEqual(expensa.monto, servicios.calcular_monto(total_edificio, Decimal('12.50')))

    def test_las_mismas_pagadas_e_impagas_de_siempre(self):
        cargar()
        periodos = self.periodos()
        for indice, (mes, anio) in enumerate(periodos):
            pagadas = list(Expensa.objects.filter(mes=mes, anio=anio)
                           .order_by('unidad__piso', 'unidad__depto').values_list('pagada', flat=True))
            if indice == len(periodos) - 1:
                esperado = [n % 2 == 0 for n in range(8)]                 # la mitad pagó
            else:
                esperado = [n not in (2, 6) for n in range(8)]            # 1° A y 3° A morosas
            self.assertEqual(pagadas, esperado)

    def test_dos_veces_no_duplica_ni_cambia_pagos(self):
        cargar()
        impaga = Expensa.objects.filter(pagada=False).first()
        servicios.registrar_pago(impaga)                                  # un pago hecho a mano
        antes = list(Expensa.objects.order_by('pk').values_list('pk', 'monto', 'pagada', 'fecha_pago'))
        salida = cargar()                                                 # no falla: períodos emitidos
        self.assertEqual(Gasto.objects.count(), 30)
        self.assertEqual(ItemExpensa.objects.count(), 240)
        self.assertEqual(list(Expensa.objects.order_by('pk').values_list('pk', 'monto', 'pagada', 'fecha_pago')),
                         antes)
        self.assertIn('Demo cargada', salida)

    def test_borrar_elimina_los_gastos_de_todos_los_periodos(self):
        cargar()
        Gasto.objects.create(mes=1, anio=2027, categoria='agua', monto=1)  # otro período
        cargar('--borrar')
        self.assertFalse(Gasto.objects.filter(anio=2027).exists())
        self.assertEqual(Gasto.objects.count(), 30)
        self.assertEqual(Expensa.objects.count(), 24)

    def test_expensas_viejas_sin_detalle_no_se_tocan(self):
        (mes, anio) = self.periodos()[-1]
        ana = Propietario.objects.create(nombre='Ana García', dni='30111222', email='ana.garcia@mail.com')
        unidad = Unidad.objects.create(piso=0, depto='A', porcentaje=Decimal('12.50'), titular=ana)
        vieja = Expensa.objects.create(unidad=unidad, mes=mes, anio=anio, monto=Decimal('1'))
        salida = cargar()
        self.assertIn('sin detalle', salida)
        self.assertIn('--borrar', salida)
        vieja.refresh_from_db()
        self.assertEqual((vieja.monto, vieja.pagada, vieja.items.count()), (Decimal('1.00'), False, 0))
        self.assertFalse(Gasto.objects.filter(mes=mes, anio=anio).exists())   # ese período no se mezcla
        self.assertEqual(Expensa.objects.filter(mes=mes, anio=anio).count(), 1)
        self.assertEqual(Expensa.objects.exclude(mes=mes, anio=anio).filter(items__isnull=True).count(), 0)
        cargar('--borrar')                                                     # con --borrar, todo con detalle
        self.assertEqual(Expensa.objects.filter(items__isnull=True).count(), 0)
        self.assertEqual(Expensa.objects.count(), 24)

    def test_borrar_con_un_cupon_pagado(self):
        cargar()
        expensa = Expensa.objects.filter(pagada=False, unidad__titular__usuario__isnull=False).first()
        vecino = expensa.unidad.titular.usuario
        cupon = servicios.generar_cupon(expensa, vecino)
        servicios.pagar_cupon(cupon, vecino)
        self.assertEqual(CuponPago.objects.filter(estado=CuponPago.Estado.PAGADO).count(), 1)
        salida = cargar('--borrar')
        self.assertIn('Demo cargada', salida)
        self.assertFalse(CuponPago.objects.exists())
        self.assertEqual(Expensa.objects.count(), 24)
