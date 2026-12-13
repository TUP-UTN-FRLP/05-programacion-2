from datetime import date

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from .models import Duenio, PersonaFisica, PersonaJuridica


# -------------------------------------------------------------------
# Funciones auxiliares de prueba 
# -------------------------------------------------------------------
def fisica(**cambios):
    datos = dict(
        nombre='Juan',
        apellido='Perez',
        dni='12345678',
        cuit_cuil='20123456786',
        fecha_nacimiento=date(1990, 1, 1),
    )
    datos.update(cambios)
    return PersonaFisica(**datos)


def validar(objeto):
    objeto.full_clean(exclude=['duenio_ptr'])


# -------------------------------------------------------------------
# 1. Pruebas de Persona Física
# -------------------------------------------------------------------
class ValidacionesPersonaFisicaTests(TestCase):

    def test_datos_correctos_pasan(self):
        validar(fisica())

    def test_nombre_con_numeros_falla(self):
        with self.assertRaises(ValidationError) as ctx:
            validar(fisica(nombre='Juan3'))
        self.assertIn('nombre', ctx.exception.message_dict)

    def test_apellido_con_simbolos_falla(self):
        with self.assertRaises(ValidationError) as ctx:
            validar(fisica(apellido='Perez!'))
        self.assertIn('apellido', ctx.exception.message_dict)

    def test_dni_con_letras_falla(self):
        with self.assertRaises(ValidationError) as ctx:
            validar(fisica(dni='12ab5678'))
        self.assertIn('dni', ctx.exception.message_dict)

    def test_dni_demasiado_corto_falla(self):
        with self.assertRaises(ValidationError) as ctx:
            validar(fisica(dni='12345'))
        self.assertIn('dni', ctx.exception.message_dict)

    def test_cuit_con_verificador_incorrecto_falla(self):
        with self.assertRaises(ValidationError) as ctx:
            validar(fisica(cuit_cuil='20123456787'))
        self.assertIn('cuit_cuil', ctx.exception.message_dict)

    def test_telefono_con_guiones_se_acepta_y_se_limpia(self):
        persona = fisica(telefono='11-2345-6789')
        validar(persona)
        self.assertEqual(persona.telefono, '1123456789')

    def test_telefono_con_letras_falla(self):
        with self.assertRaises(ValidationError) as ctx:
            validar(fisica(telefono='11abc23456789'))
        self.assertIn('telefono', ctx.exception.message_dict)    

    def test_limpia_espacios_y_mayusculas(self):
        persona = fisica(
            nombre='  juan   pEREZ ',
            apellido='  gOMEZ ',
            telefono='11 2345 6789',
            email='JUAN@Mail.COM',
        )
        validar(persona)
        self.assertEqual(persona.nombre, 'Juan Perez')
        self.assertEqual(persona.apellido, 'Gomez')
        self.assertEqual(persona.telefono, '1123456789')
        self.assertEqual(persona.email, 'juan@mail.com')

    def test_duenio_activo_con_motivo_suspension_falla(self):
        persona = fisica(activo=True, motivo_suspension='BAJA')
        with self.assertRaises(ValidationError):
            validar(persona)

    def test_duenio_suspendido_sin_motivo_falla(self):
        persona = fisica(
            activo=False, fecha_suspension=None, motivo_suspension=''
        )
        with self.assertRaises(ValidationError):
            validar(persona)

    def test_duenio_suspendido_con_datos_completos_pasa(self):
        persona = fisica(
            activo=False,
            fecha_suspension=timezone.now(),
            motivo_suspension='BAJA',
        )
        validar(persona)


# -------------------------------------------------------------------
# 2. Pruebas de Persona Jurídica
# -------------------------------------------------------------------
class ValidacionesPersonaJuridicaTests(TestCase):

    def test_razon_social_correcta_pasa(self):
        validar(
            PersonaJuridica(
                nombre='Veterinaria Sur SA', cuit_cuil='30712345671'
            )
        )

    def test_razon_social_con_simbolos_falla(self):
        with self.assertRaises(ValidationError) as ctx:
            validar(PersonaJuridica(nombre='@@@', cuit_cuil='30712345671'))
        self.assertIn('nombre', ctx.exception.message_dict)

    def test_razon_social_con_numeros_y_puntos_pasa(self):
        validar(
            PersonaJuridica(
                nombre='Clínica 24hs S.R.L.', cuit_cuil='30712345671'
            )
        )

    def test_cuit_juridica_verificador_incorrecto_falla(self):
        with self.assertRaises(ValidationError) as ctx:
            validar(
                PersonaJuridica(nombre='Empresa SA', cuit_cuil='30712345672')
            )
        self.assertIn('cuit_cuil', ctx.exception.message_dict)


# -------------------------------------------------------------------
# 3. Pruebas de Unicidad en Base de Datos (Regla unique=True)
# -------------------------------------------------------------------
class UnicidadBaseDeDatosTests(TestCase):

    def test_dni_duplicado_lanza_integrity_error(self):
        fisica(dni='38451920', cuit_cuil='20384519203').save()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                fisica(dni='38451920', cuit_cuil='20999999999').save()

    def test_cuit_cuil_duplicado_lanza_integrity_error(self):
        fisica(cuit_cuil='20384519203', dni='38451920').save()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PersonaJuridica(
                    nombre='Otra SA', cuit_cuil='20384519203'
                ).save()
