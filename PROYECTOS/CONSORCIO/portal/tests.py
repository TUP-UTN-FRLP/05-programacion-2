from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from expensas.models import Expensa, Gasto
from propietarios.models import Propietario
from unidades.models import Unidad

CLAVE = 'clave-segura-123'


class PortalTestCase(TestCase):
    """Dos vecinos (Ana y Beto) con sus unidades y expensas, un staff y un usuario sin rol."""

    def setUp(self):
        self.user_ana = User.objects.create_user('ana', password=CLAVE)
        self.user_beto = User.objects.create_user('beto', password=CLAVE)
        self.staff = User.objects.create_user('jefe', password=CLAVE, is_staff=True)
        self.sin_rol = User.objects.create_user('nadie', password=CLAVE)

        self.ana = Propietario.objects.create(nombre='Ana García', dni='30111222',
                                              email='a@a.com', usuario=self.user_ana)
        self.beto = Propietario.objects.create(nombre='Beto Ruiz', dni='28333444',
                                               email='b@b.com', usuario=self.user_beto)
        self.u_ana = Unidad.objects.create(piso=1, depto='A', porcentaje=40, titular=self.ana)
        self.u_beto = Unidad.objects.create(piso=7, depto='Z', porcentaje=60, titular=self.beto)

        self.ana_impaga = Expensa.objects.create(unidad=self.u_ana, mes=11, anio=2026,
                                                 monto=Decimal('1500.50'))
        self.ana_pagada = Expensa.objects.create(unidad=self.u_ana, mes=10, anio=2026, monto=1000,
                                                 pagada=True, fecha_pago=date(2026, 10, 10))
        self.beto_impaga = Expensa.objects.create(unidad=self.u_beto, mes=11, anio=2026,
                                                  monto=Decimal('98765.43'))


class LoginPorRolTests(PortalTestCase):
    def login(self, usuario, next_url=None):
        url = reverse('login') + (f'?next={next_url}' if next_url else '')
        datos = {'username': usuario, 'password': CLAVE}
        if next_url:
            datos['next'] = next_url
        return self.client.post(url, datos)

    def test_staff_va_al_panel(self):
        self.assertRedirects(self.login('jefe'), reverse('inicio'))

    def test_propietario_va_a_mi_cuenta(self):
        self.assertRedirects(self.login('ana'), reverse('portal:mi_cuenta'))

    def test_usuario_sin_rol_no_inicia_sesion(self):
        respuesta = self.login('nadie')
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'no tiene acceso al sistema')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_propietario_no_vuelve_a_un_next_de_administracion(self):
        respuesta = self.login('ana', next_url=reverse('propietarios:lista'))
        self.assertRedirects(respuesta, reverse('portal:mi_cuenta'))

    def test_propietario_si_vuelve_a_un_next_de_su_portal(self):
        destino = reverse('portal:mis_expensas')
        self.assertRedirects(self.login('ana', next_url=destino), destino)

    def test_propietario_logueado_que_abre_el_login_va_a_mi_cuenta(self):
        self.client.force_login(self.user_ana)
        self.assertRedirects(self.client.get(reverse('login')), reverse('portal:mi_cuenta'))

    def test_raiz_del_sitio_lleva_al_propietario_a_mi_cuenta(self):
        self.client.force_login(self.user_ana)
        self.assertRedirects(self.client.get(reverse('inicio')), reverse('portal:mi_cuenta'))


class SoloLoSuyoTests(PortalTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.user_ana)

    def test_mi_cuenta_muestra_sus_unidades_y_su_deuda(self):
        respuesta = self.client.get(reverse('portal:mi_cuenta'))
        self.assertEqual(respuesta.context['deuda_total'], Decimal('1500.50'))
        self.assertEqual(respuesta.context['cantidad_impagas'], 1)
        self.assertEqual(respuesta.context['unidades'], [self.u_ana])
        self.assertContains(respuesta, '$1.500,50')
        self.assertNotContains(respuesta, '7° Z')          # la unidad de Beto
        self.assertNotContains(respuesta, '98.765,43')     # la expensa de Beto

    def test_mis_expensas_lista_solo_las_suyas(self):
        respuesta = self.client.get(reverse('portal:mis_expensas'))
        self.assertEqual(set(respuesta.context['expensas']), {self.ana_impaga, self.ana_pagada})

    def test_filtro_impagas_y_pagadas(self):
        impagas = self.client.get(reverse('portal:mis_expensas') + '?estado=impagas')
        pagadas = self.client.get(reverse('portal:mis_expensas') + '?estado=pagadas')
        self.assertEqual(list(impagas.context['expensas']), [self.ana_impaga])
        self.assertEqual(list(pagadas.context['expensas']), [self.ana_pagada])

    def test_detalle_de_una_expensa_propia(self):
        respuesta = self.client.get(reverse('portal:mi_expensa', args=[self.ana_impaga.pk]))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.context['deuda_unidad'], Decimal('1500.50'))

    def test_detalle_de_una_expensa_ajena_da_404(self):
        respuesta = self.client.get(reverse('portal:mi_expensa', args=[self.beto_impaga.pk]))
        self.assertEqual(respuesta.status_code, 404)

    def test_es_solo_lectura_sin_botones_de_cobro(self):
        for url in (reverse('portal:mi_cuenta'), reverse('portal:mis_expensas'),
                    reverse('portal:mi_expensa', args=[self.ana_impaga.pk])):
            with self.subTest(url=url):
                respuesta = self.client.get(url)
                self.assertNotContains(respuesta, reverse('expensas:pagar', args=[self.ana_impaga.pk]))
                self.assertNotContains(respuesta, 'Registrar pago')
                self.assertNotContains(respuesta, 'Cobrar')

    def test_sidebar_reducido(self):
        respuesta = self.client.get(reverse('portal:mi_cuenta'))
        self.assertContains(respuesta, 'Mi cuenta')
        self.assertContains(respuesta, 'Mis expensas')
        self.assertContains(respuesta, 'Salir')
        self.assertContains(respuesta, 'Propietario')
        self.assertNotContains(respuesta, reverse('propietarios:lista'))
        self.assertNotContains(respuesta, reverse('admin:index'))


class VistasDeAdministracionTests(PortalTestCase):
    def urls_de_administracion(self):
        p, u, e = self.ana.pk, self.u_ana.pk, self.ana_impaga.pk
        # (la raíz '/' no va acá: a un vecino lo redirige a su cuenta, ver LoginPorRolTests)
        return [
            reverse('propietarios:lista'), reverse('propietarios:crear'),
            reverse('propietarios:detalle', args=[p]), reverse('propietarios:editar', args=[p]),
            reverse('propietarios:eliminar', args=[p]),
            reverse('unidades:lista'), reverse('unidades:crear'),
            reverse('unidades:detalle', args=[u]), reverse('unidades:editar', args=[u]),
            reverse('unidades:eliminar', args=[u]),
            reverse('expensas:lista'), reverse('expensas:crear'), reverse('expensas:generar'),
            reverse('expensas:detalle', args=[e]), reverse('expensas:pagar', args=[e]),
        ]

    def test_propietario_recibe_403_en_administracion(self):
        self.client.force_login(self.user_ana)
        for url in self.urls_de_administracion():
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 403)

    def test_propietario_no_puede_registrar_pagos_por_post(self):
        self.client.force_login(self.user_ana)
        respuesta = self.client.post(reverse('expensas:pagar', args=[self.ana_impaga.pk]))
        self.assertEqual(respuesta.status_code, 403)
        self.ana_impaga.refresh_from_db()
        self.assertFalse(self.ana_impaga.pagada)

    def test_propietario_no_puede_generar_expensas_por_post(self):
        # Con un gasto cargado: si no se generan, es por el permiso y no por falta de gastos.
        Gasto.objects.create(mes=12, anio=2026, categoria=Gasto.Categoria.AGUA, monto=1000)
        self.client.force_login(self.user_ana)
        respuesta = self.client.post(reverse('expensas:generar'), {'mes': 12, 'anio': 2026})
        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(Expensa.objects.count(), 3)

    def test_propietario_no_entra_al_admin_de_django(self):
        self.client.force_login(self.user_ana)
        respuesta = self.client.get(reverse('admin:index'))
        self.assertNotEqual(respuesta.status_code, 200)

    def test_usuario_sin_rol_logueado_recibe_403(self):
        self.client.force_login(self.sin_rol)
        self.assertEqual(self.client.get(reverse('propietarios:lista')).status_code, 403)
        self.assertEqual(self.client.get(reverse('portal:mi_cuenta')).status_code, 403)

    def test_staff_sin_propietario_no_tiene_portal(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(reverse('portal:mi_cuenta')).status_code, 403)

    def test_sin_sesion_el_portal_pide_login(self):
        url = reverse('portal:mi_cuenta')
        self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}")

    def test_usuario_borrado_deja_al_propietario_sin_usuario(self):
        self.user_ana.delete()          # on_delete=SET_NULL
        self.ana.refresh_from_db()
        self.assertIsNone(self.ana.usuario)
