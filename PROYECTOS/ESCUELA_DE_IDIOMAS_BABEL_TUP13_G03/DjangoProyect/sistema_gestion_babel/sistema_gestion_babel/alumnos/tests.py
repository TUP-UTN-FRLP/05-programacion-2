from datetime import date, timedelta

from dateutil.relativedelta import relativedelta
from django.test import TestCase
from django.core.exceptions import ValidationError

from alumnos.models import Alumno


class AlumnoModelValidationTests(TestCase):
    """Pruebas de validación del modelo Alumno (clean())."""

    def _crear_alumno(self, **kwargs):
        """Helper para crear un alumno con datos mínimos válidos."""
        defaults = {
            "nombre": "Juan",
            "apellido": "Pérez",
            "dni": "12345678",
            "telefono": "1134567890",
            "fecha_nacimiento": date(1990, 5, 15),
            "estado": True,
        }
        defaults.update(kwargs)
        return Alumno(**defaults)

    def _fecha_hace_anios(self, anios):
        """Fecha de hace N años, robusta ante años bisiestos."""
        return date.today() - relativedelta(years=anios)

    # ======================== CASOS VÁLIDOS ========================

    def test_alumno_valido_pasa_clean(self):
        alumno = self._crear_alumno()
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con alumno válido.")

    def test_alumno_dni_7_digitos_pasa_clean(self):
        alumno = self._crear_alumno(dni="1234567")
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con DNI de 7 dígitos.")

    def test_alumno_dni_8_digitos_pasa_clean(self):
        alumno = self._crear_alumno(dni="12345678")
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con DNI de 8 dígitos.")

    def test_alumno_nombre_con_acentos_pasa_clean(self):
        alumno = self._crear_alumno(nombre="María")
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con nombre con acentos.")

    def test_alumno_nombre_con_apostrofo_pasa_clean(self):
        alumno = self._crear_alumno(nombre="D'Angelo")
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con nombre con apóstrofe.")

    def test_alumno_nombre_con_guion_pasa_clean(self):
        alumno = self._crear_alumno(nombre="Jean-Pierre")
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con nombre con guión.")

    def test_alumno_nombre_con_espacio_interno_pasa_clean(self):
        alumno = self._crear_alumno(nombre="Ana Maria")
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con nombre con espacio.")

    def test_alumno_apellido_con_acentos_pasa_clean(self):
        alumno = self._crear_alumno(apellido="García")
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con apellido con acentos.")

    def test_alumno_apellido_con_apostrofo_pasa_clean(self):
        alumno = self._crear_alumno(apellido="O'Brien")
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con apellido con apóstrofe.")

    def test_alumno_apellido_compuesto_pasa_clean(self):
        alumno = self._crear_alumno(apellido="María del Carmen")
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con apellido compuesto.")

    def test_alumno_telefono_sin_prefijo_pasa_clean(self):
        alumno = self._crear_alumno(telefono="1134567890")
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con teléfono sin prefijo.")

    def test_alumno_telefono_con_prefijo_pasa_clean(self):
        alumno = self._crear_alumno(telefono="+5491134567890")
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con teléfono con prefijo.")

    def test_alumno_telefono_con_espacios_pasa_clean(self):
        alumno = self._crear_alumno(telefono="11 345 67890")
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con teléfono con espacios.")

    def test_alumno_telefono_con_guiones_pasa_clean(self):
        alumno = self._crear_alumno(telefono="113-456-7890")
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con teléfono con guiones.")

    def test_alumno_telefono_con_multiples_espacios_pasa_clean(self):
        alumno = self._crear_alumno(telefono="11 345 678 90")
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con teléfono con múltiples espacios.")

    def test_alumno_telefono_con_prefijo_54_pasa_clean(self):
        alumno = self._crear_alumno(telefono="+541134567890")
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con teléfono +54.")

    def test_alumno_telefono_con_prefijo_549_pasa_clean(self):
        alumno = self._crear_alumno(telefono="+5491134567890")
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con teléfono +549.")

    def test_alumno_edad_exactamente_18_anos_pasa_clean(self):
        """Borde inferior: cumple exactamente 18 años."""
        alumno = self._crear_alumno(fecha_nacimiento=self._fecha_hace_anios(18))
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con edad exacta de 18 años.")

    def test_alumno_edad_120_anos_pasa_clean(self):
        """Borde superior: alumno de 120 años."""
        alumno = self._crear_alumno(fecha_nacimiento=self._fecha_hace_anios(120))
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con edad de 120 años.")

    def test_alumno_18_anos_mas_un_dia_pasa_clean(self):
        """Cumple 18 años y un día (un día MÁS viejo que 18 exactos)."""
        alumno = self._crear_alumno(
            fecha_nacimiento=self._fecha_hace_anios(18) - timedelta(days=1)
        )
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con 18 años + 1 día.")

    def test_alumno_estado_true_pasa_clean(self):
        alumno = self._crear_alumno(estado=True)
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con estado=True.")

    def test_alumno_estado_false_pasa_clean(self):
        alumno = self._crear_alumno(estado=False)
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con estado=False.")

    def test_alumno_nombre_maximo_30_caracteres_pasa_clean(self):
        alumno = self._crear_alumno(nombre="A" * 30)
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con nombre de 30 chars.")

    def test_alumno_apellido_maximo_30_caracteres_pasa_clean(self):
        alumno = self._crear_alumno(apellido="B" * 30)
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con apellido de 30 chars.")

    def test_alumno_nombre_apellido_compuestos_pasa_clean(self):
        alumno = self._crear_alumno(
            nombre="María del Carmen",
            apellido="García López",
        )
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con nombre/apellido compuestos.")

    def test_alumno_nombre_con_una_letra_pasa_clean(self):
        alumno = self._crear_alumno(nombre="A")
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con nombre de 1 letra.")

    def test_alumno_apellido_con_una_letra_pasa_clean(self):
        alumno = self._crear_alumno(apellido="A")
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con apellido de 1 letra.")

    def test_alumno_nombre_con_enie_pasa_clean(self):
        alumno = self._crear_alumno(nombre="PeÑa")
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con nombre con Ñ.")

    def test_alumno_apellido_con_enie_pasa_clean(self):
        alumno = self._crear_alumno(apellido="Muñoz")
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con apellido con Ñ.")

    def test_alumno_nombre_con_acento_final_pasa_clean(self):
        alumno = self._crear_alumno(nombre="Joaquín")
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con nombre con acento final.")

    def test_alumno_apellido_con_acento_inicial_pasa_clean(self):
        alumno = self._crear_alumno(apellido="Álvarez")
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con apellido con acento inicial.")

    def test_alumno_fecha_1_de_enero_pasa_clean(self):
        alumno = self._crear_alumno(fecha_nacimiento=date(1990, 1, 1))
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con fecha 1 de enero.")

    def test_alumno_fecha_31_de_diciembre_pasa_clean(self):
        alumno = self._crear_alumno(fecha_nacimiento=date(1990, 12, 31))
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con fecha 31 de diciembre.")

    def test_alumno_fecha_29_de_febrero_pasa_clean(self):
        alumno = self._crear_alumno(fecha_nacimiento=date(1996, 2, 29))
        try:
            alumno.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con fecha bisiesta.")

    # ======================== VALIDACION DE DNI ========================

    def test_alumno_dni_muy_largo_no_valido(self):
        alumno = self._crear_alumno(dni="123456789")
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("dni", ctx.exception.message_dict)

    def test_alumno_dni_con_letras_no_valido(self):
        alumno = self._crear_alumno(dni="ABCDEFGH")
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("dni", ctx.exception.message_dict)

    def test_alumno_dni_con_caracteres_especiales_no_valido(self):
        alumno = self._crear_alumno(dni="12-345678")
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("dni", ctx.exception.message_dict)

    def test_alumno_dni_vacio_no_valido(self):
        alumno = self._crear_alumno(dni="")
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("dni", ctx.exception.message_dict)

    def test_alumno_dni_con_6_digitos_no_valido(self):
        alumno = self._crear_alumno(dni="123456")
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("dni", ctx.exception.message_dict)

    def test_alumno_dni_con_espacios_internos_no_valido(self):
        alumno = self._crear_alumno(dni="12 345678")
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("dni", ctx.exception.message_dict)

    def test_alumno_dni_normaliza_strip(self):
        """El DNI se normaliza eliminando espacios a los lados."""
        alumno = self._crear_alumno(dni=" 12345678 ")
        alumno.full_clean()
        self.assertEqual(alumno.dni, "12345678")

    # ======================== VALIDACION DE NOMBRE ========================

    def test_alumno_nombre_con_numero_no_valido(self):
        alumno = self._crear_alumno(nombre="Juan1")
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("nombre", ctx.exception.message_dict)

    def test_alumno_nombre_vacio_no_valido(self):
        alumno = self._crear_alumno(nombre="")
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("nombre", ctx.exception.message_dict)

    def test_alumno_nombre_solo_espacios_no_valido(self):
        alumno = self._crear_alumno(nombre="   ")
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("nombre", ctx.exception.message_dict)

    def test_alumno_nombre_con_caracteres_especiales_no_valido(self):
        alumno = self._crear_alumno(nombre="Juan@")
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("nombre", ctx.exception.message_dict)

    def test_alumno_nombre_con_simbolos_no_valido(self):
        alumno = self._crear_alumno(nombre="Juan$")
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("nombre", ctx.exception.message_dict)

    def test_alumno_nombre_con_underscore_no_valido(self):
        alumno = self._crear_alumno(nombre="Juan_Perez")
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("nombre", ctx.exception.message_dict)

    def test_alumno_nombre_mas_de_30_caracteres_no_valido(self):
        alumno = self._crear_alumno(nombre="A" * 31)
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("nombre", ctx.exception.message_dict)

    def test_alumno_nombre_normaliza_title_case(self):
        alumno = self._crear_alumno(nombre="maRiA")
        alumno.full_clean()
        self.assertEqual(alumno.nombre, "Maria")

    def test_alumno_nombre_minusculas_se_normaliza(self):
        alumno = self._crear_alumno(nombre="juan")
        alumno.full_clean()
        self.assertEqual(alumno.nombre, "Juan")

    def test_alumno_nombre_mayusculas_se_normaliza(self):
        alumno = self._crear_alumno(nombre="JUAN")
        alumno.full_clean()
        self.assertEqual(alumno.nombre, "Juan")

    def test_alumno_nombre_compuesto_se_normaliza(self):
        alumno = self._crear_alumno(nombre="maRiA del cARMEN")
        alumno.full_clean()
        self.assertEqual(alumno.nombre, "Maria Del Carmen")

    def test_alumno_nombre_con_acentos_se_normaliza(self):
        alumno = self._crear_alumno(nombre="maRíA")
        alumno.full_clean()
        self.assertEqual(alumno.nombre, "María")

    def test_alumno_nombre_con_dos_espacios_continuos_se_normaliza(self):
        alumno = self._crear_alumno(nombre="Juan  Maria")
        alumno.full_clean()
        self.assertEqual(alumno.nombre, "Juan Maria")

    def test_alumno_nombre_con_espacios_a_los_lados_se_normaliza(self):
        alumno = self._crear_alumno(nombre="  Juan  ")
        alumno.full_clean()
        self.assertEqual(alumno.nombre, "Juan")

    # ======================== VALIDACION DE APELLIDO ========================

    def test_alumno_apellido_con_numero_no_valido(self):
        alumno = self._crear_alumno(apellido="Pérez2")
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("apellido", ctx.exception.message_dict)

    def test_alumno_apellido_vacio_no_valido(self):
        alumno = self._crear_alumno(apellido="")
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("apellido", ctx.exception.message_dict)

    def test_alumno_apellido_solo_espacios_no_valido(self):
        alumno = self._crear_alumno(apellido="   ")
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("apellido", ctx.exception.message_dict)

    def test_alumno_apellido_con_caracteres_especiales_no_valido(self):
        alumno = self._crear_alumno(apellido="García!")
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("apellido", ctx.exception.message_dict)

    def test_alumno_apellido_con_underscore_no_valido(self):
        alumno = self._crear_alumno(apellido="Garcia_Lopez")
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("apellido", ctx.exception.message_dict)

    def test_alumno_apellido_mas_de_30_caracteres_no_valido(self):
        alumno = self._crear_alumno(apellido="A" * 31)
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("apellido", ctx.exception.message_dict)

    def test_alumno_apellido_normaliza_title_case(self):
        alumno = self._crear_alumno(apellido="gaRcÍa")
        alumno.full_clean()
        self.assertEqual(alumno.apellido, "García")

    def test_alumno_apellido_minusculas_se_normaliza(self):
        alumno = self._crear_alumno(apellido="lopez")
        alumno.full_clean()
        self.assertEqual(alumno.apellido, "Lopez")

    def test_alumno_apellido_mayusculas_se_normaliza(self):
        alumno = self._crear_alumno(apellido="LOPEZ")
        alumno.full_clean()
        self.assertEqual(alumno.apellido, "Lopez")

    def test_alumno_apellido_compuesto_se_normaliza(self):
        alumno = self._crear_alumno(apellido="gaRcÍa lOPEZ")
        alumno.full_clean()
        self.assertEqual(alumno.apellido, "García Lopez")

    def test_alumno_apellido_con_dos_espacios_continuos_se_normaliza(self):
        alumno = self._crear_alumno(apellido="García  López")
        alumno.full_clean()
        self.assertEqual(alumno.apellido, "García López")

    def test_alumno_apellido_con_espacios_a_los_lados_se_normaliza(self):
        alumno = self._crear_alumno(apellido="  Pérez  ")
        alumno.full_clean()
        self.assertEqual(alumno.apellido, "Pérez")

    # ======================== VALIDACION DE TELEFONO ========================

    def test_alumno_telefono_vacio_no_valido(self):
        alumno = self._crear_alumno(telefono="")
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("telefono", ctx.exception.message_dict)

    def test_alumno_telefono_solo_espacios_no_valido(self):
        alumno = self._crear_alumno(telefono="   ")
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("telefono", ctx.exception.message_dict)

    def test_alumno_telefono_con_letras_no_valido(self):
        alumno = self._crear_alumno(telefono="113456789a")
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("telefono", ctx.exception.message_dict)

    def test_alumno_telefono_demasiado_corto_no_valido(self):
        alumno = self._crear_alumno(telefono="12345")
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("telefono", ctx.exception.message_dict)

    def test_alumno_telefono_demasiado_largo_no_valido(self):
        alumno = self._crear_alumno(telefono="1234567890123456")
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("telefono", ctx.exception.message_dict)

    def test_alumno_telefono_con_caracteres_especiales_no_valido(self):
        alumno = self._crear_alumno(telefono="113-456*7890")
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("telefono", ctx.exception.message_dict)

    def test_alumno_telefono_con_arroba_no_valido(self):
        alumno = self._crear_alumno(telefono="1134567890@")
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("telefono", ctx.exception.message_dict)

    def test_alumno_telefono_normaliza_strip(self):
        alumno = self._crear_alumno(telefono=" 1134567890 ")
        alumno.full_clean()
        self.assertEqual(alumno.telefono, "1134567890")

    # ======================== VALIDACION DE FECHA DE NACIMIENTO ========================

    def test_alumno_menor_de_18_no_valido(self):
        """17 años: siempre menor de 18, sin importar cuándo corran los tests."""
        alumno = self._crear_alumno(fecha_nacimiento=self._fecha_hace_anios(17))
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("fecha_nacimiento", ctx.exception.message_dict)

    def test_alumno_fecha_futura_no_valido(self):
        alumno = self._crear_alumno(fecha_nacimiento=date.today() + timedelta(days=1))
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("fecha_nacimiento", ctx.exception.message_dict)

    def test_alumno_fecha_hoy_no_valido(self):
        alumno = self._crear_alumno(fecha_nacimiento=date.today())
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("fecha_nacimiento", ctx.exception.message_dict)

    def test_alumno_fecha_mas_de_120_anos_no_valido(self):
        alumno = self._crear_alumno(fecha_nacimiento=self._fecha_hace_anios(121))
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("fecha_nacimiento", ctx.exception.message_dict)

    def test_alumno_fecha_200_anos_no_valido(self):
        alumno = self._crear_alumno(fecha_nacimiento=self._fecha_hace_anios(200))
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("fecha_nacimiento", ctx.exception.message_dict)

    def test_alumno_fecha_nula_no_valido(self):
        alumno = self._crear_alumno(fecha_nacimiento=None)
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("fecha_nacimiento", ctx.exception.message_dict)

    # ======================== VALIDACIONES MULTIPLES ========================

    def test_alumno_varios_campos_invalidos_lanza_un_solo_error(self):
        alumno = self._crear_alumno(
            nombre="",
            apellido="",
            dni="ABCDEFGH",
            telefono="",
            fecha_nacimiento=self._fecha_hace_anios(17),
        )
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("nombre", ctx.exception.message_dict)
        self.assertIn("apellido", ctx.exception.message_dict)
        self.assertIn("dni", ctx.exception.message_dict)
        self.assertIn("telefono", ctx.exception.message_dict)
        self.assertIn("fecha_nacimiento", ctx.exception.message_dict)

    def test_alumno_todos_los_campos_nulos_lanza_error(self):
        alumno = Alumno(
            nombre=None,
            apellido=None,
            dni=None,
            telefono=None,
            fecha_nacimiento=None,
        )
        with self.assertRaises(ValidationError) as ctx:
            alumno.full_clean()
        self.assertIn("nombre", ctx.exception.message_dict)
        self.assertIn("apellido", ctx.exception.message_dict)
        self.assertIn("dni", ctx.exception.message_dict)
        self.assertIn("telefono", ctx.exception.message_dict)
        self.assertIn("fecha_nacimiento", ctx.exception.message_dict)

    # ======================== NORMALIZACION COMBINADA ========================

    def test_alumno_nombre_apellido_se_normalizan_juntos(self):
        alumno = self._crear_alumno(nombre="maRiA", apellido="gaRcÍa")
        alumno.full_clean()
        self.assertEqual(alumno.nombre, "Maria")
        self.assertEqual(alumno.apellido, "García")

    # ======================== COMPORTAMIENTO DE MODELO ========================

    def test_alumno_str_retorna_formato_esperado(self):
        alumno = self._crear_alumno()
        self.assertEqual(str(alumno), "Pérez, Juan")

    def test_alumno_str_con_apellido_compuesto(self):
        alumno = self._crear_alumno(apellido="María del Carmen")
        self.assertEqual(str(alumno), "María del Carmen, Juan")

    def test_alumno_guardar_en_base_de_datos(self):
        alumno = self._crear_alumno()
        alumno.full_clean()
        alumno.save()
        self.assertIsNotNone(alumno.id_alumno)
        alumno_db = Alumno.objects.get(id_alumno=alumno.id_alumno)
        self.assertEqual(alumno_db.nombre, "Juan")
        self.assertEqual(alumno_db.apellido, "Pérez")

    def test_alumno_estado_por_defecto_true(self):
        alumno = self._crear_alumno()
        alumno.full_clean()
        alumno.save()
        alumno_db = Alumno.objects.get(id_alumno=alumno.id_alumno)
        self.assertTrue(alumno_db.estado)

    def test_alumno_estado_puede_ser_false(self):
        alumno = self._crear_alumno(estado=False)
        alumno.full_clean()
        alumno.save()
        alumno_db = Alumno.objects.get(id_alumno=alumno.id_alumno)
        self.assertFalse(alumno_db.estado)

    def test_alumno_ordenamiento_por_apellido(self):
        Alumno.objects.create(
            nombre="Ana", apellido="Zarate", dni="12345678",
            telefono="1134567890", fecha_nacimiento=date(1990, 5, 15),
        )
        Alumno.objects.create(
            nombre="Carlos", apellido="Alvarez", dni="87654321",
            telefono="1134567890", fecha_nacimiento=date(1995, 3, 20),
        )
        alumnos = list(Alumno.objects.all())
        self.assertEqual(alumnos[0].apellido, "Alvarez")
        self.assertEqual(alumnos[1].apellido, "Zarate")

    def test_alumno_ordenamiento_por_nombre_mismo_apellido(self):
        Alumno.objects.create(
            nombre="Zoe", apellido="Garcia", dni="12345678",
            telefono="1134567890", fecha_nacimiento=date(1990, 5, 15),
        )
        Alumno.objects.create(
            nombre="Ana", apellido="Garcia", dni="87654321",
            telefono="1134567890", fecha_nacimiento=date(1995, 3, 20),
        )
        alumnos = list(Alumno.objects.filter(apellido="Garcia"))
        self.assertEqual(alumnos[0].nombre, "Ana")
        self.assertEqual(alumnos[1].nombre, "Zoe")

    def test_alumno_verbose_name(self):
        self.assertEqual(Alumno._meta.verbose_name, "alumno")

    def test_alumno_verbose_name_plural(self):
        self.assertEqual(Alumno._meta.verbose_name_plural, "alumnos")

    def test_alumno_id_autoincremental(self):
        """El id_alumno es autoincremental."""
        alumno1 = self._crear_alumno(nombre="Uno")
        alumno1.full_clean()
        alumno1.save()
        alumno2 = self._crear_alumno(nombre="Dos")
        alumno2.full_clean()
        alumno2.save()
        self.assertGreater(alumno2.id_alumno, alumno1.id_alumno)

    def test_alumno_eliminar_en_base_de_datos(self):
        alumno = self._crear_alumno()
        alumno.full_clean()
        alumno.save()
        id_alumno = alumno.id_alumno
        alumno.delete()
        self.assertFalse(Alumno.objects.filter(id_alumno=id_alumno).exists())

    def test_alumno_actualizar_en_base_de_datos(self):
        alumno = self._crear_alumno()
        alumno.full_clean()
        alumno.save()
        alumno.nombre = "Pedro"
        alumno.apellido = "Gómez"
        alumno.save()
        alumno_db = Alumno.objects.get(id_alumno=alumno.id_alumno)
        self.assertEqual(alumno_db.nombre, "Pedro")
        self.assertEqual(alumno_db.apellido, "Gómez")