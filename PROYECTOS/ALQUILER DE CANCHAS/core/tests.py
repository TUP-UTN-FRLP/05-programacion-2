from datetime import date, time

from django.test import TestCase
from django.urls import reverse

from canchas.models import Cancha, Deporte, Reserva
from usuarios.models import Usuario


class StaffAuthorizationTests(TestCase):
    """El Staff usa una única regla de acceso administrativo."""

    def setUp(self):
        self.staff = Usuario.objects.create_user(
            email='staff@canchaya.test',
            password='ClaveSegura#2026',
            nombre='Sofía',
            apellido='Staff',
            dni='40123456',
            telefono='2215551234',
            fecha_nacimiento='2000-01-01',
            is_staff=True,
        )
        self.cliente = Usuario.objects.create_user(
            email='cliente@canchaya.test',
            password='ClaveSegura#2026',
            nombre='Clara',
            apellido='Cliente',
            dni='42123456',
            telefono='2215551235',
            fecha_nacimiento='2000-01-01',
        )
        deporte = Deporte.objects.create(nombre='Fútbol 5')
        self.cancha = Cancha.objects.create(
            deporte=deporte, tipo='Sintética', nombre='Cancha central', precio_hora='12000.00'
        )

    def test_staff_tiene_permisos_globales_sin_ser_superusuario(self):
        self.assertFalse(self.staff.is_superuser)
        self.assertTrue(self.staff.has_perm('canchas.add_cancha'))
        self.assertTrue(self.staff.has_perm('usuarios.change_usuario'))

    def test_staff_accede_a_todos_los_modulos_administrativos(self):
        self.client.force_login(self.staff)
        urls = [
            reverse('canchas:gestion'),
            reverse('canchas:deporte_lista'),
            reverse('reservas:todas'),
            reverse('usuarios:lista'),
            reverse('admin:index'),
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_cliente_no_accede_a_rutas_administrativas_por_url(self):
        self.client.force_login(self.cliente)
        urls = [
            reverse('canchas:gestion'),
            reverse('canchas:deporte_lista'),
            reverse('reservas:todas'),
            reverse('usuarios:lista'),
        ]
        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertIn(response.status_code, (302, 403))

    def test_navbar_muestra_gestion_y_perfil_para_staff(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse('inicio'))
        self.assertContains(response, 'Gestión')
        self.assertContains(response, 'Staff')
        self.assertContains(response, 'SS')

    def test_navbar_no_expone_gestion_a_cliente(self):
        self.client.force_login(self.cliente)
        response = self.client.get(reverse('inicio'))
        self.assertContains(response, 'Cliente')
        self.assertNotContains(response, 'Administración')

    def test_staff_puede_cancelar_reserva_de_otro_cliente(self):
        reserva = Reserva.objects.create(
            cancha=self.cancha, usuario=self.cliente, cliente=str(self.cliente),
            fecha=date(2027, 1, 10), hora_inicio=time(18, 0), hora_fin=time(19, 0),
        )
        self.client.force_login(self.staff)
        response = self.client.post(reverse('reservas:cancelar', args=[reserva.pk]))
        reserva.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(reserva.estado, Reserva.Estado.CANCELADA)

    def test_cliente_no_puede_cancelar_reserva_ajena(self):
        reserva = Reserva.objects.create(
            cancha=self.cancha, usuario=self.staff, cliente=str(self.staff),
            fecha=date(2027, 1, 10), hora_inicio=time(18, 0), hora_fin=time(19, 0),
        )
        self.client.force_login(self.cliente)
        self.assertEqual(self.client.post(reverse('reservas:cancelar', args=[reserva.pk])).status_code, 404)

    def test_inicio_de_sesion_cliente_redirige_a_reservas(self):
        self.client.logout()
        response = self.client.post(reverse('ingresar'), {
            'email': self.cliente.email,
            'password': 'ClaveSegura#2026',
        })

        self.assertRedirects(response, reverse('reservas:disponibilidad'))
        self.assertEqual(self.client.session.get('_auth_user_id'), str(self.cliente.pk))

    def test_inicio_de_sesion_staff_redirige_a_la_agenda(self):
        self.client.logout()
        response = self.client.post(reverse('ingresar'), {
            'email': self.staff.email,
            'password': 'ClaveSegura#2026',
        })

        self.assertRedirects(response, reverse('reservas:agenda'))

    def test_staff_con_sesion_iniciada_va_a_la_agenda_y_no_al_admin(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse('ingresar'))

        self.assertRedirects(response, reverse('reservas:agenda'))

    def test_inicio_de_sesion_inhabilitado_indica_contactar_soporte(self):
        self.cliente.is_active = False
        self.cliente.save(update_fields=['is_active'])
        self.client.logout()
        response = self.client.post(reverse('ingresar'), {
            'email': self.cliente.email,
            'password': 'ClaveSegura#2026',
        })

        self.assertContains(response, 'Tu cuenta está inhabilitada.')
        self.assertContains(response, 'Contactate con soporte')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_inicio_de_sesion_invalido_no_revela_estado_de_cuenta(self):
        self.cliente.is_active = False
        self.cliente.save(update_fields=['is_active'])
        self.client.logout()
        response = self.client.post(reverse('ingresar'), {
            'email': self.cliente.email,
            'password': 'contraseña-incorrecta',
        })

        self.assertContains(response, 'Correo electrónico o contraseña incorrectos.')
        self.assertNotContains(response, 'cuenta está inhabilitada')

    def test_redireccion_externa_en_login_se_descarta(self):
        self.client.logout()
        response = self.client.post(reverse('ingresar'), {
            'email': self.cliente.email,
            'password': 'ClaveSegura#2026',
            'next': 'https://sitio-malicioso.example',
        })

        self.assertRedirects(response, reverse('reservas:disponibilidad'))
