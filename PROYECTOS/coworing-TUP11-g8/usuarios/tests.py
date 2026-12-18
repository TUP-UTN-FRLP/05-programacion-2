"""Pruebas de registro, acceso y cierre de sesión de la aplicación usuarios."""

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from .forms import LoginUsuarioComunForm, RegistroUsuarioComunForm
from .models import CustomUser

CLAVE = 'ClaveSegura!2026'


def datos_registro(username, email, dni):
    return {
        'username': username,
        'first_name': 'Ana',
        'last_name': 'Pérez',
        'email': email,
        'dni': dni,
        'password1': CLAVE,
        'password2': CLAVE,
    }


class CorreoUnicoTestCase(TestCase):
    """El correo es la credencial de acceso: único sin distinguir mayúsculas."""

    def test_registro_guarda_el_correo_en_minusculas(self):
        form = RegistroUsuarioComunForm(datos_registro('ana', ' Ana.Perez@Correo.com ', '40111222'))
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().email, 'ana.perez@correo.com')

    def test_no_permite_mismo_correo_con_otras_mayusculas(self):
        RegistroUsuarioComunForm(datos_registro('ana', 'ana@correo.com', '40111222')).save()
        form = RegistroUsuarioComunForm(datos_registro('ana2', 'ANA@correo.com', '40111223'))
        self.assertFalse(form.is_valid())
        self.assertIn('email', form.errors)

    def test_modelo_rechaza_correo_repetido_aunque_no_pase_por_el_form(self):
        CustomUser.objects.create_user(
            'ana', 'ana@correo.com', CLAVE, first_name='Ana', last_name='Pérez', dni='40111222'
        )
        with self.assertRaises(ValidationError):
            CustomUser.objects.create_user(
                'ana2', 'Ana@Correo.com', CLAVE, first_name='Ana', last_name='Pérez', dni='40111223'
            )

    def test_login_acepta_el_correo_con_mayusculas(self):
        RegistroUsuarioComunForm(datos_registro('ana', 'ana@correo.com', '40111222')).save()
        form = LoginUsuarioComunForm(data={'email': 'ANA@Correo.com', 'password': CLAVE})
        self.assertTrue(form.is_valid(), form.errors)


class SuperusuarioConsolaTestCase(TestCase):
    """`createsuperuser` no pide DNI: debe poder crearse más de un superusuario."""

    def test_se_pueden_crear_varios_superusuarios(self):
        primero = CustomUser.objects.create_superuser('s1', 's1@correo.com', CLAVE)
        segundo = CustomUser.objects.create_superuser('s2', 's2@correo.com', CLAVE)
        self.assertNotEqual(primero.dni, segundo.dni)
        self.assertTrue(segundo.es_superadministrador)


class CerrarSesionTestCase(TestCase):
    """El cierre de sesión solo se acepta por POST."""

    def setUp(self):
        self.usuario = CustomUser.objects.create_user(
            'ana', 'ana@correo.com', CLAVE, first_name='Ana', last_name='Pérez', dni='40111222'
        )
        self.client.force_login(self.usuario)

    def test_get_no_cierra_la_sesion(self):
        respuesta = self.client.get(reverse('usuarios:cerrar_sesion'))
        self.assertEqual(respuesta.status_code, 405)
        self.assertIn('_auth_user_id', self.client.session)

    def test_post_cierra_la_sesion(self):
        respuesta = self.client.post(reverse('usuarios:cerrar_sesion'))
        self.assertRedirects(respuesta, reverse('base:landing'))
        self.assertNotIn('_auth_user_id', self.client.session)
