from django.test import TestCase

from .models import PersonaFisica, PersonaJuridica, Titular


class TitularesRuteoTests(TestCase):
    """Apunte 05, pasos 3 y 4: rutas de titulares."""

    def test_inicio_responde_titulares_del_banco(self):
        respuesta = self.client.get("/titulares/")
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta["Content-Type"], "text/plain; charset=utf-8")
        self.assertEqual(respuesta.content.decode(), "Titulares del Banco")


class TitularesModeloTests(TestCase):
    """Apunte 04, paso 3: __str__ de Titular muestra DNI o CUIT."""

    def test_titular_fisico_muestra_apellido_nombre_y_dni(self):
        pf = PersonaFisica.objects.create(
            nombre="Ana", apellido="García", dni="12345678", edad=30)
        self.assertEqual(str(Titular.objects.get(pk=pf.pk)),
                         "García, Ana (DNI 12345678)")

    def test_titular_juridico_muestra_nombre_y_cuit(self):
        pj = PersonaJuridica.objects.create(nombre="Pérez S.A.", cuit="30111111119")
        self.assertEqual(str(Titular.objects.get(pk=pj.pk)),
                         "Pérez S.A. (CUIT 30111111119)")

    def test_titular_sin_subclase_muestra_nombre(self):
        t = Titular.objects.create(nombre="Sin detalle")
        self.assertEqual(str(t), "Sin detalle")
