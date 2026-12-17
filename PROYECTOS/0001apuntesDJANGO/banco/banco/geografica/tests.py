from django.test import TestCase

from .models import Departamento, Localidad, Provincia


class GeograficaRuteoTests(TestCase):
    """Apunte 05, pasos 3 y 4: rutas de geografica."""

    def test_inicio_responde_geografica_del_banco(self):
        respuesta = self.client.get("/geografica/")
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta["Content-Type"], "text/plain; charset=utf-8")
        self.assertEqual(respuesta.content.decode(), "Geográfica del Banco")


class GeograficaModeloTests(TestCase):
    """Apunte 04, paso 5: jerarquía Provincia -> Departamento -> Localidad."""

    def test_jerarquia_y_str(self):
        prov = Provincia.objects.create(codigo_georef="06", nombre="Buenos Aires")
        depto = Departamento.objects.create(
            codigo_georef="06441", nombre="La Plata", provincia=prov)
        loc = Localidad.objects.create(
            codigo_georef="06441030", nombre="La Plata", localidad=depto)
        self.assertEqual(str(prov), "Buenos Aires")
        self.assertEqual(str(depto), "La Plata (Buenos Aires)")
        self.assertEqual(str(loc), "La Plata")
        self.assertEqual(list(depto.localidades.all()), [loc])
