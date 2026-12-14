from datetime import date, time

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from usuarios.models import Usuario
from .models import Cancha, Deporte, Reserva


class DeporteModeloTests(TestCase):
    """Validaciones del modelo: un caso valido y los casos invalidos."""

    def test_deporte_valido_se_guarda(self):
        deporte = Deporte(nombre='Pádel')
        deporte.full_clean()
        deporte.save()
        self.assertEqual(Deporte.objects.count(), 1)

    def test_nombre_se_normaliza(self):
        deporte = Deporte(nombre='  Fútbol    5 ')
        deporte.full_clean()
        self.assertEqual(deporte.nombre, 'Fútbol 5')

    def test_nombre_vacio_es_invalido(self):
        with self.assertRaises(ValidationError):
            Deporte(nombre='').full_clean()

    def test_nombre_solo_espacios_es_invalido(self):
        with self.assertRaises(ValidationError):
            Deporte(nombre='   ').full_clean()

    def test_nombre_repetido_es_invalido(self):
        Deporte.objects.create(nombre='Tenis')
        with self.assertRaises(ValidationError):
            Deporte(nombre='Tenis').full_clean()

    def test_nombre_repetido_con_otras_mayusculas_es_invalido(self):
        Deporte.objects.create(nombre='Tenis')
        with self.assertRaises(ValidationError):
            Deporte(nombre='tenis').full_clean()


class DeporteVistasTests(TestCase):
    """Las pantallas del CRUD responden y guardan lo que corresponde."""

    def setUp(self):
        self.deporte = Deporte.objects.create(nombre='Fútbol 5')
        staff = Usuario.objects.create_superuser(
            email='staff@example.com', password='ClaveSegura#2026',
            nombre='Staff', apellido='Admin', dni='40123456',
            telefono='2215551234', fecha_nacimiento='2000-01-01',
        )
        self.client.force_login(staff)

    def test_lista_muestra_los_deportes(self):
        respuesta = self.client.get(reverse('canchas:deporte_lista'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Fútbol 5')

    def test_detalle_de_deporte_inexistente_da_404(self):
        respuesta = self.client.get(reverse('canchas:deporte_detalle', args=[999]))
        self.assertEqual(respuesta.status_code, 404)

    def test_crear_agrega_un_deporte(self):
        self.client.post(reverse('canchas:deporte_crear'), {'nombre': 'Básquet'})
        self.assertTrue(Deporte.objects.filter(nombre='Básquet').exists())

    def test_crear_con_nombre_repetido_no_agrega(self):
        respuesta = self.client.post(reverse('canchas:deporte_crear'), {'nombre': 'fútbol 5'})
        self.assertContains(respuesta, 'Ya existe un deporte con ese nombre.')
        self.assertEqual(Deporte.objects.count(), 1)

    def test_editar_cambia_el_nombre(self):
        url = reverse('canchas:deporte_editar', args=[self.deporte.pk])
        self.client.post(url, {'nombre': 'Fútbol 7'})
        self.deporte.refresh_from_db()
        self.assertEqual(self.deporte.nombre, 'Fútbol 7')

    def test_eliminar_borra_un_deporte_sin_canchas(self):
        url = reverse('canchas:deporte_borrar', args=[self.deporte.pk])
        self.client.post(url)
        self.assertFalse(Deporte.objects.filter(pk=self.deporte.pk).exists())


class CanchaVistasTests(TestCase):
    def setUp(self):
        self.futbol = Deporte.objects.create(nombre='Fútbol 5')
        self.tenis = Deporte.objects.create(nombre='Tenis')
        self.cancha = Cancha.objects.create(
            deporte=self.futbol, tipo='Sintética', nombre='Central', precio_hora='12000.00'
        )
        self.deshabilitada = Cancha.objects.create(
            deporte=self.tenis, tipo='Polvo de ladrillo', nombre='Anexo', precio_hora='9000.00',
            estado=Cancha.Estado.DESHABILITADA,
        )
        self.staff = Usuario.objects.create_superuser(
            email='staff-canchas@example.com', password='ClaveSegura#2026',
            nombre='Staff', apellido='Canchas', dni='40123456',
            telefono='2215551234', fecha_nacimiento='1990-01-01',
        )
        self.cliente = Usuario.objects.create_user(
            email='cliente-canchas@example.com', password='ClaveSegura#2026',
            nombre='Cliente', apellido='Prueba', dni='42123456',
            telefono='2215551235', fecha_nacimiento='1995-01-01',
        )

    def datos_cancha(self, **cambios):
        datos = {
            'deporte': self.futbol.pk,
            'tipo': 'Cubierta',
            'nombre': 'Nueva cancha',
            'precio_hora': '15000.00',
            'estado': Cancha.Estado.HABILITADA,
        }
        datos.update(cambios)
        return datos

    def test_catalogo_publico_oculta_canchas_deshabilitadas_y_filtra_deporte(self):
        response = self.client.get(reverse('canchas:list'), {'deporte': self.futbol.pk})

        self.assertContains(response, self.cancha.nombre)
        self.assertNotContains(response, self.deshabilitada.nombre)

    def test_crud_de_cancha_y_cambio_de_estado(self):
        self.client.force_login(self.staff)
        response = self.client.post(reverse('canchas:create'), self.datos_cancha())
        self.assertRedirects(response, reverse('canchas:gestion'))
        creada = Cancha.objects.get(nombre='Nueva Cancha')

        response = self.client.post(
            reverse('canchas:update', args=[creada.pk]),
            self.datos_cancha(nombre='Cancha editada', precio_hora='16000.00'),
        )
        self.assertRedirects(response, reverse('canchas:gestion'))
        creada.refresh_from_db()
        self.assertEqual(creada.nombre, 'Cancha Editada')
        self.assertEqual(str(creada.precio_hora), '16000.00')

        response = self.client.post(reverse('canchas:toggle_estado', args=[creada.pk]))
        self.assertRedirects(response, reverse('canchas:gestion'))
        creada.refresh_from_db()
        self.assertEqual(creada.estado, Cancha.Estado.DESHABILITADA)

        response = self.client.post(reverse('canchas:delete', args=[creada.pk]))
        self.assertRedirects(response, reverse('canchas:gestion'))
        self.assertFalse(Cancha.objects.filter(pk=creada.pk).exists())

    def test_no_se_elimina_cancha_con_reservas(self):
        Reserva.objects.create(
            cancha=self.cancha, usuario=self.cliente, cliente=str(self.cliente),
            fecha=date(2027, 1, 10), hora_inicio=time(18, 0), hora_fin=time(19, 0),
        )
        self.client.force_login(self.staff)
        response = self.client.post(reverse('canchas:delete', args=[self.cancha.pk]))

        self.assertRedirects(response, reverse('canchas:detail', args=[self.cancha.pk]))
        self.assertTrue(Cancha.objects.filter(pk=self.cancha.pk).exists())

    def test_cliente_no_puede_administrar_canchas(self):
        self.client.force_login(self.cliente)
        response = self.client.get(reverse('canchas:create'))

        self.assertIn(response.status_code, (302, 403))

