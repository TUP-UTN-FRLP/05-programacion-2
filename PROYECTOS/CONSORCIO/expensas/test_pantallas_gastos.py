from decimal import Decimal

from django.contrib.auth.models import User
from django.db import connection
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from inquilinos import servicios as servicios_inquilinos
from inquilinos.models import Inquilino
from propietarios.models import Propietario
from unidades.models import Unidad

from . import servicios
from .models import Expensa, Gasto

CLAVE = 'clave-segura-123'
HTML_PELIGROSO = '<b>Portón & "reja"</b>'


class RolesTestCase(TestCase):
    """
    Un usuario por rol:
    - Ana, titular del 1° A (alquilado a Gastón, inquilino activo).
    - Beto, titular del 7° Z.
    - Hugo, ex inquilino del 7° Z, dado de baja por Beto (su usuario queda inactivo).
    - jefe, staff.
    Gastos de 03/2026 y la expensa del 1° A generada con detalle; una del 7° Z cargada a mano.
    """

    def setUp(self):
        self.user_ana = User.objects.create_user('ana', password=CLAVE)
        self.user_beto = User.objects.create_user('beto', password=CLAVE)
        self.user_gaston = User.objects.create_user('gaston', password=CLAVE)
        self.user_hugo = User.objects.create_user('hugo', password=CLAVE)
        self.staff = User.objects.create_user('jefe', password=CLAVE, is_staff=True)
        ana = Propietario.objects.create(nombre='Ana García', dni='30111222', email='ana@mail.com',
                                         usuario=self.user_ana)
        beto = Propietario.objects.create(nombre='Beto Ruiz', dni='28333444', email='beto@mail.com',
                                          usuario=self.user_beto)
        self.u_ana = Unidad.objects.create(piso=1, depto='A', porcentaje=Decimal('33.33'), titular=ana)
        self.u_beto = Unidad.objects.create(piso=7, depto='Z', porcentaje=Decimal('66.67'), titular=beto)
        Inquilino.objects.create(usuario=self.user_gaston, unidad=self.u_ana, nombre='Gastón Ríos',
                                 dni='33444555', email='gaston@mail.com', telefono='221 555-0101')
        hugo = Inquilino.objects.create(usuario=self.user_hugo, unidad=self.u_beto, nombre='Hugo Paz',
                                        dni='35666777', email='hugo@mail.com')
        servicios_inquilinos.dar_de_baja_inquilino(hugo, self.user_beto)

        self.agua = Gasto.objects.create(mes=3, anio=2026, categoria='agua', monto=Decimal('1000.01'))
        self.otros = Gasto.objects.create(mes=3, anio=2026, categoria='otros', monto=Decimal('500'),
                                          descripcion=HTML_PELIGROSO)
        # Solo el 1° A: el 7° Z ya tiene la manual de 03/2026 y se saltea.
        self.manual = Expensa.objects.create(unidad=self.u_beto, mes=3, anio=2026, monto=Decimal('777'))
        servicios.generar_expensas_del_mes(3, 2026)
        self.con_detalle = self.u_ana.expensas.get(mes=3, anio=2026)
        self.gasto_abierto = Gasto.objects.create(mes=4, anio=2026, categoria='luz', monto=Decimal('200'))

    def mensajes(self, respuesta):
        return [str(m) for m in respuesta.context['messages']]


class PermisosGastosTests(RolesTestCase):
    def urls(self):
        g = self.gasto_abierto.pk
        return [
            reverse('expensas:gastos'), reverse('expensas:gasto_crear'),
            reverse('expensas:gasto_editar', args=[g]), reverse('expensas:gasto_eliminar', args=[g]),
        ]

    def datos(self):
        return {'mes': 4, 'anio': 2026, 'categoria': 'gas', 'descripcion': '', 'monto': '1'}

    def test_anonimo_va_al_login(self):
        for url in self.urls():
            with self.subTest(url=url):
                self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}")
        self.client.post(reverse('expensas:gasto_crear'), self.datos())
        self.client.post(reverse('expensas:gasto_eliminar', args=[self.gasto_abierto.pk]))
        self.assertEqual(Gasto.objects.count(), 3)

    def test_vecinos_reciben_403(self):
        for usuario in (self.user_ana, self.user_beto, self.user_gaston):
            self.client.force_login(usuario)
            for url in self.urls():
                with self.subTest(usuario=usuario.username, url=url):
                    self.assertEqual(self.client.get(url).status_code, 403)
            self.assertEqual(self.client.post(reverse('expensas:gasto_crear'), self.datos()).status_code, 403)
            self.assertEqual(self.client.post(
                reverse('expensas:gasto_eliminar', args=[self.gasto_abierto.pk])).status_code, 403)
        self.assertEqual(Gasto.objects.count(), 3)

    def test_inquilino_dado_de_baja_no_tiene_sesion(self):
        self.client.force_login(self.user_hugo)          # usuario inactivo: Django no lo autentica
        for url in self.urls():
            with self.subTest(url=url):
                self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}")

    def test_staff_entra(self):
        self.client.force_login(self.staff)
        for url in self.urls():
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_menu_tiene_gastos_solo_para_staff(self):
        self.client.force_login(self.staff)
        self.assertContains(self.client.get(reverse('inicio')), reverse('expensas:gastos'))
        self.client.force_login(self.user_ana)
        self.assertNotContains(self.client.get(reverse('portal:mi_cuenta')), reverse('expensas:gastos'))


class PantallaGastosTests(RolesTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.staff)

    def lista(self, mes, anio):
        return self.client.get(reverse('expensas:gastos'), {'mes': mes, 'anio': anio})

    def test_lista_por_periodo_con_total(self):
        respuesta = self.lista(4, 2026)
        self.assertEqual(respuesta.context['gastos'], [self.gasto_abierto])
        self.assertEqual(respuesta.context['total'], Decimal('200.00'))
        self.assertContains(respuesta, '$200,00')
        self.assertContains(respuesta, reverse('expensas:gasto_editar', args=[self.gasto_abierto.pk]))

    def test_sin_periodo_muestra_el_mes_actual(self):
        hoy = timezone.localdate()
        respuesta = self.client.get(reverse('expensas:gastos'))
        self.assertEqual((respuesta.context['mes'], respuesta.context['anio']), (hoy.month, hoy.year))

    def test_periodo_invalido_no_rompe(self):
        self.assertEqual(self.client.get(reverse('expensas:gastos'), {'mes': 'x', 'anio': '-1'}).status_code, 200)

    def test_descripciones_escapadas(self):
        respuesta = self.lista(3, 2026)
        self.assertContains(respuesta, 'Otros — &lt;b&gt;Portón &amp; &quot;reja&quot;&lt;/b&gt;')
        self.assertNotContains(respuesta, '<b>Portón')

    def test_periodo_emitido_avisa_y_sugiere_el_mes_siguiente(self):
        respuesta = self.lista(3, 2026)
        self.assertTrue(respuesta.context['emitido'])
        self.assertContains(respuesta, 'ya se generaron')
        self.assertContains(respuesta, 'cargalo en el período siguiente')
        self.assertContains(respuesta, '04/2026')
        self.assertNotContains(respuesta, reverse('expensas:gasto_editar', args=[self.agua.pk]))
        self.assertNotContains(respuesta, reverse('expensas:gasto_eliminar', args=[self.agua.pk]))
        self.assertNotContains(respuesta, reverse('expensas:gasto_crear'))

    def test_diciembre_sugiere_enero_del_anio_siguiente(self):
        Gasto.objects.create(mes=12, anio=2026, categoria='agua', monto=1)
        servicios.generar_expensas_del_mes(12, 2026)
        self.assertContains(self.lista(12, 2026), '01/2027')

    def test_formulario_categoria_es_desplegable_y_marca_otros(self):
        respuesta = self.client.get(reverse('expensas:gasto_crear'), {'mes': 5, 'anio': 2026})
        self.assertContains(respuesta, '<select name="categoria"')
        self.assertContains(respuesta, 'id="categoria-otros"')
        self.assertEqual(respuesta.context['form'].initial['mes'], 5)

    def test_alta(self):
        respuesta = self.client.post(reverse('expensas:gasto_crear'), {
            'mes': 4, 'anio': 2026, 'categoria': 'otros', 'descripcion': 'Reparación del portón', 'monto': '1234.56',
        })
        self.assertRedirects(respuesta, reverse('expensas:gastos') + '?mes=4&anio=2026')
        self.assertTrue(Gasto.objects.filter(descripcion='Reparación del portón', monto=Decimal('1234.56')).exists())

    def test_alta_otros_sin_descripcion_falla(self):
        respuesta = self.client.post(reverse('expensas:gasto_crear'), {
            'mes': 4, 'anio': 2026, 'categoria': 'otros', 'descripcion': '  ', 'monto': '10',
        })
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('descripcion', respuesta.context['form'].errors)
        self.assertEqual(Gasto.objects.count(), 3)

    def test_alta_con_monto_cero_o_negativo_falla(self):
        for monto in ('0', '-5'):
            with self.subTest(monto=monto):
                respuesta = self.client.post(reverse('expensas:gasto_crear'), {
                    'mes': 4, 'anio': 2026, 'categoria': 'agua', 'descripcion': '', 'monto': monto,
                })
                self.assertIn('monto', respuesta.context['form'].errors)
        self.assertEqual(Gasto.objects.count(), 3)

    def test_alta_en_periodo_emitido_falla_con_mensaje(self):
        respuesta = self.client.post(reverse('expensas:gasto_crear'), {
            'mes': 3, 'anio': 2026, 'categoria': 'agua', 'descripcion': '', 'monto': '10',
        })
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('ya se generaron', respuesta.context['form'].non_field_errors()[0])
        self.assertEqual(Gasto.objects.filter(mes=3).count(), 2)

    def test_edicion(self):
        url = reverse('expensas:gasto_editar', args=[self.gasto_abierto.pk])
        self.client.post(url, {'mes': 4, 'anio': 2026, 'categoria': 'luz', 'descripcion': '', 'monto': '250'})
        self.gasto_abierto.refresh_from_db()
        self.assertEqual(self.gasto_abierto.monto, Decimal('250'))

    def test_edicion_hacia_un_periodo_emitido_falla(self):
        url = reverse('expensas:gasto_editar', args=[self.gasto_abierto.pk])
        respuesta = self.client.post(url, {'mes': 3, 'anio': 2026, 'categoria': 'luz', 'descripcion': '', 'monto': '1'})
        self.assertEqual(respuesta.status_code, 200)
        self.gasto_abierto.refresh_from_db()
        self.assertEqual(self.gasto_abierto.mes, 4)

    def test_editar_o_eliminar_en_periodo_emitido_redirige_con_mensaje(self):
        datos = {'mes': 5, 'anio': 2026, 'categoria': 'agua', 'descripcion': '', 'monto': '1'}
        for accion in ('gasto_editar', 'gasto_eliminar'):
            url = reverse(f'expensas:{accion}', args=[self.agua.pk])
            for metodo in (self.client.get, self.client.post):
                with self.subTest(accion=accion, metodo=metodo.__name__):
                    respuesta = metodo(url, datos, follow=True)
                    self.assertRedirects(respuesta, reverse('expensas:gastos') + '?mes=3&anio=2026')
                    self.assertIn('ya se generaron', self.mensajes(respuesta)[0])
        self.agua.refresh_from_db()
        self.assertEqual((self.agua.mes, self.agua.monto), (3, Decimal('1000.01')))

    def test_baja_pide_confirmacion_y_borra_por_post(self):
        url = reverse('expensas:gasto_eliminar', args=[self.gasto_abierto.pk])
        respuesta = self.client.get(url)
        self.assertContains(respuesta, '¿Seguro que querés eliminar el gasto')
        self.assertTrue(Gasto.objects.filter(pk=self.gasto_abierto.pk).exists())
        self.client.post(url)
        self.assertFalse(Gasto.objects.filter(pk=self.gasto_abierto.pk).exists())

    def test_post_sin_csrf_es_rechazado(self):
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.staff)
        respuesta = cliente.post(reverse('expensas:gasto_eliminar', args=[self.gasto_abierto.pk]))
        self.assertEqual(respuesta.status_code, 403)
        self.assertTrue(Gasto.objects.filter(pk=self.gasto_abierto.pk).exists())


class PantallaGenerarTests(RolesTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.staff)
        self.url = reverse('expensas:generar')

    def test_muestra_los_gastos_y_el_total_del_periodo_elegido(self):
        respuesta = self.client.get(self.url, {'mes': 3, 'anio': 2026})
        self.assertEqual(respuesta.context['gastos'], [self.agua, self.otros])
        self.assertEqual(respuesta.context['total_gastos'], Decimal('1500.01'))
        self.assertContains(respuesta, '$1.500,01')
        self.assertContains(respuesta, 'value="3"')     # el período viaja oculto en el POST
        self.assertContains(respuesta, '&lt;b&gt;Portón')

    def test_sin_gastos_avisa_y_el_post_no_crea_nada(self):
        respuesta = self.client.get(self.url, {'mes': 6, 'anio': 2026})
        self.assertContains(respuesta, 'No hay gastos cargados en este período')
        antes = Expensa.objects.count()
        respuesta = self.client.post(self.url, {'mes': 6, 'anio': 2026})
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'No hay gastos cargados para 06/2026')
        self.assertEqual(Expensa.objects.count(), antes)

    def test_post_genera_con_detalle(self):
        respuesta = self.client.post(self.url, {'mes': 4, 'anio': 2026})
        self.assertRedirects(respuesta, reverse('expensas:lista'))
        for expensa in Expensa.objects.filter(mes=4, anio=2026):
            self.assertEqual(sum(i.monto for i in expensa.items.all()), expensa.monto)


class DetalleEnPantallaTests(RolesTestCase):
    def test_administracion_muestra_la_tabla(self):
        self.client.force_login(self.staff)
        respuesta = self.client.get(reverse('expensas:detalle', args=[self.con_detalle.pk]))
        self.assertContains(respuesta, 'Detalle de gastos')
        self.assertContains(respuesta, 'Total del edificio')
        self.assertContains(respuesta, 'Porcentaje aplicado a la unidad: 33,33%')
        self.assertContains(respuesta, '&lt;b&gt;Portón &amp; &quot;reja&quot;&lt;/b&gt;')
        self.assertNotContains(respuesta, '<b>Portón')
        self.assertNotContains(respuesta, reverse('expensas:editar', args=[self.con_detalle.pk]))

    def test_administracion_sin_detalle(self):
        self.client.force_login(self.staff)
        respuesta = self.client.get(reverse('expensas:detalle', args=[self.manual.pk]))
        self.assertContains(respuesta, 'Esta expensa no tiene detalle de gastos')
        self.assertNotContains(respuesta, 'Porcentaje')
        self.assertContains(respuesta, reverse('expensas:editar', args=[self.manual.pk]))

    def test_portal_muestra_la_tabla(self):
        self.client.force_login(self.user_gaston)
        respuesta = self.client.get(reverse('portal:mi_expensa', args=[self.con_detalle.pk]))
        self.assertContains(respuesta, 'Total del edificio')
        self.assertContains(respuesta, '&lt;b&gt;Portón')
        self.assertNotContains(respuesta, '<b>Portón')

    def test_portal_sin_detalle(self):
        self.client.force_login(self.user_beto)
        respuesta = self.client.get(reverse('portal:mi_expensa', args=[self.manual.pk]))
        self.assertContains(respuesta, 'Esta expensa no tiene detalle de gastos')
        self.assertNotContains(respuesta, 'Porcentaje')

    def test_editar_una_con_detalle_redirige_y_no_cambia(self):
        self.client.force_login(self.staff)
        url = reverse('expensas:editar', args=[self.con_detalle.pk])
        for metodo in (self.client.get, self.client.post):
            with self.subTest(metodo=metodo.__name__):
                respuesta = metodo(url, {'unidad': self.u_ana.pk, 'mes': 3, 'anio': 2026, 'monto': '1'}, follow=True)
                self.assertRedirects(respuesta, reverse('expensas:detalle', args=[self.con_detalle.pk]))
                self.assertIn('detalle de gastos', self.mensajes(respuesta)[0])
        monto = self.con_detalle.monto
        self.con_detalle.refresh_from_db()
        self.assertEqual(self.con_detalle.monto, monto)

    def test_listado_oculta_editar_en_las_con_detalle(self):
        self.client.force_login(self.staff)
        respuesta = self.client.get(reverse('expensas:lista'))
        self.assertNotContains(respuesta, reverse('expensas:editar', args=[self.con_detalle.pk]))
        self.assertContains(respuesta, reverse('expensas:editar', args=[self.manual.pk]))

    def test_listado_sin_consultas_por_fila(self):
        self.client.force_login(self.staff)
        url = reverse('expensas:lista')
        with CaptureQueriesContext(connection) as pocas:
            self.client.get(url)
        for mes in (5, 6, 7):
            Gasto.objects.create(mes=mes, anio=2026, categoria='agua', monto=100)
            servicios.generar_expensas_del_mes(mes, 2026)
        with CaptureQueriesContext(connection) as muchas:
            self.client.get(url)
        self.assertEqual(len(pocas), len(muchas))


class ExpensaPagadaEnPantallaTests(RolesTestCase):
    def test_pagada_con_detalle_no_se_edita_ni_borra_por_post(self):
        servicios.registrar_pago(self.con_detalle)
        self.client.force_login(self.staff)
        for accion in ('editar', 'eliminar'):
            with self.subTest(accion=accion):
                self.client.post(reverse(f'expensas:{accion}', args=[self.con_detalle.pk]),
                                 {'unidad': self.u_ana.pk, 'mes': 3, 'anio': 2026, 'monto': '1'})
        self.con_detalle.refresh_from_db()
        self.assertTrue(self.con_detalle.pagada)
        self.assertEqual(self.con_detalle.fecha_pago, timezone.localdate())
        self.assertTrue(self.con_detalle.items.exists())
