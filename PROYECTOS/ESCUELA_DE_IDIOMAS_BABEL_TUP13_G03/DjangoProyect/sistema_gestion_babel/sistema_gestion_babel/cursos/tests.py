from decimal import Decimal

from django.test import TestCase
from django.core.exceptions import ValidationError
from cursos.models import Curso, Profesores


class _ProfesorFixtureMixin:
    """Helpers compartidos para crear profesores en tests."""

    def _crear_profesor(self, **kwargs):
        defaults = {
            "legajo": "ABCD1234",
            "DNI": "12345678",
            "nombre": "Carlos",
            "apellido": "López",
            "telefono": "1134567890",
            "mail": "carlos@babel.com",
            "direccion": "Calle 123",
        }
        defaults.update(kwargs)
        return Profesores(**defaults)

    def _crear_profesor_en_db(self, **kwargs):
        profesor = self._crear_profesor(**kwargs)
        profesor.full_clean()
        profesor.save()
        return profesor


class CursoModelValidationTests(_ProfesorFixtureMixin, TestCase):
    """Pruebas de validación del modelo Curso."""

    def _crear_curso(self, **kwargs):
        defaults = {
            "nombre": "Inglés Avanzado",
            "idioma": "Inglés",
            "nivel": "Avanzado",
            "cupo": 30,
            "descripcion": "Curso de inglés nivel avanzado",
            "cuota_mensual": 15000.00,
            "horario": "14:00-16:00",
        }
        defaults.update(kwargs)
        return Curso(**defaults)

    # ======================== CASOS VÁLIDOS ========================

    def test_curso_valido_pasa_clean(self):
        curso = self._crear_curso()
        try:
            curso.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con curso válido.")

    def test_curso_con_cupo_maximo_100_es_valido(self):
        curso = self._crear_curso(cupo=100)
        try:
            curso.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con cupo=100.")

    def test_curso_con_cupo_minimo_1_es_valido(self):
        curso = self._crear_curso(cupo=1)
        try:
            curso.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con cupo=1.")

    def test_curso_con_cuota_decimal_valida(self):
        curso = self._crear_curso(cuota_mensual=Decimal("99.99"))
        try:
            curso.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con cuota=99.99.")

    def test_curso_con_cuota_maxima_permitida_es_valida(self):
        curso = self._crear_curso(cuota_mensual=Decimal("99999999.99"))
        try:
            curso.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con cuota máxima.")

    def test_curso_nombre_con_acentos_es_valido(self):
        curso = self._crear_curso(nombre="Español para Extranjeros")
        try:
            curso.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con nombre con acentos.")

    def test_curso_nombre_con_guion_es_valido(self):
        curso = self._crear_curso(nombre="Inglés-Británico Intensivo")
        try:
            curso.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con nombre con guión.")

    def test_curso_nombre_con_comas_y_parentesis_es_valido(self):
        curso = self._crear_curso(nombre="Inglés, (Business) Level 1")
        try:
            curso.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con nombre con comas/paréntesis.")

    def test_curso_nombre_con_numeros_es_valido(self):
        """Números permitidos en nombre (el regex usa \\w, que incluye dígitos).

        Si en algún momento se decide que los nombres son solo-letras,
        hay que cambiar validar_nombre_curso Y este test Y el de 'Level 1'.
        """
        curso = self._crear_curso(nombre="Inglés 123")
        try:
            curso.full_clean()
        except ValidationError:
            self.fail("full_clean() rechazó un nombre con números.")

    def test_curso_idioma_con_espacio_es_valido(self):
        curso = self._crear_curso(idioma="Inglés Americano")
        try:
            curso.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con idioma compuesto.")

    def test_curso_nivel_con_numero_es_valido(self):
        curso = self._crear_curso(nivel="Intermedio B2")
        try:
            curso.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con nivel con número.")

    def test_curso_nivel_con_guion_es_valido(self):
        curso = self._crear_curso(nivel="Semi-Presencial")
        try:
            curso.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con nivel con guión.")

    def test_curso_descripcion_exactamente_10_caracteres_es_valida(self):
        """Borde inferior: exactamente 10 chars."""
        curso = self._crear_curso(descripcion="1234567890")
        try:
            curso.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con desc de 10 chars.")

    def test_curso_con_nombre_minimo_3_caracteres_es_valido(self):
        curso = self._crear_curso(nombre="ABC")
        try:
            curso.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con nombre de 3 chars.")

    def test_curso_con_idioma_minimo_3_caracteres_es_valido(self):
        """Borde inferior: exactamente 3 chars (antes era 'Alem' = 4)."""
        curso = self._crear_curso(idioma="Ale")
        try:
            curso.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con idioma de 3 chars.")

    def test_curso_con_nivel_minimo_2_caracteres_es_valido(self):
        curso = self._crear_curso(nivel="Al")
        try:
            curso.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con nivel de 2 chars.")

    def test_curso_con_nombre_maximo_150_caracteres_es_valido(self):
        nombre_max = "A" * 150
        curso = self._crear_curso(nombre=nombre_max)
        try:
            curso.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con nombre de 150 chars.")

    def test_curso_con_idioma_maximo_150_caracteres_es_valido(self):
        idioma_max = "B" * 150
        curso = self._crear_curso(idioma=idioma_max)
        try:
            curso.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con idioma de 150 chars.")

    def test_curso_con_nivel_maximo_50_caracteres_es_valido(self):
        nivel_max = "C" * 50
        curso = self._crear_curso(nivel=nivel_max)
        try:
            curso.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con nivel de 50 chars.")

    def test_curso_con_descripcion_maximo_255_caracteres_es_valida(self):
        desc_max = "D" * 255
        curso = self._crear_curso(descripcion=desc_max)
        try:
            curso.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con desc de 255 chars.")

    def test_curso_con_profesor_asociado_es_valido(self):
        profesor = self._crear_profesor_en_db()
        curso = self._crear_curso(profesor=profesor)
        try:
            curso.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con profesor asociado.")

    def test_curso_sin_profesor_es_valido(self):
        curso = self._crear_curso(profesor=None)
        try:
            curso.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError sin profesor.")

    # ======================== VALIDACION DE NOMBRE ========================

    def test_curso_nombre_vacio_no_valido(self):
        curso = self._crear_curso(nombre="")
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("nombre", ctx.exception.message_dict)

    def test_curso_nombre_con_un_solo_char_no_valido(self):
        curso = self._crear_curso(nombre="AB")
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("nombre", ctx.exception.message_dict)

    def test_curso_nombre_con_caracteres_especiales_no_valido(self):
        curso = self._crear_curso(nombre="Inglés@Avanzado!")
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("nombre", ctx.exception.message_dict)

    def test_curso_nombre_mas_de_150_caracteres_no_valido(self):
        curso = self._crear_curso(nombre="A" * 151)
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("nombre", ctx.exception.message_dict)

    def test_curso_nombre_solo_espacios_no_valido(self):
        curso = self._crear_curso(nombre="   ")
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("nombre", ctx.exception.message_dict)

    # ======================== VALIDACION DE IDIOMA ========================

    def test_curso_idioma_vacio_no_valido(self):
        curso = self._crear_curso(idioma="")
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("idioma", ctx.exception.message_dict)

    def test_curso_idioma_con_2_caracteres_no_valido(self):
        curso = self._crear_curso(idioma="In")
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("idioma", ctx.exception.message_dict)

    def test_curso_idioma_con_numeros_no_valido(self):
        curso = self._crear_curso(idioma="Inglés1")
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("idioma", ctx.exception.message_dict)

    def test_curso_idioma_con_caracteres_especiales_no_valido(self):
        curso = self._crear_curso(idioma="Inglés@!")
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("idioma", ctx.exception.message_dict)

    def test_curso_idioma_mas_de_150_caracteres_no_valido(self):
        curso = self._crear_curso(idioma="A" * 151)
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("idioma", ctx.exception.message_dict)

    def test_curso_idioma_solo_espacios_no_valido(self):
        curso = self._crear_curso(idioma="   ")
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("idioma", ctx.exception.message_dict)

    # ======================== VALIDACION DE NIVEL ========================

    def test_curso_nivel_vacio_no_valido(self):
        curso = self._crear_curso(nivel="")
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("nivel", ctx.exception.message_dict)

    def test_curso_nivel_con_1_caracter_no_valido(self):
        curso = self._crear_curso(nivel="A")
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("nivel", ctx.exception.message_dict)

    def test_curso_nivel_con_caracteres_especiales_no_valido(self):
        curso = self._crear_curso(nivel="Avanzado@!")
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("nivel", ctx.exception.message_dict)

    def test_curso_nivel_mas_de_50_caracteres_no_valido(self):
        curso = self._crear_curso(nivel="A" * 51)
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("nivel", ctx.exception.message_dict)

    def test_curso_nivel_solo_espacios_no_valido(self):
        curso = self._crear_curso(nivel="   ")
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("nivel", ctx.exception.message_dict)

    # ======================== VALIDACION DE HORARIO ========================

    def test_curso_horario_vacio_no_valido(self):
        curso = self._crear_curso(horario="")
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("horario", ctx.exception.message_dict)

    def test_curso_horario_solo_espacios_no_valido(self):
        curso = self._crear_curso(horario="   ")
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("horario", ctx.exception.message_dict)

    def test_curso_horario_muy_largo_no_valido(self):
        """Un horario absurdamente largo debe fallar validación."""
        curso = self._crear_curso(horario="A" * 500)
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("horario", ctx.exception.message_dict)

    def test_curso_horario_null_no_valido(self):
        """horario no admite None (a diferencia de profesor)."""
        curso = self._crear_curso(horario=None)
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("horario", ctx.exception.message_dict)

    # ======================== VALIDACION DE CUPO ========================

    def test_curso_cupo_cero_no_valido(self):
        curso = self._crear_curso(cupo=0)
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("cupo", ctx.exception.message_dict)

    def test_curso_cupo_negativo_no_valido(self):
        curso = self._crear_curso(cupo=-5)
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("cupo", ctx.exception.message_dict)

    def test_curso_cupo_mas_de_100_no_valido(self):
        curso = self._crear_curso(cupo=101)
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("cupo", ctx.exception.message_dict)

    def test_curso_cupo_extremadamente_alto_no_valido(self):
        curso = self._crear_curso(cupo=99999)
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("cupo", ctx.exception.message_dict)

    # ======================== VALIDACION DE DESCRIPCION ========================

    def test_curso_descripcion_vacia_no_valida(self):
        curso = self._crear_curso(descripcion="")
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("descripcion", ctx.exception.message_dict)

    def test_curso_descripcion_muy_corta_no_valida(self):
        curso = self._crear_curso(descripcion="Corta")
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("descripcion", ctx.exception.message_dict)

    def test_curso_descripcion_exactamente_9_caracteres_no_valida(self):
        """Borde superior del caso inválido: 9 chars."""
        curso = self._crear_curso(descripcion="123456789")
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("descripcion", ctx.exception.message_dict)

    def test_curso_descripcion_mas_de_255_caracteres_no_valida(self):
        curso = self._crear_curso(descripcion="A" * 256)
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("descripcion", ctx.exception.message_dict)

    def test_curso_descripcion_solo_espacios_no_valida(self):
        curso = self._crear_curso(descripcion="      ")
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("descripcion", ctx.exception.message_dict)

    # ======================== VALIDACION DE CUOTA MENSUAL ========================

    def test_curso_cuota_negativa_no_valida(self):
        curso = self._crear_curso(cuota_mensual=-100)
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("cuota_mensual", ctx.exception.message_dict)

    def test_curso_cuota_cero_no_valida(self):
        curso = self._crear_curso(cuota_mensual=Decimal("0"))
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("cuota_mensual", ctx.exception.message_dict)

    def test_curso_cuota_decimal_cero_no_valida(self):
        curso = self._crear_curso(cuota_mensual=Decimal("0.00"))
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("cuota_mensual", ctx.exception.message_dict)

    def test_curso_cuota_demasiado_alta_no_valida(self):
        curso = self._crear_curso(cuota_mensual=Decimal("100000000.00"))
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("cuota_mensual", ctx.exception.message_dict)

    def test_curso_cuota_extremadamente_alta_no_valida(self):
        curso = self._crear_curso(cuota_mensual=Decimal("999999999.99"))
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("cuota_mensual", ctx.exception.message_dict)

    # ======================== VALIDACIONES MULTIPLES ========================

    def test_curso_varios_campos_invalidos_lanza_un_solo_error(self):
        curso = self._crear_curso(
            nombre="",
            idioma="",
            nivel="",
            cupo=0,
            descripcion="corto",
            cuota_mensual=-100,
            horario="",
        )
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("nombre", ctx.exception.message_dict)
        self.assertIn("idioma", ctx.exception.message_dict)
        self.assertIn("nivel", ctx.exception.message_dict)
        self.assertIn("cupo", ctx.exception.message_dict)
        self.assertIn("descripcion", ctx.exception.message_dict)
        self.assertIn("cuota_mensual", ctx.exception.message_dict)
        self.assertIn("horario", ctx.exception.message_dict)

    def test_curso_todos_los_campos_nulos_lanza_error(self):
        curso = Curso(
            nombre=None,
            idioma=None,
            nivel=None,
            cupo=None,
            descripcion=None,
            cuota_mensual=None,
            horario=None,
        )
        with self.assertRaises(ValidationError) as ctx:
            curso.full_clean()
        self.assertIn("nombre", ctx.exception.message_dict)
        self.assertIn("idioma", ctx.exception.message_dict)
        self.assertIn("nivel", ctx.exception.message_dict)
        self.assertIn("cupo", ctx.exception.message_dict)
        self.assertIn("descripcion", ctx.exception.message_dict)
        self.assertIn("cuota_mensual", ctx.exception.message_dict)
        self.assertIn("horario", ctx.exception.message_dict)

    # ======================== NORMALIZACION ========================

    def test_curso_nombre_se_normaliza_a_title(self):
        curso = self._crear_curso(nombre="inglés avanzado")
        curso.full_clean()
        self.assertEqual(curso.nombre, "Inglés Avanzado")

    def test_curso_idioma_se_normaliza_a_title(self):
        curso = self._crear_curso(idioma="inglés")
        curso.full_clean()
        self.assertEqual(curso.idioma, "Inglés")

    def test_curso_nivel_se_normaliza_a_title(self):
        curso = self._crear_curso(nivel="avanzado")
        curso.full_clean()
        self.assertEqual(curso.nivel, "Avanzado")

    # ======================== COMPORTAMIENTO DE MODELO ========================

    def test_curso_str_retorna_formato_esperado(self):
        curso = self._crear_curso()
        self.assertEqual(str(curso), "Inglés Avanzado (Inglés - Avanzado)")

    def test_curso_guardar_en_base_de_datos(self):
        curso = self._crear_curso()
        curso.full_clean()
        curso.save()
        self.assertIsNotNone(curso.id_curso)
        curso_db = Curso.objects.get(id_curso=curso.id_curso)
        self.assertEqual(curso_db.nombre, "Inglés Avanzado")

    def test_curso_guardar_con_profesor_en_base_de_datos(self):
        profesor = self._crear_profesor_en_db()
        curso = self._crear_curso(profesor=profesor)
        curso.full_clean()
        curso.save()
        self.assertIsNotNone(curso.id_curso)
        self.assertEqual(curso.profesor, profesor)

    # ======================== RELACION OneToOne CON PROFESOR ========================

    def test_no_se_pueden_asociar_dos_cursos_al_mismo_profesor(self):
        """El OneToOne impide que un profesor tenga dos cursos."""
        profesor = self._crear_profesor_en_db()
        curso1 = self._crear_curso(profesor=profesor)
        curso1.full_clean()
        curso1.save()

        curso2 = self._crear_curso(nombre="Otro Curso", profesor=profesor)
        with self.assertRaises(ValidationError):
            curso2.full_clean()

    def test_multiples_cursos_sin_profesor_es_valido(self):
        """Varios cursos con profesor=None no chocan contra el OneToOne."""
        c1 = self._crear_curso(nombre="Curso A", profesor=None)
        c1.full_clean()
        c1.save()
        c2 = self._crear_curso(nombre="Curso B", profesor=None)
        try:
            c2.full_clean()
        except ValidationError:
            self.fail("Dos cursos sin profesor no deberían chocar con el OneToOne.")


class ProfesorModelValidationTests(_ProfesorFixtureMixin, TestCase):
    """Pruebas de validación del modelo Profesores."""

    # ======================== CASOS VÁLIDOS ========================

    def test_profesor_valido_pasa_clean(self):
        profesor = self._crear_profesor()
        try:
            profesor.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con profesor válido.")

    def test_profesor_legajo_con_letras_y_numeros_es_valido(self):
        profesor = self._crear_profesor(legajo="AB12")
        try:
            profesor.full_clean()
        except ValidationError:
            self.fail("full_clean() rechazó un legajo alfanumérico válido.")

    def test_profesor_telefono_con_guiones_es_valido(self):
        profesor = self._crear_profesor(telefono="11-3456-7890")
        try:
            profesor.full_clean()
        except ValidationError:
            self.fail("full_clean() rechazó un teléfono con guiones.")

    def test_profesor_mail_con_mayusculas_es_valido(self):
        profesor = self._crear_profesor(mail="Carlos@Babel.COM")
        try:
            profesor.full_clean()
        except ValidationError:
            self.fail("full_clean() rechazó un mail con mayúsculas.")

    # ======================== VALIDACION DE LEGAJO ========================

    def test_profesor_legajo_vacio_no_valido(self):
        profesor = self._crear_profesor(legajo="")
        with self.assertRaises(ValidationError) as ctx:
            profesor.full_clean()
        self.assertIn("legajo", ctx.exception.message_dict)

    def test_profesor_legajo_muy_corto_no_valido(self):
        profesor = self._crear_profesor(legajo="AB1")  # 3 chars, min 4
        with self.assertRaises(ValidationError) as ctx:
            profesor.full_clean()
        self.assertIn("legajo", ctx.exception.message_dict)

    def test_profesor_legajo_muy_largo_no_valido(self):
        profesor = self._crear_profesor(legajo="ABCD12345")  # 9 chars, max 8
        with self.assertRaises(ValidationError) as ctx:
            profesor.full_clean()
        self.assertIn("legajo", ctx.exception.message_dict)

    def test_profesor_legajo_con_caracteres_especiales_no_valido(self):
        profesor = self._crear_profesor(legajo="AB-123")
        with self.assertRaises(ValidationError) as ctx:
            profesor.full_clean()
        self.assertIn("legajo", ctx.exception.message_dict)

    def test_profesor_legajo_se_normaliza_a_uppercase(self):
        profesor = self._crear_profesor(legajo="abcd1234")
        profesor.full_clean()
        self.assertEqual(profesor.legajo, "ABCD1234")

    # ======================== VALIDACION DE DNI ========================

    def test_profesor_dni_vacio_no_valido(self):
        profesor = self._crear_profesor(DNI="")
        with self.assertRaises(ValidationError) as ctx:
            profesor.full_clean()
        self.assertIn("DNI", ctx.exception.message_dict)

    def test_profesor_dni_muy_corto_no_valido(self):
        profesor = self._crear_profesor(DNI="123456")  # 6 dígitos, min 7
        with self.assertRaises(ValidationError) as ctx:
            profesor.full_clean()
        self.assertIn("DNI", ctx.exception.message_dict)

    def test_profesor_dni_muy_largo_no_valido(self):
        profesor = self._crear_profesor(DNI="123456789")  # 9 dígitos, max 8
        with self.assertRaises(ValidationError) as ctx:
            profesor.full_clean()
        self.assertIn("DNI", ctx.exception.message_dict)

    def test_profesor_dni_con_letras_no_valido(self):
        profesor = self._crear_profesor(DNI="ABCDEFGH")
        with self.assertRaises(ValidationError) as ctx:
            profesor.full_clean()
        self.assertIn("DNI", ctx.exception.message_dict)

    # ======================== VALIDACION DE NOMBRE / APELLIDO ========================

    def test_profesor_nombre_vacio_no_valido(self):
        profesor = self._crear_profesor(nombre="")
        with self.assertRaises(ValidationError) as ctx:
            profesor.full_clean()
        self.assertIn("nombre", ctx.exception.message_dict)

    def test_profesor_nombre_con_numeros_no_valido(self):
        profesor = self._crear_profesor(nombre="Carlos123")
        with self.assertRaises(ValidationError) as ctx:
            profesor.full_clean()
        self.assertIn("nombre", ctx.exception.message_dict)

    def test_profesor_nombre_se_normaliza_a_title(self):
        profesor = self._crear_profesor(nombre="carlos")
        profesor.full_clean()
        self.assertEqual(profesor.nombre, "Carlos")

    def test_profesor_apellido_vacio_no_valido(self):
        profesor = self._crear_profesor(apellido="")
        with self.assertRaises(ValidationError) as ctx:
            profesor.full_clean()
        self.assertIn("apellido", ctx.exception.message_dict)

    def test_profesor_apellido_con_numeros_no_valido(self):
        profesor = self._crear_profesor(apellido="López2")
        with self.assertRaises(ValidationError) as ctx:
            profesor.full_clean()
        self.assertIn("apellido", ctx.exception.message_dict)

    def test_profesor_apellido_se_normaliza_a_title(self):
        profesor = self._crear_profesor(apellido="lópez")
        profesor.full_clean()
        self.assertEqual(profesor.apellido, "López")

    # ======================== VALIDACION DE TELEFONO ========================

    def test_profesor_telefono_vacio_no_valido(self):
        profesor = self._crear_profesor(telefono="")
        with self.assertRaises(ValidationError) as ctx:
            profesor.full_clean()
        self.assertIn("telefono", ctx.exception.message_dict)

    def test_profesor_telefono_muy_corto_no_valido(self):
        profesor = self._crear_profesor(telefono="12345")  # 5 dígitos, min 6
        with self.assertRaises(ValidationError) as ctx:
            profesor.full_clean()
        self.assertIn("telefono", ctx.exception.message_dict)

    def test_profesor_telefono_con_letras_no_valido(self):
        profesor = self._crear_profesor(telefono="abc1234567")
        with self.assertRaises(ValidationError) as ctx:
            profesor.full_clean()
        self.assertIn("telefono", ctx.exception.message_dict)

    # ======================== VALIDACION DE MAIL ========================

    def test_profesor_mail_vacio_no_valido(self):
        profesor = self._crear_profesor(mail="")
        with self.assertRaises(ValidationError) as ctx:
            profesor.full_clean()
        self.assertIn("mail", ctx.exception.message_dict)

    def test_profesor_mail_invalido_no_valido(self):
        profesor = self._crear_profesor(mail="noesunemail")
        with self.assertRaises(ValidationError) as ctx:
            profesor.full_clean()
        self.assertIn("mail", ctx.exception.message_dict)

    def test_profesor_mail_se_normaliza_a_lowercase(self):
        profesor = self._crear_profesor(mail="Carlos@Babel.COM")
        profesor.full_clean()
        self.assertEqual(profesor.mail, "carlos@babel.com")

    # ======================== VALIDACION DE DIRECCION ========================

    def test_profesor_direccion_vacia_no_valida(self):
        profesor = self._crear_profesor(direccion="")
        with self.assertRaises(ValidationError) as ctx:
            profesor.full_clean()
        self.assertIn("direccion", ctx.exception.message_dict)

    def test_profesor_direccion_muy_corta_no_valida(self):
        profesor = self._crear_profesor(direccion="Cll")  # 3 chars, min 5
        with self.assertRaises(ValidationError) as ctx:
            profesor.full_clean()
        self.assertIn("direccion", ctx.exception.message_dict)

    def test_profesor_direccion_mas_de_255_caracteres_no_valida(self):
        profesor = self._crear_profesor(direccion="A" * 256)
        with self.assertRaises(ValidationError) as ctx:
            profesor.full_clean()
        self.assertIn("direccion", ctx.exception.message_dict)

    # ======================== VALIDACIONES MULTIPLES ========================

    def test_profesor_varios_campos_invalidos_lanza_un_solo_error(self):
        profesor = self._crear_profesor(
            legajo="",
            DNI="",
            nombre="",
            apellido="",
            telefono="",
            mail="",
            direccion="",
        )
        with self.assertRaises(ValidationError) as ctx:
            profesor.full_clean()
        for campo in ("legajo", "DNI", "nombre", "apellido",
                      "telefono", "mail", "direccion"):
            self.assertIn(campo, ctx.exception.message_dict)

    def test_profesor_todos_los_campos_nulos_lanza_error(self):
        profesor = Profesores(
            legajo=None,
            DNI=None,
            nombre=None,
            apellido=None,
            telefono=None,
            mail=None,
            direccion=None,
        )
        with self.assertRaises(ValidationError) as ctx:
            profesor.full_clean()
        for campo in ("legajo", "DNI", "nombre", "apellido",
                      "telefono", "mail", "direccion"):
            self.assertIn(campo, ctx.exception.message_dict)

    # ======================== COMPORTAMIENTO DE MODELO ========================

    def test_profesor_str_retorna_formato_esperado(self):
        profesor = self._crear_profesor()
        self.assertEqual(str(profesor), "Carlos López")

    def test_profesor_guardar_en_base_de_datos(self):
        profesor = self._crear_profesor()
        profesor.full_clean()
        profesor.save()
        self.assertIsNotNone(profesor.id_profesor)
        profesor_db = Profesores.objects.get(id_profesor=profesor.id_profesor)
        self.assertEqual(profesor_db.nombre, "Carlos")