# canchas/tests.py
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from usuarios.models import Usuario
from .models import Deporte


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

