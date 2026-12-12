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
