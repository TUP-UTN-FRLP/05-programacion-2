from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Especie

MENSAJE = 'Ya existe una especie con ese nombre.'


class EspecieNombreUnicoTests(TestCase):
    """Una especie no se puede repetir, aunque cambien las mayúsculas o los espacios."""

    @classmethod
    def setUpTestData(cls):
        cls.canino = Especie.objects.create(nombre='Canino')

    def test_modelo_rechaza_el_mismo_nombre(self):
        with self.assertRaisesMessage(ValidationError, MENSAJE):
            Especie(nombre='Canino').full_clean()

    def test_modelo_rechaza_el_nombre_con_otras_mayusculas(self):
        # El caso de la pantalla: "Canino" ya existe y se intenta cargar "canino".
        for nombre in ('canino', 'CANINO', 'cAnInO'):
            with self.subTest(nombre):
                with self.assertRaisesMessage(ValidationError, MENSAJE):
                    Especie(nombre=nombre).full_clean()

    def test_modelo_ignora_los_espacios_de_mas(self):
        with self.assertRaisesMessage(ValidationError, MENSAJE):
            Especie(nombre='  canino  ').full_clean()

    def test_modelo_acepta_un_nombre_nuevo(self):
        Especie(nombre='Felino').full_clean()

    def test_modelo_guarda_el_nombre_sin_espacios_de_mas(self):
        especie = Especie(nombre='  Ave   exótica ')
        especie.full_clean()
        self.assertEqual(especie.nombre, 'Ave exótica')

    def test_editar_una_especie_con_su_propio_nombre_es_valido(self):
        self.canino.full_clean()

    def test_editar_una_especie_cambiando_solo_las_mayusculas_es_valido(self):
        self.canino.nombre = 'CANINO'
        self.canino.full_clean()

    def test_editar_una_especie_con_el_nombre_de_otra_es_invalido(self):
        felino = Especie.objects.create(nombre='Felino')
        felino.nombre = 'canino'
        with self.assertRaisesMessage(ValidationError, MENSAJE):
            felino.full_clean()

    def test_nombre_vacio_sigue_siendo_obligatorio(self):
        with self.assertRaises(ValidationError) as contexto:
            Especie(nombre='   ').full_clean()
        self.assertIn('nombre', contexto.exception.message_dict)


class EspecieFormularioTests(TestCase):
    """Lo mismo, pero desde la pantalla de alta y edición."""

    @classmethod
    def setUpTestData(cls):
        cls.canino = Especie.objects.create(nombre='Canino')

    def setUp(self):
        # Estas pantallas son solo para el personal.
        self.client.force_login(get_user_model().objects.create_user('recepcion', password='x', is_staff=True))

    def test_alta_con_un_nombre_repetido_muestra_el_error_y_no_guarda(self):
        respuesta = self.client.post(reverse('mascotas:especie_crear'), {'nombre': 'canino'})
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, MENSAJE)
        self.assertEqual(Especie.objects.count(), 1)

    def test_alta_con_un_nombre_nuevo_guarda(self):
        respuesta = self.client.post(reverse('mascotas:especie_crear'), {'nombre': 'Felino'})
        self.assertRedirects(respuesta, reverse('mascotas:especie_lista'))
        self.assertTrue(Especie.objects.filter(nombre='Felino').exists())

    def test_edicion_con_el_nombre_de_otra_especie_muestra_el_error(self):
        felino = Especie.objects.create(nombre='Felino')
        respuesta = self.client.post(reverse('mascotas:especie_editar', args=[felino.pk]), {'nombre': 'CANINO'})
        self.assertContains(respuesta, MENSAJE)
        felino.refresh_from_db()
        self.assertEqual(felino.nombre, 'Felino')

    def test_edicion_corrigiendo_solo_las_mayusculas_guarda(self):
        respuesta = self.client.post(reverse('mascotas:especie_editar', args=[self.canino.pk]), {'nombre': 'CANINO'})
        self.assertRedirects(respuesta, reverse('mascotas:especie_lista'))
        self.canino.refresh_from_db()
        self.assertEqual(self.canino.nombre, 'Canino')
