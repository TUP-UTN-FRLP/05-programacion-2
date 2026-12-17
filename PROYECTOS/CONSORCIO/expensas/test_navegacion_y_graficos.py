"""Navegador de período (Gastos y Generar) y gráficos de anillo (servicios y páginas)."""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from propietarios.models import Propietario
from unidades.models import Unidad

from . import servicios
from .models import Expensa, Gasto

D = Decimal
CHART_JS = 'cdn.jsdelivr.net/npm/chart.js@4'


class StaffTestCase(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_user('jefe', is_staff=True))


# ---------------------------------------------------------------------------
# Navegador de período
# ---------------------------------------------------------------------------

class NavegacionServiciosTests(TestCase):
    def test_anterior_y_siguiente_cruzan_el_anio(self):
        self.assertEqual(servicios.periodo_anterior(1, 2027), (12, 2026))
        self.assertEqual(servicios.periodo_anterior(3, 2027), (2, 2027))
        self.assertEqual(servicios.periodo_siguiente(12, 2026), (1, 2027))

    def test_navegacion(self):
        nav = servicios.navegacion_de_periodo(1, 2027, hoy=date(2026, 12, 16))
        self.assertEqual(nav.actual.nombre, 'Enero 2027')
        self.assertEqual((nav.anterior.mes, nav.anterior.anio), (12, 2026))
        self.assertEqual((nav.siguiente.mes, nav.siguiente.anio), (2, 2027))
        self.assertEqual((nav.hoy.mes, nav.hoy.anio), (12, 2026))
        self.assertFalse(nav.es_hoy)
        self.assertTrue(servicios.navegacion_de_periodo(12, 2026, hoy=date(2026, 12, 16)).es_hoy)


class NavegadorEnPantallasTests(StaffTestCase):
    def link(self, ruta, mes, anio):
        return f'href="{ruta}?mes={mes}&amp;anio={anio}"'

    def test_flechas_con_aria_label_y_cambio_de_anio(self):
        for nombre in ('expensas:gastos', 'expensas:generar'):
            ruta = reverse(nombre)
            with self.subTest(pantalla=nombre):
                enero = self.client.get(ruta, {'mes': 1, 'anio': 2027})
                self.assertContains(enero, '<span class="navegador-periodo-actual">Enero 2027</span>')
                self.assertContains(enero, self.link(ruta, 12, 2026))          # enero -> diciembre anterior
                self.assertContains(enero, 'aria-label="Mes anterior: diciembre 2026"')
                self.assertContains(enero, self.link(ruta, 2, 2027))
                self.assertContains(enero, 'aria-label="Mes siguiente: febrero 2027"')

                diciembre = self.client.get(ruta, {'mes': 12, 'anio': 2026})
                self.assertContains(diciembre, self.link(ruta, 1, 2027))       # diciembre -> enero siguiente
                self.assertContains(diciembre, 'aria-label="Mes siguiente: enero 2027"')
                self.assertNotContains(diciembre, '2.02')                      # sin separador de miles

    def test_boton_hoy(self):
        hoy = timezone.localdate()
        ruta = reverse('expensas:gastos')
        otro = self.client.get(ruta, {'mes': 1, 'anio': 2000})
        self.assertContains(otro, self.link(ruta, hoy.month, hoy.year))
        self.assertContains(otro, '>Hoy</a>')
        self.assertNotContains(otro, 'aria-current="date"')
        actual = self.client.get(ruta)
        self.assertContains(actual, 'aria-current="date"')

    def test_selects_que_se_envian_solos_y_noscript(self):
        for nombre in ('expensas:gastos', 'expensas:generar'):
            with self.subTest(pantalla=nombre):
                respuesta = self.client.get(reverse(nombre), {'mes': 1, 'anio': 2027})
                self.assertContains(respuesta, 'data-autoenviar', count=2)
                self.assertContains(respuesta, '<option value="2027" selected>2027</option>', html=True)
                self.assertContains(respuesta, '<noscript><button type="submit" class="btn btn-outline-primary">Ver</button></noscript>', html=True)
                self.assertContains(respuesta, 'js/periodo.js')
                self.assertNotContains(respuesta, 'Ver período')
                self.assertNotContains(respuesta, 'Ver gastos del período')

    def test_al_elegir_con_los_selects_cambia_la_lista(self):
        Gasto.objects.create(mes=3, anio=2027, categoria='agua', monto=D('100'))
        respuesta = self.client.get(reverse('expensas:generar'), {'mes': '3', 'anio': '2027'})
        self.assertEqual(respuesta.context['periodo'], '03/2027')
        self.assertEqual(len(respuesta.context['gastos']), 1)


class CargarGastosDesdeElVacioTests(StaffTestCase):
    def test_estado_vacio_con_boton_de_cargar(self):
        url_nuevo = f"{reverse('expensas:gasto_crear')}?mes=6&amp;anio=2027"
        for nombre in ('expensas:gastos', 'expensas:generar'):
            with self.subTest(pantalla=nombre):
                respuesta = self.client.get(reverse(nombre), {'mes': 6, 'anio': 2027})
                self.assertContains(respuesta, 'Cargar gastos de 06/2027')
                self.assertContains(respuesta, f'href="{url_nuevo}"')

    def test_periodo_emitido_sin_boton(self):
        titular = Propietario.objects.create(nombre='Ana', dni='30111222', email='a@a.com')
        Unidad.objects.create(piso=0, depto='A', porcentaje=100, titular=titular)
        Gasto.objects.create(mes=2, anio=2027, categoria='agua', monto=D('100'))
        servicios.generar_expensas_del_mes(2, 2027)
        respuesta = self.client.get(reverse('expensas:gastos'), {'mes': 2, 'anio': 2027})
        self.assertTrue(respuesta.context['emitido'])
        self.assertNotContains(respuesta, 'Cargar gastos de')
        self.assertNotContains(respuesta, reverse('expensas:gasto_crear'))

    def test_nuevo_gasto_con_periodo_precargado_y_vuelta(self):
        url = reverse('expensas:gasto_crear') + '?mes=6&anio=2027'
        respuesta = self.client.get(url)
        self.assertEqual(respuesta.context['form'].initial, {'mes': 6, 'anio': 2027})
        self.assertContains(respuesta, '<option value="6" selected>Junio</option>', html=True)
        self.assertContains(respuesta, 'value="2027"')
        respuesta = self.client.post(url, {'mes': 6, 'anio': 2027, 'categoria': 'luz', 'descripcion': '',
                                           'monto': '2500.00'})
        self.assertRedirects(respuesta, reverse('expensas:gastos') + '?mes=6&anio=2027')
        self.assertTrue(Gasto.objects.filter(mes=6, anio=2027, categoria='luz').exists())


# ---------------------------------------------------------------------------
# Gráficos: servicios
# ---------------------------------------------------------------------------

class PorcentajesTests(TestCase):
    def test_suman_exactamente_100(self):
        for montos in ([1, 1, 1], [1, 2, 3, 4, 5, 6, 7], [D('0.01'), D('999.99')], [7, 7, 7, 7, 7, 7]):
            with self.subTest(montos=montos):
                porcentajes = servicios.porcentajes_que_suman_100([D(m) for m in montos])
                self.assertEqual(sum(porcentajes), D('100.0'))
                self.assertTrue(all(p == p.quantize(D('0.1')) for p in porcentajes))
        self.assertEqual(servicios.porcentajes_que_suman_100([D(1), D(1), D(1)]),
                         [D('33.4'), D('33.3'), D('33.3')])

    def test_sin_total(self):
        self.assertEqual(servicios.porcentajes_que_suman_100([D(0)]), [D('0.0')])


class GraficoPorCategoriaTests(TestCase):
    def grafico(self, pares):
        return servicios.grafico_por_categoria([(c, D(m)) for c, m in pares], 'Gastos de 01/2027')

    def test_top_5_y_el_resto_en_otros_ordenado(self):
        grafico = self.grafico([('Agua', 10), ('Luz', 20), ('Gas', 5), ('Seguro', 7), ('Sueldos', 40),
                                ('Limpieza', 3), ('Ascensor', 2)])
        etiquetas = [p.etiqueta for p in grafico.porciones]
        self.assertEqual(etiquetas, ['Sueldos', 'Luz', 'Agua', 'Seguro', 'Gas', 'Otros'])
        self.assertEqual(grafico.porciones[-1].monto, D('5.00'))              # Limpieza + Ascensor
        montos = [p.monto for p in grafico.porciones]
        self.assertEqual(montos, sorted(montos, reverse=True))
        self.assertEqual(sum(p.porcentaje for p in grafico.porciones), D('100.0'))
        self.assertEqual(grafico.porciones[-1].color, servicios.COLOR_OTROS)
        self.assertEqual(grafico.porciones[0].color, '#0f4c5c')
        self.assertEqual(grafico.porciones[1].color, '#e36414')

    def test_la_categoria_otros_se_junta_con_el_resto(self):
        grafico = self.grafico([('Otros', 30), ('Agua', 20), ('Luz', 15), ('Gas', 10), ('Seguro', 9),
                                ('Limpieza', 1)])
        etiquetas = [p.etiqueta for p in grafico.porciones]
        self.assertEqual(etiquetas.count('Otros'), 1)
        self.assertEqual(grafico.porciones[0].etiqueta, 'Otros')
        self.assertEqual(grafico.porciones[0].monto, D('31.00'))
        self.assertEqual(len(grafico.porciones), 5)

    def test_hasta_5_categorias_no_agrupa_y_suma_por_categoria(self):
        grafico = self.grafico([('Agua', 10), ('Agua', 5), ('Luz', 20), ('Gas', 0)])
        self.assertEqual([(p.etiqueta, p.monto) for p in grafico.porciones],
                         [('Luz', D('20.00')), ('Agua', D('15.00'))])        # sin el de $0

    def test_resumen_para_el_aria_label(self):
        grafico = self.grafico([('Sueldos', 40), ('Agua', 60)])
        self.assertEqual(grafico.resumen, 'Gastos de 01/2027: Agua 60,0 %, Sueldos 40,0 %.')

    def test_sin_montos_no_hay_grafico(self):
        self.assertIsNone(self.grafico([]))
        self.assertIsNone(self.grafico([('Agua', 0)]))

    def test_datos_para_el_js(self):
        datos = self.grafico([('Agua', '1500.5'), ('Luz', '500')]).datos()
        self.assertEqual(datos, {
            'etiquetas': ['Agua', 'Luz'], 'montos': ['1500.50', '500.00'],
            'porcentajes': ['75.0', '25.0'], 'colores': ['#0f4c5c', '#e36414'],
        })


class GraficosDeLasPantallasServiciosTests(TestCase):
    def setUp(self):
        titular = Propietario.objects.create(nombre='Ana', dni='30111222', email='a@a.com')
        self.unidad = Unidad.objects.create(piso=0, depto='A', porcentaje=40, titular=titular)
        Unidad.objects.create(piso=0, depto='B', porcentaje=60, titular=titular)

    def test_gastos_del_periodo(self):
        gastos = [Gasto(mes=1, anio=2027, categoria='sueldos', monto=D('400')),
                  Gasto(mes=1, anio=2027, categoria='agua', monto=D('600'))]
        grafico = servicios.grafico_gastos_del_periodo(gastos, 1, 2027)
        self.assertEqual(grafico.resumen, 'Gastos de 01/2027: Agua 60,0 %, Sueldos 40,0 %.')
        self.assertIsNone(servicios.grafico_gastos_del_periodo([], 1, 2027))

    def test_expensa_con_y_sin_detalle(self):
        Gasto.objects.create(mes=1, anio=2027, categoria='agua', monto=D('1000'))
        Gasto.objects.create(mes=1, anio=2027, categoria='sueldos', monto=D('3000'))
        servicios.generar_expensas_del_mes(1, 2027)
        expensa = Expensa.objects.get(unidad=self.unidad, mes=1, anio=2027)
        grafico = servicios.grafico_de_expensa(expensa, servicios.detalle_de_expensa(expensa))
        self.assertEqual([(p.etiqueta, p.monto) for p in grafico.porciones],
                         [('Sueldos', D('1200.00')), ('Agua', D('400.00'))])  # el 40 % de cada gasto
        self.assertIn('Expensa 01/2027 de la unidad', grafico.resumen)

        a_mano = Expensa.objects.create(unidad=self.unidad, mes=2, anio=2027, monto=D('500'))
        self.assertIsNone(servicios.grafico_de_expensa(a_mano, servicios.detalle_de_expensa(a_mano)))

    def test_cobranza(self):
        resumen = SimpleNamespace(mes=1, anio=2027, emitido_mes=D('8.00'), cobrado_mes=D('3.00'),
                                  porcentaje_cobrado=D('37.5'))
        grafico = servicios.grafico_cobranza(resumen)
        self.assertEqual([(p.etiqueta, p.monto, p.porcentaje, p.color) for p in grafico.porciones], [
            ('Cobrado', D('3.00'), D('37.5'), '#2a9d8f'),
            ('Pendiente', D('5.00'), D('62.5'), servicios.COLOR_PENDIENTE),
        ])
        self.assertEqual(grafico.centro, '37,5 %')
        self.assertEqual(grafico.resumen, 'Cobranza de 01/2027: Cobrado 37,5 %, Pendiente 62,5 %.')
        resumen.porcentaje_cobrado = None
        self.assertIsNone(servicios.grafico_cobranza(resumen))


# ---------------------------------------------------------------------------
# Gráficos: en qué páginas aparecen
# ---------------------------------------------------------------------------

class GraficosEnPaginasTests(TestCase):
    def setUp(self):
        self.user_ana = User.objects.create_user('ana', password='x')
        titular = Propietario.objects.create(nombre='Ana', dni='30111222', email='a@a.com', usuario=self.user_ana)
        self.unidad = Unidad.objects.create(piso=0, depto='A', porcentaje=100, titular=titular)
        self.staff = User.objects.create_user('jefe', is_staff=True)

    def assert_grafico(self, respuesta, id_grafico, hay=True):
        verificar = self.assertContains if hay else self.assertNotContains
        verificar(respuesta, f'<canvas id="grafico-{id_grafico}"')
        verificar(respuesta, f'<script id="datos-{id_grafico}" type="application/json">')
        verificar(respuesta, CHART_JS)
        verificar(respuesta, 'js/graficos.js')

    def test_panel(self):
        self.client.force_login(self.staff)
        sin = self.client.get(reverse('inicio'))
        self.assert_grafico(sin, 'cobranza', hay=False)
        self.assertContains(sin, 'Sin expensas este mes')

        hoy = timezone.localdate()
        Expensa.objects.create(unidad=self.unidad, mes=hoy.month, anio=hoy.year, monto=D('800'),
                               pagada=True, fecha_pago=hoy)
        con = self.client.get(reverse('inicio'))
        self.assert_grafico(con, 'cobranza')
        self.assertContains(con, 'aria-label="Cobranza de')
        self.assertContains(con, 'role="img"')
        self.assertContains(con, '100,0 %')

    def test_gastos(self):
        self.client.force_login(self.staff)
        sin = self.client.get(reverse('expensas:gastos'), {'mes': 1, 'anio': 2027})
        self.assert_grafico(sin, 'gastos', hay=False)
        self.assertContains(sin, 'Sin gastos para graficar')
        self.assertContains(sin, 'js/periodo.js')                # el navegador sí

        Gasto.objects.create(mes=1, anio=2027, categoria='sueldos', monto=D('400'))
        Gasto.objects.create(mes=1, anio=2027, categoria='agua', monto=D('600'))
        con = self.client.get(reverse('expensas:gastos'), {'mes': 1, 'anio': 2027})
        self.assert_grafico(con, 'gastos')
        self.assertContains(con, '¿En qué se gastó?')
        self.assertContains(con, 'aria-label="Gastos de 01/2027: Agua 60,0 %, Sueldos 40,0 %."')
        # Leyenda escrita: categoría, monto y %.
        self.assertContains(con, '<span class="grafico-etiqueta">Agua</span>', html=True)
        self.assertContains(con, '<span class="grafico-monto">$600,00</span>', html=True)
        self.assertContains(con, '<span class="grafico-porcentaje">60,0 %</span>', html=True)

    def test_generar_no_tiene_grafico(self):
        self.client.force_login(self.staff)
        self.assert_grafico(self.client.get(reverse('expensas:generar')), 'gastos', hay=False)

    def test_detalle_de_expensa_en_administracion_y_portal(self):
        Gasto.objects.create(mes=1, anio=2027, categoria='agua', monto=D('1000'))
        servicios.generar_expensas_del_mes(1, 2027)
        con_detalle = Expensa.objects.get(mes=1, anio=2027)
        a_mano = Expensa.objects.create(unidad=self.unidad, mes=2, anio=2027, monto=D('500'))

        pantallas = (
            (self.staff, 'expensas:detalle', 'A qué va esta expensa'),
            (self.user_ana, 'portal:mi_expensa', 'A qué va tu expensa'),
        )
        for usuario, nombre, titulo in pantallas:
            self.client.force_login(usuario)
            with self.subTest(pantalla=nombre):
                con = self.client.get(reverse(nombre, args=[con_detalle.pk]))
                self.assert_grafico(con, 'expensa')
                self.assertContains(con, titulo)
                sin = self.client.get(reverse(nombre, args=[a_mano.pk]))
                self.assert_grafico(sin, 'expensa', hay=False)
                self.assertNotContains(sin, titulo)

    def test_la_leyenda_no_escapa_mal_el_json(self):
        Gasto.objects.create(mes=1, anio=2027, categoria='otros', descripcion='<b>Portón</b>', monto=D('10'))
        self.client.force_login(self.staff)
        respuesta = self.client.get(reverse('expensas:gastos'), {'mes': 1, 'anio': 2027})
        self.assertContains(respuesta, '"etiquetas": ["Otros"]')
        self.assertNotContains(respuesta, '<b>Portón</b>')
