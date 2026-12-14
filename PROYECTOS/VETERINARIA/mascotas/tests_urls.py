from django.test import TestCase
from django.urls import reverse

from .models import Especie, Raza


class PantallasDeMascotasTests(TestCase):
    """Las pantallas de especies y razas tienen que estar conectadas al sitio."""

    @classmethod
    def setUpTestData(cls):
        cls.especie = Especie.objects.create(nombre='Perro')
        cls.raza = Raza.objects.create(especie=cls.especie, nombre='Beagle')

    def test_las_pantallas_responden(self):
        for nombre, args in [
            ('mascotas:especie_lista', []), ('mascotas:especie_crear', []),
            ('mascotas:especie_editar', [self.especie.pk]),
            ('mascotas:raza_lista', []), ('mascotas:raza_crear', []),
            ('mascotas:raza_editar', [self.raza.pk]),
        ]:
            with self.subTest(nombre):
                self.assertEqual(self.client.get(reverse(nombre, args=args)).status_code, 200)

    def test_el_menu_enlaza_a_especies_y_razas(self):
        respuesta = self.client.get(reverse('home'))
        self.assertContains(respuesta, reverse('mascotas:especie_lista'))
        self.assertContains(respuesta, reverse('mascotas:raza_lista'))
