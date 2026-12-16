from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from expensas.models import Expensa, Gasto
from propietarios.models import Propietario
from unidades.models import Unidad


class VistasProtegidasTests(TestCase):
    """Todas las vistas del sitio piden sesión iniciada (LoginRequiredMixin)."""

    def setUp(self):
        titular = Propietario.objects.create(nombre='Ana', dni='30111222', email='a@a.com')
        self.unidad = Unidad.objects.create(piso=0, depto='A', porcentaje=50, titular=titular)
        self.expensa = Expensa.objects.create(unidad=self.unidad, mes=1, anio=2026, monto=100)
        p, u, e = titular.pk, self.unidad.pk, self.expensa.pk
        self.urls = [
            reverse('inicio'),
            reverse('propietarios:lista'), reverse('propietarios:crear'),
            reverse('propietarios:detalle', args=[p]), reverse('propietarios:editar', args=[p]),
            reverse('propietarios:eliminar', args=[p]),
            reverse('unidades:lista'), reverse('unidades:crear'),
            reverse('unidades:detalle', args=[u]), reverse('unidades:editar', args=[u]),
            reverse('unidades:eliminar', args=[u]),
            reverse('expensas:lista'), reverse('expensas:crear'), reverse('expensas:generar'),
            reverse('expensas:detalle', args=[e]), reverse('expensas:pagar', args=[e]),
        ]

    def test_sin_sesion_redirige_al_login_con_next(self):
        for url in self.urls:
            with self.subTest(url=url):
                respuesta = self.client.get(url)
                self.assertRedirects(respuesta, f"{reverse('login')}?next={url}")

    def test_con_sesion_todas_responden_200(self):
        self.client.force_login(User.objects.create(username='operador', is_staff=True))
        for url in self.urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_post_sin_sesion_no_registra_pago(self):
        self.client.post(reverse('expensas:pagar', args=[self.expensa.pk]))
        self.expensa.refresh_from_db()
        self.assertFalse(self.expensa.pagada)

    def test_post_sin_sesion_no_genera_expensas(self):
        # Con un gasto cargado: si no se generan, es por la sesión y no por falta de gastos.
        Gasto.objects.create(mes=2, anio=2026, categoria=Gasto.Categoria.AGUA, monto=1000)
        self.client.post(reverse('expensas:generar'), {'mes': 2, 'anio': 2026})
        self.assertEqual(Expensa.objects.count(), 1)


class LoginLogoutTests(TestCase):
    def setUp(self):
        self.usuario = User.objects.create_user('operador', password='clave-segura-123', is_staff=True)

    def test_pagina_de_login_con_estilo_bootstrap(self):
        respuesta = self.client.get(reverse('login'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'class="form-control"')

    def test_login_correcto_va_al_inicio(self):
        respuesta = self.client.post(
            reverse('login'), {'username': 'operador', 'password': 'clave-segura-123'}
        )
        self.assertRedirects(respuesta, reverse('inicio'))

    def test_login_respeta_next(self):
        destino = reverse('expensas:lista')
        respuesta = self.client.post(
            f"{reverse('login')}?next={destino}",
            {'username': 'operador', 'password': 'clave-segura-123', 'next': destino},
        )
        self.assertRedirects(respuesta, destino)

    def test_login_incorrecto_muestra_error(self):
        respuesta = self.client.post(
            reverse('login'), {'username': 'operador', 'password': 'otra'}
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.context['form'].non_field_errors())
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_usuario_logueado_no_ve_el_login(self):
        self.client.force_login(self.usuario)
        self.assertRedirects(self.client.get(reverse('login')), reverse('inicio'))

    def test_logout_por_post_cierra_sesion(self):
        self.client.force_login(self.usuario)
        respuesta = self.client.post(reverse('logout'))
        self.assertRedirects(respuesta, reverse('login'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_logout_por_get_no_esta_permitido(self):
        self.client.force_login(self.usuario)
        self.assertEqual(self.client.get(reverse('logout')).status_code, 405)


class MenuTests(TestCase):
    def test_sin_sesion_no_muestra_secciones(self):
        respuesta = self.client.get(reverse('login'))
        self.assertNotContains(respuesta, reverse('propietarios:lista'))
        self.assertNotContains(respuesta, 'Salir')

    def test_con_sesion_muestra_usuario_rol_y_salir(self):
        self.client.force_login(User.objects.create(username='operador', is_staff=True))
        respuesta = self.client.get(reverse('inicio'))
        self.assertContains(respuesta, 'operador')
        self.assertContains(respuesta, 'Operador')
        self.assertContains(respuesta, 'Salir')

    def test_staff_ve_link_admin(self):
        self.client.force_login(User.objects.create(username='jefe', is_staff=True))
        self.assertContains(self.client.get(reverse('inicio')), reverse('admin:index'))

    def test_superusuario_figura_como_administrador(self):
        self.client.force_login(User.objects.create(username='jefe', is_staff=True, is_superuser=True))
        self.assertContains(self.client.get(reverse('inicio')), 'Administrador')


class LayoutTests(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create(username='operador', is_staff=True))

    def test_title_con_formato_seccion_y_marca(self):
        self.assertContains(self.client.get(reverse('propietarios:lista')),
                            '<title>Propietarios · Consorcio Sur</title>')
        self.assertContains(self.client.get(reverse('inicio')), '<title>Panel · Consorcio Sur</title>')

    def test_item_activo_segun_app(self):
        casos = {
            reverse('inicio'): reverse('inicio'),
            reverse('propietarios:crear'): reverse('propietarios:lista'),
            reverse('unidades:lista'): reverse('unidades:lista'),
            reverse('expensas:generar'): reverse('expensas:lista'),
        }
        for url, activo in casos.items():
            with self.subTest(url=url):
                html = self.client.get(url).content.decode()
                self.assertIn(f'class="sidebar-link activo" href="{activo}"', html)
                self.assertEqual(html.count('sidebar-link activo'), 1)

    def test_marca_y_equipo_en_el_sidebar(self):
        respuesta = self.client.get(reverse('inicio'))
        self.assertContains(respuesta, 'id="sidebar"')
        self.assertContains(respuesta, 'Consorcio Sur')
        self.assertContains(respuesta, 'Equipo x64 · TUP13 Grupo 10')

    def test_login_sin_sidebar_con_marca_y_equipo(self):
        self.client.logout()
        respuesta = self.client.get(reverse('login'))
        self.assertNotContains(respuesta, 'id="sidebar"')
        self.assertContains(respuesta, 'Consorcio Sur')
        self.assertContains(respuesta, 'Equipo x64 · TUP13 Grupo 10')
        self.assertContains(respuesta, '<title>Iniciar sesión · Consorcio Sur</title>')

    def test_montos_con_separador_de_miles_y_periodo_sin_separador(self):
        titular = Propietario.objects.create(nombre='Ana', dni='30111222', email='a@a.com')
        unidad = Unidad.objects.create(piso=0, depto='A', porcentaje=50, titular=titular)
        Expensa.objects.create(unidad=unidad, mes=1, anio=2026, monto='1234567.89')
        respuesta = self.client.get(reverse('expensas:lista'))
        self.assertContains(respuesta, '$1.234.567,89')
        self.assertContains(respuesta, '01/2026')
        self.assertNotContains(respuesta, '2.026')

    def test_estado_vacio_con_accion(self):
        respuesta = self.client.get(reverse('propietarios:lista'))
        self.assertContains(respuesta, 'Todavía no hay propietarios')
        self.assertContains(respuesta, f'href="{reverse("propietarios:crear")}"')

    def test_mensaje_con_boton_cerrar(self):
        respuesta = self.client.post(
            reverse('propietarios:crear'),
            {'nombre': 'Ana', 'dni': '30111222', 'email': 'a@a.com'}, follow=True,
        )
        self.assertContains(respuesta, 'alert-success alert-dismissible')
        self.assertContains(respuesta, 'data-bs-dismiss="alert"')


class LogoYFaviconTests(TestCase):
    FAVICON = '<link rel="icon" type="image/svg+xml" href="/static/images/favicon.svg">'

    def test_sitio_tiene_favicon_y_logo_blanco(self):
        self.client.force_login(User.objects.create(username='operador', is_staff=True))
        respuesta = self.client.get(reverse('inicio'))
        self.assertContains(respuesta, self.FAVICON, html=True)
        # sidebar + topbar del celular; alt vacío porque el nombre está al lado
        self.assertContains(respuesta, 'src="/static/images/logo-blanco.svg" alt=""', count=2)

    def test_login_tiene_favicon_y_logo_para_fondo_claro(self):
        respuesta = self.client.get(reverse('login'))
        self.assertContains(respuesta, self.FAVICON, html=True)
        self.assertContains(respuesta, 'src="/static/images/logo.svg" alt=""')
        self.assertNotContains(respuesta, 'logo-blanco.svg')

    def test_admin_tiene_favicon_y_logo(self):
        self.client.force_login(User.objects.create(username='admin', is_staff=True, is_superuser=True))
        respuesta = self.client.get(reverse('admin:index'))
        self.assertContains(respuesta, self.FAVICON, html=True)
        self.assertContains(respuesta, 'url("/static/images/logo-blanco.svg")')

    def test_los_archivos_del_logo_existen(self):
        from django.contrib.staticfiles import finders
        for archivo in ('images/logo.svg', 'images/logo-blanco.svg', 'images/favicon.svg'):
            with self.subTest(archivo=archivo):
                self.assertIsNotNone(finders.find(archivo))
