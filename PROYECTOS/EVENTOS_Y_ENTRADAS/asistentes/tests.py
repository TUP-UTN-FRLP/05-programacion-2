from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from asistentes.models import Asistente


class AsistenteTests(TestCase):

    def test_str_muestra_apellido_en_mayusculas_nombre_titulado_y_email(self):
        # __str__ combina apellido en mayúsculas, nombre capitalizado y email
        asistente = Asistente(
            nombre='juan',
            apellido='perez',
            dni='12345678',
            email='juan@example.com',
        )
        self.assertEqual(str(asistente), 'PEREZ Juan juan@example.com')

    def test_dni_debe_ser_unico(self):
        # No se pueden guardar dos asistentes con el mismo DNI
        Asistente.objects.create(nombre='juan', apellido='perez', dni='44444444')
        with self.assertRaises(IntegrityError), transaction.atomic():
            Asistente.objects.create(nombre='maria', apellido='lopez', dni='44444444')

    def test_email_es_opcional(self):
        asistente = Asistente.objects.create(
            nombre='Ana',
            apellido='Gómez',
            dni='22222222',
        )

        self.assertEqual(asistente.email, '')
