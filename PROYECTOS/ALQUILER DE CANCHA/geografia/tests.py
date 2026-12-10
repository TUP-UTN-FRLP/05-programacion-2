from django.test import TestCase
from .models import Locacion, Provincia, Ciudad, Pais


class ValidacionesTestCase(TestCase):
    def test_rechaza_dos_provincias_con_mismo_nombre_en_un_pais(self):
        pais = Pais.objects.create(nombre="Argentina")
        Provincia.objects.create(nombre="Buenos Aires", pais=pais)
        with self.assertRaises(Exception):
            Provincia.objects.create(nombre="Buenos Aires", pais=pais)
