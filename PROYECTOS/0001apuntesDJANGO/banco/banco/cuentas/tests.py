from django.db import IntegrityError, transaction
from django.test import TestCase

from titulares.models import PersonaFisica

from .models import Cuenta, CuentaAhorro, Titularidad


class CuentasRuteoTests(TestCase):
    """Apunte 05, pasos 2 y 6: rutas de cuentas."""

    def test_inicio_responde_hola_mundo_en_texto_plano(self):
        respuesta = self.client.get("/cuentas/")
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta["Content-Type"], "text/plain; charset=utf-8")
        self.assertEqual(respuesta.content.decode(), "Hola mundo")

    def test_saludo_renderiza_plantilla_con_nombre(self):
        respuesta = self.client.get("/cuentas/saludo/")
        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, "cuentas/saludo.html")
        self.assertContains(respuesta, "Hola, Ana")


class CuentasModeloTests(TestCase):
    """Apunte 04, paso 1: Titularidad es la tabla intermedia de Cuenta.titular."""

    def setUp(self):
        self.titular = PersonaFisica.objects.create(
            nombre="Ana", apellido="García", dni="12345678", edad=30)

    def test_titularidad_unica_por_cuenta_y_titular(self):
        cuenta = Cuenta.objects.create(numero="00000000000001")
        Titularidad.objects.create(cuenta=cuenta, titular=self.titular)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Titularidad.objects.create(cuenta=cuenta, titular=self.titular)

    def test_relacion_muchos_a_muchos_pasa_por_titularidad(self):
        cuenta = CuentaAhorro.objects.create(numero="00000000000002")
        Titularidad.objects.create(cuenta=cuenta, titular=self.titular)
        # El manager devuelve la clase padre Cuenta, no CuentaAhorro: se compara por pk.
        self.assertEqual([c.pk for c in self.titular.cuentas.all()], [cuenta.pk])
        self.assertEqual([t.pk for t in cuenta.titular.all()], [self.titular.pk])

    def test_str_de_cuenta_de_ahorro(self):
        cuenta = CuentaAhorro.objects.create(numero="00000000000003")
        self.assertEqual(str(cuenta), "Caja de ahorro 00000000000003")
