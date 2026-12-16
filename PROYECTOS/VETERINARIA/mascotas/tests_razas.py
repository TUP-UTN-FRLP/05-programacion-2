from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Especie, Raza

MENSAJE = 'Ya existe una raza con ese nombre para esa especie.'


class RazaNombreUnicoTests(TestCase):
    """Una raza no se puede repetir dentro de la misma especie, aunque cambien mayúsculas o espacios."""

    @classmethod
    def setUpTestData(cls):
        cls.perro = Especie.objects.create(nombre='Perro')
        cls.gato = Especie.objects.create(nombre='Gato')
        cls.shar_pei = Raza.objects.create(especie=cls.perro, nombre='Shar Pei')

    def test_rechaza_el_mismo_nombre_en_la_misma_especie(self):
        with self.assertRaisesMessage(ValidationError, MENSAJE):
            Raza(especie=self.perro, nombre='Shar Pei').full_clean()

    def test_rechaza_el_nombre_con_otras_mayusculas(self):
        # El caso de la pantalla: "Shar Pei" ya existe y se intenta cargar "Shar pei".
        for nombre in ('Shar pei', 'shar pei', 'SHAR PEI'):
            with self.subTest(nombre):
                with self.assertRaisesMessage(ValidationError, MENSAJE):
                    Raza(especie=self.perro, nombre=nombre).full_clean()

    def test_ignora_los_espacios_de_mas(self):
        with self.assertRaisesMessage(ValidationError, MENSAJE):
            Raza(especie=self.perro, nombre='  shar   pei ').full_clean()

    def test_el_error_se_informa_una_sola_vez(self):
        with self.assertRaises(ValidationError) as contexto:
            Raza(especie=self.perro, nombre='shar pei').full_clean()
        self.assertEqual(contexto.exception.message_dict, {'nombre': [MENSAJE]})

    def test_acepta_el_mismo_nombre_en_otra_especie(self):
        # "Mestizo" existe en todas las especies.
        Raza.objects.create(especie=self.perro, nombre='Mestizo')
        Raza(especie=self.gato, nombre='Mestizo').full_clean()

    def test_acepta_un_nombre_nuevo(self):
        Raza(especie=self.perro, nombre='Beagle').full_clean()

    def test_guarda_el_nombre_sin_espacios_de_mas(self):
        raza = Raza(especie=self.perro, nombre='  Border   Collie ')
        raza.full_clean()
        self.assertEqual(raza.nombre, 'Border Collie')

    def test_editar_una_raza_con_su_propio_nombre_es_valido(self):
        self.shar_pei.full_clean()

    def test_editar_una_raza_cambiando_solo_las_mayusculas_es_valido(self):
        self.shar_pei.nombre = 'SHAR PEI'
        self.shar_pei.full_clean()

    def test_editar_una_raza_con_el_nombre_de_otra_de_su_especie_es_invalido(self):
        beagle = Raza.objects.create(especie=self.perro, nombre='Beagle')
        beagle.nombre = 'shar pei'
        with self.assertRaisesMessage(ValidationError, MENSAJE):
            beagle.full_clean()

    def test_nombre_vacio_sigue_siendo_obligatorio(self):
        with self.assertRaises(ValidationError) as contexto:
            Raza(especie=self.perro, nombre='   ').full_clean()
        self.assertIn('nombre', contexto.exception.message_dict)

    def test_sin_especie_marca_la_especie_y_no_falla(self):
        with self.assertRaises(ValidationError) as contexto:
            Raza(nombre='Beagle').full_clean()
        self.assertIn('especie', contexto.exception.message_dict)


class RazaFormularioTests(TestCase):
    """Lo mismo, desde la pantalla de alta y edición."""

    @classmethod
    def setUpTestData(cls):
        cls.perro = Especie.objects.create(nombre='Perro')
        cls.gato = Especie.objects.create(nombre='Gato')
        cls.shar_pei = Raza.objects.create(especie=cls.perro, nombre='Shar Pei')

    def setUp(self):
        # Estas pantallas son solo para el personal.
        self.client.force_login(get_user_model().objects.create_user('recepcion', password='x', is_staff=True))

    def post_alta(self, especie, nombre):
        return self.client.post(reverse('mascotas:raza_crear'), {'especie': especie.pk, 'nombre': nombre})

    def test_alta_con_un_nombre_repetido_muestra_el_error_y_no_guarda(self):
        respuesta = self.post_alta(self.perro, 'Shar pei')
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, MENSAJE)
        self.assertEqual(Raza.objects.count(), 1)

    def test_alta_con_el_mismo_nombre_en_otra_especie_guarda(self):
        respuesta = self.post_alta(self.gato, 'Shar Pei')
        self.assertRedirects(respuesta, reverse('mascotas:raza_lista'))
        self.assertEqual(Raza.objects.count(), 2)

    def test_alta_con_un_nombre_nuevo_guarda(self):
        respuesta = self.post_alta(self.perro, 'Beagle')
        self.assertRedirects(respuesta, reverse('mascotas:raza_lista'))
        self.assertTrue(Raza.objects.filter(especie=self.perro, nombre='Beagle').exists())

    def test_edicion_con_el_nombre_de_otra_raza_muestra_el_error(self):
        beagle = Raza.objects.create(especie=self.perro, nombre='Beagle')
        respuesta = self.client.post(
            reverse('mascotas:raza_editar', args=[beagle.pk]), {'especie': self.perro.pk, 'nombre': 'SHAR PEI'},
        )
        self.assertContains(respuesta, MENSAJE)
        beagle.refresh_from_db()
        self.assertEqual(beagle.nombre, 'Beagle')

    def test_edicion_corrigiendo_solo_las_mayusculas_guarda(self):
        respuesta = self.client.post(
            reverse('mascotas:raza_editar', args=[self.shar_pei.pk]), {'especie': self.perro.pk, 'nombre': 'SHAR PEI'},
        )
        self.assertRedirects(respuesta, reverse('mascotas:raza_lista'))
        self.shar_pei.refresh_from_db()
        self.assertEqual(self.shar_pei.nombre, 'Shar Pei')
