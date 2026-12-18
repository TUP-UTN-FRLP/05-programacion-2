from datetime import date, time, timedelta

from django.core.exceptions import ValidationError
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
        self.otro_deporte = Deporte.objects.create(nombre='Tenis')
        self.otra_cancha = Cancha.objects.create(
            deporte=self.otro_deporte, tipo='Polvo de ladrillo', nombre='Cancha dos', precio_hora='8000.00'
        )
        self.cliente = Usuario.objects.create_user(
            email='cliente@canchaya.test', password='ClaveSegura#2026',
            nombre='Clara', apellido='Cliente', dni='42123456',
            telefono='2215551234', fecha_nacimiento='2000-01-01',
        )
        self.staff = Usuario.objects.create_user(
            email='staff@canchaya.test', password='ClaveSegura#2026',
            nombre='Sofía', apellido='Staff', dni='40123456',
            telefono='2215551299', fecha_nacimiento='1990-01-01', is_staff=True,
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

    def test_disponibilidad_filtra_por_deporte_cancha_y_fecha(self):
        fecha = self.datos_reserva()['fecha']
        Reserva.objects.create(
            usuario=self.cliente, cliente=str(self.cliente), cancha=self.cancha,
            fecha=date.fromisoformat(fecha), hora_inicio=time(18, 0), hora_fin=time(19, 0),
        )
        response = self.client.get(reverse('reservas:disponibilidad'), {
            'deporte': self.cancha.deporte_id,
            'cancha': self.cancha.pk,
            'fecha': fecha,
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['canchas']), [self.cancha])
        self.assertEqual(response.context['reservas'].count(), 1)
        # La grilla marca el turno de 18 a 19 como reservado.
        self.assertContains(response, 'Reservado<strong>18:00–19:00</strong>')

    def test_disponibilidad_no_expone_datos_de_otro_cliente(self):
        fecha = self.datos_reserva()['fecha']
        otro_cliente = Usuario.objects.create_user(
            email='otro@canchaya.test', password='ClaveSegura#2026',
            nombre='Otro', apellido='Cliente', dni='43123456',
            telefono='2215551237', fecha_nacimiento='2000-01-01',
        )
        Reserva.objects.create(
            usuario=otro_cliente, cliente=str(otro_cliente), cancha=self.cancha,
            fecha=date.fromisoformat(fecha), hora_inicio=time(18, 0), hora_fin=time(19, 0),
        )
        response = self.client.get(reverse('reservas:disponibilidad'), {'fecha': fecha})

        self.assertContains(response, 'Reservado')
        self.assertNotContains(response, otro_cliente.email)
        self.assertNotContains(response, otro_cliente.nombre)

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

    def test_agenda_es_solo_para_staff_y_muestra_franjas(self):
        response = self.client.get(reverse('reservas:agenda'))
        self.assertEqual(response.status_code, 302)

        self.client.force_login(self.staff)
        response = self.client.get(reverse('reservas:agenda'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Agenda de reservas')
        self.assertContains(response, self.cancha.nombre)
        self.assertContains(response, 'Disponible')

    def test_reserva_cancelada_libera_el_horario(self):
        datos = self.datos_reserva()
        Reserva.objects.create(
            usuario=self.cliente, cliente=str(self.cliente), cancha=self.cancha,
            fecha=date.fromisoformat(datos['fecha']), hora_inicio=time(18, 0), hora_fin=time(19, 0),
            estado=Reserva.Estado.CANCELADA,
        )
        self.client.force_login(self.cliente)
        response = self.client.post(reverse('reservas:crear'), datos)

        self.assertRedirects(response, reverse('reservas:mias'))
        self.assertEqual(Reserva.objects.exclude(estado=Reserva.Estado.CANCELADA).count(), 1)

    def test_reserva_parcialmente_superpuesta_es_invalida_en_modelo(self):
        fecha = date.fromisoformat(self.datos_reserva()['fecha'])
        Reserva.objects.create(
            usuario=self.cliente, cliente=str(self.cliente), cancha=self.cancha,
            fecha=fecha, hora_inicio=time(18, 0), hora_fin=time(20, 0),
        )

        with self.assertRaises(ValidationError):
            Reserva(
                usuario=self.staff, cliente=str(self.staff), cancha=self.cancha,
                fecha=fecha, hora_inicio=time(19, 0), hora_fin=time(21, 0),
            ).full_clean()

    def test_reserva_no_admite_fecha_pasada_ni_cancha_deshabilitada(self):
        self.client.force_login(self.cliente)
        respuesta_pasada = self.client.post(reverse('reservas:crear'), self.datos_reserva(
            fecha=(date.today() - timedelta(days=1)).isoformat(),
        ))
        self.assertContains(respuesta_pasada, 'La fecha debe ser hoy o posterior.')

        self.cancha.estado = Cancha.Estado.DESHABILITADA
        self.cancha.save(update_fields=['estado'])
        respuesta_deshabilitada = self.client.post(reverse('reservas:crear'), self.datos_reserva())
        self.assertEqual(respuesta_deshabilitada.status_code, 200)
        self.assertEqual(Reserva.objects.count(), 0)

    def test_mis_reservas_no_muestra_reservas_de_otros_clientes(self):
        otro_cliente = Usuario.objects.create_user(
            email='privado@canchaya.test', password='ClaveSegura#2026',
            nombre='Privado', apellido='Cliente', dni='44123456',
            telefono='2215551238', fecha_nacimiento='2000-01-01',
        )
        fecha = date.fromisoformat(self.datos_reserva()['fecha'])
        propia = Reserva.objects.create(
            usuario=self.cliente, cliente=str(self.cliente), cancha=self.cancha,
            fecha=fecha, hora_inicio=time(10, 0), hora_fin=time(11, 0),
        )
        Reserva.objects.create(
            usuario=otro_cliente, cliente=str(otro_cliente), cancha=self.otra_cancha,
            fecha=fecha, hora_inicio=time(12, 0), hora_fin=time(13, 0),
        )
        self.client.force_login(self.cliente)
        response = self.client.get(reverse('reservas:mias'))

        self.assertEqual(list(response.context['reservas']), [propia])
        self.assertNotContains(response, otro_cliente.email)

    def test_agenda_filtra_y_representa_reserva_de_dos_horas(self):
        fecha = self.datos_reserva()['fecha']
        reserva = Reserva.objects.create(
            usuario=self.cliente, cliente=str(self.cliente), cancha=self.cancha,
            fecha=date.fromisoformat(fecha), hora_inicio=time(18, 0), hora_fin=time(20, 0),
            estado=Reserva.Estado.CONFIRMADA,
        )
        self.client.force_login(self.staff)
        response = self.client.get(reverse('reservas:agenda'), {
            'fecha': fecha,
            'deporte': self.cancha.deporte_id,
            'cancha': self.cancha.pk,
            'cliente': self.cliente.email,
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['agenda_filas']), 1)
        bloque_reserva = next(
            bloque for bloque in response.context['agenda_filas'][0]['bloques']
            if bloque.get('reserva') == reserva
        )
        self.assertEqual(bloque_reserva['span'], 2)
        self.assertEqual(bloque_reserva['tipo'], 'reservada')

    def test_usuario_desactivado_no_puede_autenticarse(self):
        self.cliente.is_active = False
        self.cliente.save(update_fields=['is_active'])
        response = self.client.post(reverse('ingresar'), {
            'email': self.cliente.email, 'password': 'ClaveSegura#2026',
        })
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)
