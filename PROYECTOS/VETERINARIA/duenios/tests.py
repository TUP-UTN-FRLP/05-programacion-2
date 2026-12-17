from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from mascotas.models import Especie, Mascota, MascotaDuenio, Raza

from .models import Duenio, PersonaFisica


class MascotasDelDuenioTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.duenio = PersonaFisica.objects.create(
            nombre='Romina', apellido='Gaitani', dni='12312312',
            cuit_cuil='27123123127', fecha_nacimiento=date(1990, 1, 1),
        )
        cls.raza = Raza.objects.create(especie=Especie.objects.create(nombre='Perro'), nombre='Mestizo')
        cls.url = reverse('duenios:agregar_mascota', args=[cls.duenio.pk])
        cls.detalle = reverse('duenios:detalle', args=[cls.duenio.pk])

    def setUp(self):
        # Estas pantallas son solo para el personal.
        self.client.force_login(get_user_model().objects.create_user('recepcion', password='x', is_staff=True))

    def datos(self, **extra):
        return {'nombre': 'Thor', 'raza': self.raza.pk, 'sexo': 'M', 'castrado': 'on', **extra}

    def test_el_detalle_ofrece_agregar_mascota(self):
        respuesta = self.client.get(self.detalle)
        self.assertContains(respuesta, self.url)
        self.assertContains(respuesta, 'no tiene mascotas cargadas')

    def test_agrega_la_mascota_y_queda_como_responsable_principal(self):
        respuesta = self.client.post(self.url, self.datos())
        self.assertRedirects(respuesta, self.detalle)
        mascota = Mascota.objects.get(nombre='Thor')
        relacion = MascotaDuenio.objects.get(mascota=mascota, duenio=self.duenio)
        self.assertTrue(relacion.es_principal)

    def test_el_detalle_lista_las_mascotas_del_duenio(self):
        self.client.post(self.url, self.datos())
        respuesta = self.client.get(self.detalle)
        self.assertContains(respuesta, 'Thor')
        self.assertContains(respuesta, 'Principal')
        self.assertNotContains(respuesta, 'no tiene mascotas cargadas')

    def test_no_muestra_mascotas_de_otro_duenio(self):
        otro = PersonaFisica.objects.create(
            nombre='Ana', apellido='Paz', dni='22222222',
            cuit_cuil='27222222227', fecha_nacimiento=date(1991, 2, 2),
        )
        mascota = Mascota.objects.create(nombre='Luna', raza=self.raza, sexo='H')
        MascotaDuenio.objects.create(mascota=mascota, duenio=otro, es_principal=True)
        self.assertNotContains(self.client.get(self.detalle), 'Luna')

    def test_sin_nombre_no_guarda(self):
        respuesta = self.client.post(self.url, self.datos(nombre=''))
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(Mascota.objects.exists())

    def test_fecha_de_nacimiento_futura_es_invalida(self):
        respuesta = self.client.post(self.url, self.datos(fecha_nacimiento='2999-01-01'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(Mascota.objects.exists())

    def test_microchip_vacio_permite_varias_mascotas(self):
        self.client.post(self.url, self.datos(nombre='Thor'))
        self.client.post(self.url, self.datos(nombre='Rocky'))
        self.assertEqual(Mascota.objects.count(), 2)

    def test_dueno_inexistente_da_404(self):
        respuesta = self.client.get(reverse('duenios:agregar_mascota', args=[9999]))
        self.assertEqual(respuesta.status_code, 404)

    def test_sin_razas_el_formulario_avisa(self):
        Raza.objects.all().delete()
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, 'Todavía no hay razas cargadas')
        self.assertContains(respuesta, reverse('mascotas:raza_crear'))


class DuenioSuspendidoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.duenio = PersonaFisica.objects.create(
            nombre='Romina', apellido='Gaitani', dni='12312312',
            cuit_cuil='27123123127', fecha_nacimiento=date(1990, 1, 1),
            activo=False, fecha_suspension=timezone.now(),
            motivo_suspension=Duenio.MotivoSuspension.BAJA_VOLUNTARIA,
        )
        cls.raza = Raza.objects.create(especie=Especie.objects.create(nombre='Perro'), nombre='Mestizo')
        cls.url = reverse('duenios:agregar_mascota', args=[cls.duenio.pk])
        cls.detalle = reverse('duenios:detalle', args=[cls.duenio.pk])

    def setUp(self):
        # Estas pantallas son solo para el personal.
        self.client.force_login(get_user_model().objects.create_user('recepcion', password='x', is_staff=True))

    def test_el_boton_aparece_deshabilitado(self):
        respuesta = self.client.get(self.detalle)
        self.assertNotContains(respuesta, self.url)
        self.assertContains(respuesta, 'disabled')

    def test_no_se_puede_abrir_el_formulario(self):
        respuesta = self.client.get(self.url)
        self.assertRedirects(respuesta, self.detalle)

    def test_no_se_puede_agregar_una_mascota_por_post(self):
        respuesta = self.client.post(self.url, {'nombre': 'Thor', 'raza': self.raza.pk, 'sexo': 'M'})
        self.assertRedirects(respuesta, self.detalle)
        self.assertFalse(Mascota.objects.exists())

    def test_reactivado_vuelve_a_poder_agregar(self):
        self.duenio.activo = True
        self.duenio.fecha_suspension = None
        self.duenio.motivo_suspension = ''
        self.duenio.save()
        self.assertEqual(self.client.get(self.url).status_code, 200)
