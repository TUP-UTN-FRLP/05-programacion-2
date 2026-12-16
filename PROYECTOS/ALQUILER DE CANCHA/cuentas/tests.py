from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from cliente.models import Cliente


class RegistroTests(TestCase):
    def datos(self, **extra):
        base = {
            'username': 'juanp', 'password1': 'contrasenia-segura-123',
            'password2': 'contrasenia-segura-123', 'nombre': 'Juan',
            'apellido': 'Pérez', 'telefono': '2215551234', 'dni': '30111222',
        }
        base.update(extra)
        return base

    def test_registro_crea_usuario_y_cliente_vinculados(self):
        resp = self.client.post(reverse('cuentas:registro'), self.datos())
        self.assertEqual(resp.status_code, 302)

        usuario = get_user_model().objects.get(username='juanp')
        self.assertEqual(usuario.cliente.dni, '30111222')
        self.assertTrue(usuario.is_authenticated)

    def test_registro_deja_logueado(self):
        self.client.post(reverse('cuentas:registro'), self.datos())
        resp = self.client.get(reverse('inicio'))
        self.assertTrue(resp.wsgi_request.user.is_authenticated)

    def test_no_permite_dos_cuentas_con_el_mismo_dni(self):
        Cliente.objects.create(nombre='Ana', apellido='Ruiz', telefono='2215550000', dni='30111222')
        resp = self.client.post(reverse('cuentas:registro'), self.datos(username='otro'))
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(get_user_model().objects.filter(username='otro').exists())

    def test_usuario_logueado_no_puede_volver_a_registrarse(self):
        self.client.post(reverse('cuentas:registro'), self.datos())
        resp = self.client.get(reverse('cuentas:registro'))
        self.assertRedirects(resp, reverse('inicio'))


class DashboardTests(TestCase):
    def test_anonimo_no_puede_ver_el_dashboard(self):
        resp = self.client.get(reverse('dashboard'))
        self.assertEqual(resp.status_code, 302)

    def test_usuario_comun_no_puede_ver_el_dashboard(self):
        usuario = get_user_model().objects.create_user('comun', password='x')
        self.client.force_login(usuario)
        resp = self.client.get(reverse('dashboard'))
        self.assertEqual(resp.status_code, 403)

    def test_admin_ve_el_dashboard_con_los_conteos(self):
        from cancha.models import Cancha
        from geografia.models import Ciudad, Pais, Provincia, Sede

        admin = get_user_model().objects.create_user('admin2', password='x', is_staff=True)
        pais = Pais.objects.create(nombre='Argentina')
        provincia = Provincia.objects.create(nombre='Buenos Aires', pais=pais)
        ciudad = Ciudad.objects.create(nombre='La Plata', cod_postal='1900', provincia=provincia)
        sede = Sede.objects.create(nombre='Sede Central', direccion='Calle 123', ciudad=ciudad)
        Cancha.objects.create(numero_cancha=1, deporte='Futbol', cantidad_jugadores=10,
                               precio='1000.00', descripcion='Cancha de prueba', sede=sede)

        self.client.force_login(admin)
        resp = self.client.get(reverse('dashboard'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context['total_canchas'], 1)


class PostLoginTests(TestCase):
    def test_admin_va_al_dashboard(self):
        admin = get_user_model().objects.create_user('admin3', password='x', is_staff=True)
        self.client.force_login(admin)
        resp = self.client.get(reverse('post_login'))
        self.assertRedirects(resp, reverse('dashboard'))

    def test_usuario_comun_va_a_inicio(self):
        usuario = get_user_model().objects.create_user('comun2', password='x')
        self.client.force_login(usuario)
        resp = self.client.get(reverse('post_login'))
        self.assertRedirects(resp, reverse('inicio'))
