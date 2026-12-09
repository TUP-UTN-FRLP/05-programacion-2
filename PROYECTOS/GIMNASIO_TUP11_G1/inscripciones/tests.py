from datetime import datetime, time

from django.test import TestCase
from django.urls import reverse

from clases.models import Clase, Dia
from socios.models import Socio
from .servicios import inscribir_socio
from .vistas_socio import proxima_clase


class SemanaDelSocioTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.socio = Socio.objects.create(
            nombre='Ana', apellido='Paz', dni='30000000',
            telefono='2215550000',
        )
        cls.socio.clave_cambiada = True
        cls.socio.save()
        cls.yoga = Clase.objects.create(
            actividad='Yoga', horario=time(10), cupo_maximo=5
        )
        cls.yoga.dias.set(Dia.objects.filter(numero__in=[1, 3]))

    def setUp(self):
        self.client.force_login(self.socio.usuario)

    def test_la_clase_aparece_en_todos_sus_dias(self):
        inscribir_socio(self.socio, self.yoga)
        semana = self.client.get(reverse('mi_semana')).context['semana']
        con_clase = [numero for numero, _, clases in semana if clases]
        self.assertEqual(con_clase, [1, 3])

    def test_al_inscribirse_vuelve_al_mismo_dia(self):
        respuesta = self.client.post(
            reverse('anotarme', args=[self.yoga.pk]) + '?dia=3'
        )
        self.assertRedirects(
            respuesta, reverse('clases_disponibles') + '?dia=3'
        )
        self.assertTrue(self.socio.inscripciones.exists())

    def test_al_cancelar_deja_el_lugar(self):
        inscribir_socio(self.socio, self.yoga)
        respuesta = self.client.post(reverse('cancelar', args=[self.yoga.pk]))
        self.assertRedirects(respuesta, reverse('mi_semana'))
        self.assertFalse(self.socio.inscripciones.exists())

    def test_proxima_clase(self):
        dias = {numero: [] for numero in range(1, 8)}
        lunes = datetime(2026, 12, 7, 9)
        self.assertIsNone(proxima_clase(dias, lunes))
        dias[1] = [self.yoga]
        for ahora, cuando in (
            (lunes, 'Hoy'),
            (lunes.replace(hour=11), 'El lunes'),
            (lunes.replace(day=13), 'Mañana'),
        ):
            with self.subTest(ahora):
                self.assertEqual(proxima_clase(dias, ahora)['cuando'], cuando)
