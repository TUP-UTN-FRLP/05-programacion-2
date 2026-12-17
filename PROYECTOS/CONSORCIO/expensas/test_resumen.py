from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from propietarios.models import Propietario
from unidades.models import Unidad

from .models import Expensa
from .servicios import resumen_general

HOY = date(2026, 12, 12)


class ResumenGeneralTests(TestCase):
    def setUp(self):
        titular = Propietario.objects.create(nombre='Ana', dni='30111222', email='a@a.com')
        self.u1 = Unidad.objects.create(piso=0, depto='A', porcentaje=40, titular=titular)
        self.u2 = Unidad.objects.create(piso=1, depto='A', porcentaje=30, titular=titular)
        self.u3 = Unidad.objects.create(piso=2, depto='A', porcentaje=30, titular=titular)

    def expensa(self, unidad, mes, anio, monto, pagada=False):
        return Expensa.objects.create(
            unidad=unidad, mes=mes, anio=anio, monto=Decimal(monto),
            pagada=pagada, fecha_pago=date(2026, 1, 1) if pagada else None,
        )

    def test_sin_expensas(self):
        resumen = resumen_general(HOY)
        self.assertEqual(resumen.deuda_total, 0)
        self.assertIsNone(resumen.porcentaje_cobrado)
        self.assertEqual(resumen.cantidad_impagas, 0)
        self.assertEqual((resumen.unidades_al_dia, resumen.total_unidades), (3, 3))
        self.assertEqual(resumen.impagas_antiguas, [])

    def test_deuda_total_suma_impagas_de_todos_los_periodos(self):
        self.expensa(self.u1, 10, 2026, '100')
        self.expensa(self.u1, 12, 2026, '50.50')
        self.expensa(self.u2, 12, 2026, '999', pagada=True)
        resumen = resumen_general(HOY)
        self.assertEqual(resumen.deuda_total, Decimal('150.50'))
        self.assertEqual(resumen.cantidad_impagas, 2)

    def test_porcentaje_cobrado_es_por_monto_y_solo_del_mes(self):
        self.expensa(self.u1, 12, 2026, '300', pagada=True)
        self.expensa(self.u2, 12, 2026, '100')
        self.expensa(self.u3, 11, 2026, '5000')  # otro mes: no cuenta
        resumen = resumen_general(HOY)
        self.assertEqual(resumen.emitido_mes, Decimal('400'))
        self.assertEqual(resumen.cobrado_mes, Decimal('300'))
        self.assertEqual(resumen.porcentaje_cobrado, Decimal('75.0'))

    def test_porcentaje_cobrado_cero_si_nadie_pago(self):
        self.expensa(self.u1, 12, 2026, '100')
        self.assertEqual(resumen_general(HOY).porcentaje_cobrado, Decimal('0'))

    def test_porcentaje_cobrado_redondea_a_un_decimal(self):
        self.expensa(self.u1, 12, 2026, '100', pagada=True)
        self.expensa(self.u2, 12, 2026, '100')
        self.expensa(self.u3, 12, 2026, '100')
        self.assertEqual(resumen_general(HOY).porcentaje_cobrado, Decimal('33.3'))

    def test_mismo_mes_de_otro_anio_no_cuenta(self):
        self.expensa(self.u1, 12, 2025, '100', pagada=True)
        self.assertIsNone(resumen_general(HOY).porcentaje_cobrado)

    def test_unidad_con_deuda_vieja_no_esta_al_dia(self):
        self.expensa(self.u1, 1, 2026, '100')
        self.expensa(self.u1, 2, 2026, '100')  # dos impagas: cuenta como una unidad
        self.expensa(self.u2, 12, 2026, '100', pagada=True)
        resumen = resumen_general(HOY)
        self.assertEqual((resumen.unidades_al_dia, resumen.total_unidades), (2, 3))

    def test_impagas_antiguas_ordenadas_y_limitadas_a_5(self):
        for mes in range(1, 8):
            self.expensa(self.u1, mes, 2026, '10')
        self.expensa(self.u2, 1, 2025, '10')
        self.expensa(self.u3, 1, 2024, '10', pagada=True)  # pagada: no aparece
        antiguas = resumen_general(HOY).impagas_antiguas
        self.assertEqual(len(antiguas), 5)
        self.assertEqual(
            [e.periodo for e in antiguas],
            ['01/2025', '01/2026', '02/2026', '03/2026', '04/2026'],
        )

    def test_sin_fecha_usa_la_de_hoy(self):
        resumen = resumen_general()
        self.assertIsNotNone(resumen.mes)
        self.assertGreaterEqual(resumen.anio, 2026)


class PanelInicioTests(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create(username='operador', is_staff=True))
        titular = Propietario.objects.create(nombre='Ana', dni='30111222', email='a@a.com')
        self.unidad = Unidad.objects.create(piso=0, depto='A', porcentaje=100, titular=titular)

    def test_inicio_usa_resumen_general(self):
        respuesta = self.client.get(reverse('inicio'))
        self.assertIn('resumen', respuesta.context)
        self.assertContains(respuesta, 'Sin expensas este mes')
        self.assertContains(respuesta, 'No hay expensas impagas')

    def test_grafico_de_cobranza_usa_punto_decimal(self):
        # Antes era una barra de progreso (style="width: 37.5%"); ahora es el anillo:
        # los datos para el JS van con punto y el texto, con coma.
        hoy = timezone.localdate()
        Expensa.objects.create(unidad=self.unidad, mes=hoy.month, anio=hoy.year, monto=3,
                               pagada=True, fecha_pago=hoy)
        Expensa.objects.create(unidad=self.unidad, mes=hoy.month, anio=hoy.year - 1, monto=1)
        segunda = Unidad.objects.create(piso=1, depto='A', porcentaje=0,
                                        titular=self.unidad.titular)
        Expensa.objects.create(unidad=segunda, mes=hoy.month, anio=hoy.year, monto=5)
        respuesta = self.client.get(reverse('inicio'))
        datos = respuesta.context['grafico'].datos()               # 3 de 8
        self.assertEqual(datos['porcentajes'], ['37.5', '62.5'])
        self.assertContains(respuesta, '"porcentajes": ["37.5", "62.5"]')
        self.assertContains(respuesta, '<span class="grafico-anillo-centro" aria-hidden="true">37,5 %</span>')
        self.assertContains(respuesta, '37,5%')                  # el KPI de arriba, con coma


class SumarMontosTests(TestCase):
    def test_siempre_con_dos_decimales(self):
        from .servicios import sumar_montos
        self.assertEqual(str(sumar_montos(Expensa.objects.none())), '0.00')
        titular = Propietario.objects.create(nombre='Ana', dni='30111222', email='a@a.com')
        unidad = Unidad.objects.create(piso=0, depto='A', porcentaje=50, titular=titular)
        Expensa.objects.create(unidad=unidad, mes=1, anio=2026, monto=1000)
        self.assertEqual(str(sumar_montos(Expensa.objects.all())), '1000.00')
