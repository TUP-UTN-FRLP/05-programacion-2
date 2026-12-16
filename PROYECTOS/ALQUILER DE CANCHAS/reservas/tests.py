from datetime import date, time, timedelta

from django.test import TestCase
from django.urls import reverse

from canchas.models import Cancha, Deporte, Reserva
from usuarios.models import Usuario


class CircuitoReservasTests(TestCase):
    def setUp(self):
        deporte = Deporte.objects.create(nombre='Fútbol 5')
        self.cancha = Cancha.objects.create(
            deporte=deporte, tipo='Sintética', nombre='Cancha uno', precio_hora='10000.00'
        )
        self.cliente = Usuario.objects.create_user(
            email='cliente@canchaya.test', password='ClaveSegura#2026',
            nombre='Clara', apellido='Cliente', dni='42123456',
            telefono='2215551234', fecha_nacimiento='2000-01-01',
        )
        self.staff = Usuario.objects.create_user(
            email='staff@canchaya.test', password='ClaveSegura#2026', is_staff=True,
            nombre='Sofía', apellido='Staff', dni='40123456',
            telefono='2215551299', fecha_nacimiento='1990-01-01',
        )

    def datos_reserva(self, **cambios):
        datos = {
            'deporte': self.cancha.deporte_id, 'cancha': self.cancha.pk,
            'fecha': (date.today() + timedelta(days=2)).isoformat(),
            'hora_inicio': '18:00', 'hora_fin': '19:00',
        }
        datos.update(cambios)
        return datos

    def test_visitante_puede_consultar_disponibilidad(self):
        self.assertEqual(self.client.get(reverse('reservas:disponibilidad')).status_code, 200)

    def test_reserva_requiere_login_y_conserva_seleccion(self):
        destino = f"{reverse('reservas:crear')}?cancha={self.cancha.pk}&deporte={self.cancha.deporte_id}"
        response = self.client.get(destino)
        self.assertEqual(response.status_code, 302)
        self.assertIn('next=', response.url)

    def test_registro_autentica_y_recupera_destino_de_reserva(self):
        destino = f"{reverse('reservas:crear')}?cancha={self.cancha.pk}&deporte={self.cancha.deporte_id}"
        response = self.client.post(reverse('usuarios:registrar'), {
            'nombre': 'Nora', 'apellido': 'Nueva', 'dni': '43123456',
            'telefono': '2215551235', 'email': 'nora@canchaya.test',
            'fecha_nacimiento': '2000-01-01', 'contrasena': 'ClaveSegura#2026',
            'confirmar_contrasena': 'ClaveSegura#2026', 'next': destino,
        })
        usuario = Usuario.objects.get(email='nora@canchaya.test')
        self.assertTrue(usuario.is_active)
        self.assertFalse(usuario.is_staff)
        self.assertTrue(usuario.groups.filter(name='Cliente').exists())
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, destino)
        self.assertEqual(self.client.session.get('_auth_user_id'), str(usuario.pk))

    def test_reserva_superpuesta_no_se_confirma(self):
        datos = self.datos_reserva()
        Reserva.objects.create(
            usuario=self.cliente, cliente=str(self.cliente), cancha=self.cancha,
            fecha=date.fromisoformat(datos['fecha']), hora_inicio=time(18, 0), hora_fin=time(19, 0),
        )
        self.client.force_login(self.cliente)
        response = self.client.post(reverse('reservas:crear'), self.datos_reserva())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Ese horario ya está reservado')
        self.assertEqual(Reserva.objects.count(), 1)

    def test_post_de_confirmacion_crea_la_reserva(self):
        """Evita que la vista se invoque a sí misma en vez del servicio."""
        self.client.force_login(self.cliente)

        response = self.client.post(reverse('reservas:crear'), self.datos_reserva())

        self.assertRedirects(response, reverse('reservas:mias'))
        reserva = Reserva.objects.get()
        self.assertEqual(reserva.usuario, self.cliente)
        self.assertEqual(reserva.cancha, self.cancha)
        self.assertEqual(reserva.hora_inicio, time(18, 0))
        self.assertEqual(reserva.hora_fin, time(19, 0))
        self.assertEqual(reserva.estado, Reserva.Estado.PENDIENTE)

    def test_staff_crea_reserva_confirmada_para_cliente(self):
        self.client.force_login(self.staff)
        datos = self.datos_reserva(usuario=self.cliente.pk)

        response = self.client.post(reverse('reservas:crear'), datos)

        self.assertRedirects(response, reverse('reservas:todas'))
        self.assertEqual(Reserva.objects.get().estado, Reserva.Estado.CONFIRMADA)
        self.assertEqual(Reserva.objects.get().usuario, self.cliente)

    def test_staff_ve_y_confirma_las_reservas_pendientes(self):
        reserva = Reserva.objects.create(
            usuario=self.cliente, cliente=str(self.cliente), cancha=self.cancha,
            fecha=date.today() + timedelta(days=2), hora_inicio=time(18, 0), hora_fin=time(19, 0),
        )
        self.client.force_login(self.staff)

        bandeja = self.client.get(reverse('reservas:pendientes'))
        respuesta = self.client.post(reverse('reservas:confirmar', args=[reserva.pk]), {'next': 'pendientes'})

        self.assertContains(bandeja, 'Pendientes de confirmar')
        self.assertRedirects(respuesta, reverse('reservas:pendientes'))
        reserva.refresh_from_db()
        self.assertEqual(reserva.estado, Reserva.Estado.CONFIRMADA)

    def test_usuario_desactivado_no_puede_autenticarse(self):
        self.cliente.is_active = False
        self.cliente.save(update_fields=['is_active'])
        response = self.client.post(reverse('ingresar'), {
            'email': self.cliente.email, 'password': 'ClaveSegura#2026',
        })
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)
