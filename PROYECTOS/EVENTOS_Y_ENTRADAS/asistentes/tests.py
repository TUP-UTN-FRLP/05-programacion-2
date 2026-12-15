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

    def test_vip_sin_codigo_lanza_validation_error(self):
        # Un asistente VIP debe tener código_vip
        asistente = Asistente(nombre='ana', apellido='gomez', dni='11111111', tipo='vip')
        with self.assertRaises(ValidationError) as ctx:
            asistente.clean()
        self.assertIn('codigo_vip', ctx.exception.message_dict)

    def test_regular_con_codigo_lanza_validation_error(self):
        # Solo los asistentes VIP pueden tener código_vip
        asistente = Asistente(
            nombre='ana',
            apellido='gomez',
            dni='22222222',
            tipo='regular',
            codigo_vip='ABC1234',
        )
        with self.assertRaises(ValidationError) as ctx:
            asistente.clean()
        self.assertIn('codigo_vip', ctx.exception.message_dict)

    def test_vip_con_codigo_pasa_clean(self):
        # Un VIP con código no genera errores en clean()
        asistente = Asistente(
            nombre='ana',
            apellido='gomez',
            dni='33333333',
            tipo='vip',
            codigo_vip='VIP0001',
        )
        try:
            asistente.clean()
        except ValidationError:
            self.fail('clean() no debería lanzar ValidationError para un VIP con código')

    def test_dni_debe_ser_unico(self):
        # No se pueden guardar dos asistentes con el mismo DNI
        Asistente.objects.create(nombre='juan', apellido='perez', dni='44444444')
        with self.assertRaises(IntegrityError), transaction.atomic():
            Asistente.objects.create(nombre='maria', apellido='lopez', dni='44444444')
