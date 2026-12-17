from datetime import date, timedelta

from django.test import TestCase
from django.core.exceptions import ValidationError
from django.urls import reverse

from alumnos.models import Alumno
from cursos.admin import CursoAdminForm
from cursos.models import Curso, Profesores
from inscripciones.admin import InscripcionAdminForm
from inscripciones.models import Inscripcion
from inscripciones.servicios import (
    actualizar_inscripcion,
    crear_inscripcion,
    registrar_nota_final,
    reabrir_inscripcion,
)


class InscripcionModelValidationTests(TestCase):
    """Pruebas de validación del modelo Inscripcion (clean())."""

    def setUp(self):
        self.alumno = Alumno.objects.create(
            nombre="Juan",
            apellido="Pérez",
            dni="12345678",
            telefono="1134567890",
            fecha_nacimiento=date(1990, 5, 15),
            estado=True,
        )
        profesor = Profesores.objects.create(
            legajo="0001",
            DNI="87654321",
            nombre="María",
            apellido="Gómez",
            telefono="1130001111",
            mail="maria@babel.com",
            direccion="Av. Siempre Viva 742",
        )
        self.curso = Curso.objects.create(
            nombre="Inglés Intermedio",
            idioma="Inglés",
            nivel="Intermedio",
            cupo=30,
            descripcion="Curso intermedio",
            cuota_mensual=15000.00,
            profesor=profesor,
        )

    def _crear_inscripcion(self, **kwargs):
        defaults = {
            "alumno": self.alumno,
            "curso": self.curso,
            "fecha_inscripcion": date(2025, 3, 1),
            "anio_lectivo": 2025,
            "regularidad": True,
        }
        defaults.update(kwargs)
        return Inscripcion(**defaults)

    def test_inscripcion_valida_pasa_clean(self):
        """Caso válido: inscripción con datos correctos."""
        inscripcion = self._crear_inscripcion()
        try:
            inscripcion.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con inscripción válida.")

    def test_inscripcion_fecha_futura_no_valida(self):
        """Caso inválido: fecha de inscripción en el futuro."""
        # Fecha relativa: no caduca si los tests corren después de 2030
        futura = date.today() + timedelta(days=1)
        inscripcion = self._crear_inscripcion(
            fecha_inscripcion=futura,
            anio_lectivo=futura.year,
        )
        with self.assertRaises(ValidationError) as ctx:
            inscripcion.full_clean()
        self.assertIn("fecha_inscripcion", ctx.exception.message_dict)

    def test_inscripcion_fecha_hoy_pasa_clean(self):
        """Fecha de inscripción igual a hoy es válida (no es futura)."""
        hoy = date.today()
        inscripcion = self._crear_inscripcion(
            fecha_inscripcion=hoy,
            anio_lectivo=hoy.year,
        )
        try:
            inscripcion.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con fecha=hoy.")

    def test_inscripcion_anio_anterior_a_fecha_no_valido(self):
        """Caso inválido: año lectivo anterior al año de la fecha."""
        inscripcion = self._crear_inscripcion(
            fecha_inscripcion=date(2025, 6, 1),
            anio_lectivo=2024,
        )
        with self.assertRaises(ValidationError) as ctx:
            inscripcion.full_clean()
        self.assertIn("fecha_inscripcion", ctx.exception.message_dict)

    def test_inscripcion_nota_fuera_rango_bajo_no_valida(self):
        """Caso inválido: nota menor a 1 (requiere MinValueValidator(1) en el modelo)."""
        inscripcion = self._crear_inscripcion(nota_final=0)
        with self.assertRaises(ValidationError) as ctx:
            inscripcion.full_clean()
        self.assertIn("nota_final", ctx.exception.message_dict)

    def test_inscripcion_nota_fuera_rango_alto_no_valida(self):
        """Caso inválido: nota mayor a 10."""
        inscripcion = self._crear_inscripcion(nota_final=11)
        with self.assertRaises(ValidationError) as ctx:
            inscripcion.full_clean()
        self.assertIn("nota_final", ctx.exception.message_dict)

    def test_inscripcion_nota_valida_minima_pasa(self):
        """Caso válido: nota mínima (1)."""
        inscripcion = self._crear_inscripcion(nota_final=1)
        try:
            inscripcion.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con nota 1.")

    def test_inscripcion_nota_valida_maxima_pasa(self):
        """Caso válido: nota máxima (10)."""
        inscripcion = self._crear_inscripcion(nota_final=10)
        try:
            inscripcion.full_clean()
        except ValidationError:
            self.fail("full_clean() levantó ValidationError con nota 10.")

    def test_inscripcion_anio_lectivo_fuera_rango_no_valido(self):
        """Caso inválido: año lectivo fuera de rango (1900)."""
        inscripcion = self._crear_inscripcion(anio_lectivo=1900)
        with self.assertRaises(ValidationError) as ctx:
            inscripcion.full_clean()
        self.assertIn("anio_lectivo", ctx.exception.message_dict)


class ReglaNegocioCupoTests(TestCase):
    """R1: No se supera el cupo del curso."""

    def setUp(self):
        self.alumno1 = Alumno.objects.create(
            nombre="Ana", apellido="López", dni="11111111",
            telefono="1130000001", fecha_nacimiento=date(1995, 3, 10),
            estado=True,
        )
        self.alumno2 = Alumno.objects.create(
            nombre="Luis", apellido="Martínez", dni="22222222",
            telefono="1130000002", fecha_nacimiento=date(1992, 7, 20),
            estado=True,
        )
        profesor = Profesores.objects.create(
            legajo="0002", DNI="33333333", nombre="Pedro",
            apellido="Ruiz", telefono="1130000003",
            mail="pedro@babel.com", direccion="Calle 456",
        )
        self.curso = Curso.objects.create(
            nombre="Francés Básico", idioma="Francés",
            nivel="Básico", cupo=1,  # solo 1 lugar
            descripcion="Curso básico", cuota_mensual=12000.00,
            profesor=profesor,
        )

    def test_cupo_se_respeta_no_se_supera(self):
        """Caso válido: inscribir dentro del cupo."""
        inscripcion = crear_inscripcion(
            alumno=self.alumno1,
            curso=self.curso,
            fecha_inscripcion=date(2025, 3, 1),
            anio_lectivo=2025,
            regularidad=True,
        )
        self.assertIsNotNone(inscripcion.id_inscripcion)
        self.assertEqual(
            Inscripcion.objects.filter(curso=self.curso, regularidad=True).count(),
            1,
        )

    def test_cupo_no_se_supera_segundo_alumno(self):
        """Caso inválido: segundo alumno cuando cupo=1."""
        crear_inscripcion(
            alumno=self.alumno1,
            curso=self.curso,
            fecha_inscripcion=date(2025, 3, 1),
            anio_lectivo=2025,
            regularidad=True,
        )
        with self.assertRaises(ValidationError) as ctx:
            crear_inscripcion(
                alumno=self.alumno2,
                curso=self.curso,
                fecha_inscripcion=date(2025, 3, 15),
                anio_lectivo=2025,
                regularidad=True,
            )
        self.assertIn("curso", ctx.exception.message_dict)

    def test_cupo_no_cuenta_inscripciones_cerradas(self):
        """Inscripciones con regularidad=False no ocupan cupo."""
        inscripcion = crear_inscripcion(
            alumno=self.alumno1,
            curso=self.curso,
            fecha_inscripcion=date(2025, 3, 1),
            anio_lectivo=2025,
            regularidad=True,
        )
        # Cerrar la inscripción (libera cupo)
        inscripcion.regularidad = False
        inscripcion.save()
        # Ahora debería poder entrar otro alumno
        inscripcion2 = crear_inscripcion(
            alumno=self.alumno2,
            curso=self.curso,
            fecha_inscripcion=date(2025, 3, 15),
            anio_lectivo=2025,
            regularidad=True,
        )
        self.assertIsNotNone(inscripcion2.id_inscripcion)

    def test_editar_inscripcion_no_supera_cupo(self):
        crear_inscripcion(
            alumno=self.alumno1,
            curso=self.curso,
            fecha_inscripcion=date(2025, 3, 1),
            anio_lectivo=2025,
            regularidad=True,
        )
        otro_curso = Curso.objects.create(
            nombre="Italiano Básico",
            idioma="Italiano",
            nivel="Básico",
            horario="09:00-11:00",
            cupo=10,
            descripcion="Curso de italiano",
            cuota_mensual=12000,
        )
        inscripcion = crear_inscripcion(
            alumno=self.alumno2,
            curso=otro_curso,
            fecha_inscripcion=date(2025, 3, 2),
            anio_lectivo=2025,
            regularidad=True,
        )

        with self.assertRaises(ValidationError) as ctx:
            actualizar_inscripcion(
                inscripcion=inscripcion,
                alumno=self.alumno2,
                curso=self.curso,
                fecha_inscripcion=date(2025, 3, 2),
                anio_lectivo=2025,
                regularidad=True,
            )

        self.assertIn("curso", ctx.exception.message_dict)
        inscripcion.refresh_from_db()
        self.assertEqual(inscripcion.curso, otro_curso)

    def test_editar_inscripcion_excluye_su_propio_cupo(self):
        inscripcion = crear_inscripcion(
            alumno=self.alumno1,
            curso=self.curso,
            fecha_inscripcion=date(2025, 3, 1),
            anio_lectivo=2025,
            regularidad=True,
        )

        actualizada = actualizar_inscripcion(
            inscripcion=inscripcion,
            alumno=self.alumno1,
            curso=self.curso,
            fecha_inscripcion=date(2025, 3, 2),
            anio_lectivo=2025,
            regularidad=True,
        )

        self.assertEqual(actualizada.fecha_inscripcion, date(2025, 3, 2))

    def test_editar_inscripcion_no_repite_curso_activo(self):
        otro_curso = Curso.objects.create(
            nombre="Italiano Básico",
            idioma="Italiano",
            nivel="Básico",
            horario="09:00-11:00",
            cupo=10,
            descripcion="Curso de italiano",
            cuota_mensual=12000,
        )
        crear_inscripcion(
            alumno=self.alumno1,
            curso=otro_curso,
            fecha_inscripcion=date(2025, 3, 1),
            anio_lectivo=2025,
            regularidad=True,
        )
        inscripcion_cerrada = Inscripcion.objects.create(
            alumno=self.alumno1,
            curso=otro_curso,
            fecha_inscripcion=date(2024, 3, 1),
            anio_lectivo=2024,
            regularidad=False,
        )

        with self.assertRaises(ValidationError) as ctx:
            actualizar_inscripcion(
                inscripcion=inscripcion_cerrada,
                alumno=self.alumno1,
                curso=otro_curso,
                fecha_inscripcion=date(2025, 3, 2),
                anio_lectivo=2025,
                regularidad=True,
            )

        self.assertIn("alumno", ctx.exception.message_dict)

    def test_admin_rechaza_inscripcion_que_supera_cupo(self):
        crear_inscripcion(
            alumno=self.alumno1,
            curso=self.curso,
            fecha_inscripcion=date(2025, 3, 1),
            anio_lectivo=2025,
            regularidad=True,
        )
        form = InscripcionAdminForm(data={
            "alumno": self.alumno2.pk,
            "curso": self.curso.pk,
            "fecha_inscripcion": "2025-03-02",
            "anio_lectivo": 2025,
            "regularidad": True,
            "nota_final": "",
        })

        self.assertFalse(form.is_valid())
        self.assertIn("curso", form.errors)

    def test_editar_vista_rechaza_inscripcion_que_supera_cupo(self):
        crear_inscripcion(
            alumno=self.alumno1,
            curso=self.curso,
            fecha_inscripcion=date(2025, 3, 1),
            anio_lectivo=2025,
            regularidad=True,
        )
        otro_curso = Curso.objects.create(
            nombre="Italiano Básico",
            idioma="Italiano",
            nivel="Básico",
            horario="09:00-11:00",
            cupo=10,
            descripcion="Curso de italiano",
            cuota_mensual=12000,
        )
        inscripcion = crear_inscripcion(
            alumno=self.alumno2,
            curso=otro_curso,
            fecha_inscripcion=date(2025, 3, 2),
            anio_lectivo=2025,
            regularidad=True,
        )

        respuesta = self.client.post(
            reverse("editar_inscripcion", args=[inscripcion.pk]),
            {
                "alumno": self.alumno2.pk,
                "curso": self.curso.pk,
                "fecha_inscripcion": "2025-03-03",
                "anio_lectivo": "2025",
                "regularidad": "on",
            },
        )

        self.assertEqual(respuesta.status_code, 200)
        inscripcion.refresh_from_db()
        self.assertEqual(inscripcion.curso, otro_curso)

    def test_editar_curso_no_reduce_cupo_bajo_inscriptos_activos(self):
        self.curso.cupo = 2
        self.curso.save()
        for alumno in (self.alumno1, self.alumno2):
            crear_inscripcion(
                alumno=alumno,
                curso=self.curso,
                fecha_inscripcion=date(2025, 3, 1),
                anio_lectivo=2025,
                regularidad=True,
            )

        respuesta = self.client.post(
            reverse("editar_curso", args=[self.curso.pk]),
            {
                "nombre": self.curso.nombre,
                "idioma": self.curso.idioma,
                "nivel": self.curso.nivel,
                "horario": self.curso.horario,
                "cupo": "1",
                "descripcion": self.curso.descripcion,
                "cuota_mensual": str(self.curso.cuota_mensual),
            },
        )

        self.assertEqual(respuesta.status_code, 200)
        self.curso.refresh_from_db()
        self.assertEqual(self.curso.cupo, 2)

    def test_admin_no_reduce_cupo_bajo_inscriptos_activos(self):
        self.curso.cupo = 2
        self.curso.save()
        for alumno in (self.alumno1, self.alumno2):
            crear_inscripcion(
                alumno=alumno,
                curso=self.curso,
                fecha_inscripcion=date(2025, 3, 1),
                anio_lectivo=2025,
                regularidad=True,
            )
        form = CursoAdminForm(
            instance=self.curso,
            data={
                "nombre": self.curso.nombre,
                "idioma": self.curso.idioma,
                "nivel": self.curso.nivel,
                "horario": self.curso.horario,
                "cupo": "1",
                "descripcion": self.curso.descripcion,
                "cuota_mensual": str(self.curso.cuota_mensual),
                "profesor": self.curso.profesor.pk,
            },
        )

        self.assertFalse(form.is_valid())
        self.assertIn("cupo", form.errors)


class ReglaNegocioNotaTests(TestCase):
    """R2: La nota final va de 1 a 10."""

    def setUp(self):
        self.alumno = Alumno.objects.create(
            nombre="Carlos", apellido="Fernández", dni="44444444",
            telefono="1130000004", fecha_nacimiento=date(1993, 11, 5),
            estado=True,
        )
        profesor = Profesores.objects.create(
            legajo="0003", DNI="55555555", nombre="Laura",
            apellido="Sánchez", telefono="1130000005",
            mail="laura@babel.com", direccion="Calle 789",
        )
        self.curso = Curso.objects.create(
            nombre="Portugués Intermedio", idioma="Portugués",
            nivel="Intermedio", cupo=10,
            descripcion="Curso intermedio", cuota_mensual=13000.00,
            profesor=profesor,
        )
        self.inscripcion = Inscripcion.objects.create(
            alumno=self.alumno,
            curso=self.curso,
            fecha_inscripcion=date(2025, 3, 1),
            anio_lectivo=2025,
            regularidad=True,
        )

    def test_registrar_nota_1_pasa(self):
        """Caso válido: nota mínima (1)."""
        resultado = registrar_nota_final(inscripcion=self.inscripcion, nota=1)
        self.assertEqual(resultado.nota_final, 1)
        self.assertFalse(resultado.regularidad)

    def test_registrar_nota_10_pasa(self):
        """Caso válido: nota máxima (10)."""
        resultado = registrar_nota_final(inscripcion=self.inscripcion, nota=10)
        self.assertEqual(resultado.nota_final, 10)
        self.assertFalse(resultado.regularidad)

    def test_registrar_nota_0_no_valida(self):
        """Caso inválido: nota 0."""
        with self.assertRaises(ValidationError) as ctx:
            registrar_nota_final(inscripcion=self.inscripcion, nota=0)
        self.assertIn("nota_final", ctx.exception.message_dict)

    def test_registrar_nota_11_no_valida(self):
        """Caso inválido: nota 11."""
        with self.assertRaises(ValidationError) as ctx:
            registrar_nota_final(inscripcion=self.inscripcion, nota=11)
        self.assertIn("nota_final", ctx.exception.message_dict)

    def test_registrar_nota_none_pasa(self):
        """La nota es opcional: None se acepta y la inscripción se cierra."""
        resultado = registrar_nota_final(inscripcion=self.inscripcion, nota=None)
        self.assertIsNone(resultado.nota_final)
        self.assertFalse(resultado.regularidad)

    def test_registrar_nota_en_inscripcion_cerrada_no_valida(self):
        """Caso inválido: asignar nota a inscripción ya finalizada."""
        registrar_nota_final(inscripcion=self.inscripcion, nota=7)
        with self.assertRaises(ValidationError) as ctx:
            registrar_nota_final(inscripcion=self.inscripcion, nota=8)
        self.assertIn("regularidad", ctx.exception.message_dict)


class ReglaNegocioNoRepiteCursoTests(TestCase):
    """R3: Un alumno no repite un curso en el que ya está activo."""

    def setUp(self):
        self.alumno = Alumno.objects.create(
            nombre="Elena", apellido="Torres", dni="66666666",
            telefono="1130000006", fecha_nacimiento=date(1991, 8, 25),
            estado=True,
        )
        profesor = Profesores.objects.create(
            legajo="0004", DNI="77777777", nombre="Roberto",
            apellido="Díaz", telefono="1130000007",
            mail="roberto@babel.com", direccion="Calle 101",
        )
        self.curso = Curso.objects.create(
            nombre="Alemán Básico", idioma="Alemán",
            nivel="Básico", cupo=20,
            descripcion="Curso básico", cuota_mensual=14000.00,
            profesor=profesor,
        )

    def test_no_repite_curso_activo_pasa(self):
        """Caso válido: inscribir en un curso donde no está activo."""
        inscripcion = crear_inscripcion(
            alumno=self.alumno,
            curso=self.curso,
            fecha_inscripcion=date(2025, 3, 1),
            anio_lectivo=2025,
            regularidad=True,
        )
        self.assertIsNotNone(inscripcion.id_inscripcion)

    def test_no_repite_curso_activo_no_valida(self):
        """Caso inválido: intentar inscribir en curso donde ya está activo."""
        crear_inscripcion(
            alumno=self.alumno,
            curso=self.curso,
            fecha_inscripcion=date(2025, 3, 1),
            anio_lectivo=2025,
            regularidad=True,
        )
        with self.assertRaises(ValidationError) as ctx:
            crear_inscripcion(
                alumno=self.alumno,
                curso=self.curso,
                fecha_inscripcion=date(2025, 6, 1),
                anio_lectivo=2025,
                regularidad=True,
            )
        self.assertIn("alumno", ctx.exception.message_dict)


class ReglaNegocioAlumnoInactivoTests(TestCase):
    """R4: No se inscribe a un alumno con baja lógica (inactivo)."""

    def setUp(self):
        self.alumno_activo = Alumno.objects.create(
            nombre="Marta", apellido="Vega", dni="88888888",
            telefono="1130000008", fecha_nacimiento=date(1994, 2, 14),
            estado=True,
        )
        self.alumno_inactivo = Alumno.objects.create(
            nombre="Pablo", apellido="Ríos", dni="99999999",
            telefono="1130000009", fecha_nacimiento=date(1988, 9, 30),
            estado=False,
        )
        profesor = Profesores.objects.create(
            legajo="0005", DNI="11111112", nombre="Sofía",
            apellido="Morales", telefono="1130000010",
            mail="sofia@babel.com", direccion="Calle 202",
        )
        self.curso = Curso.objects.create(
            nombre="Italiano Avanzado", idioma="Italiano",
            nivel="Avanzado", cupo=15,
            descripcion="Curso avanzado", cuota_mensual=16000.00,
            profesor=profesor,
        )

    def test_inscribir_alumno_activo_pasa(self):
        """Caso válido: inscribir alumno activo."""
        inscripcion = crear_inscripcion(
            alumno=self.alumno_activo,
            curso=self.curso,
            fecha_inscripcion=date(2025, 3, 1),
            anio_lectivo=2025,
            regularidad=True,
        )
        self.assertIsNotNone(inscripcion.id_inscripcion)

    def test_inscribir_alumno_inactivo_no_valida(self):
        """Caso inválido: inscribir alumno inactivo."""
        with self.assertRaises(ValidationError) as ctx:
            crear_inscripcion(
                alumno=self.alumno_inactivo,
                curso=self.curso,
                fecha_inscripcion=date(2025, 3, 1),
                anio_lectivo=2025,
                regularidad=True,
            )
        self.assertIn("alumno", ctx.exception.message_dict)


class ReabrirInscripcionTests(TestCase):
    """Pruebas de reabrir inscripción para corregir nota."""

    def setUp(self):
        self.alumno = Alumno.objects.create(
            nombre="Lucía", apellido="Paz", dni="10101010",
            telefono="1130000011", fecha_nacimiento=date(1996, 4, 18),
            estado=True,
        )
        profesor = Profesores.objects.create(
            legajo="0006", DNI="20202020", nombre="Diego",
            apellido="Acosta", telefono="1130000012",
            mail="diego@babel.com", direccion="Calle 303",
        )
        self.curso = Curso.objects.create(
            nombre="Japonés Básico", idioma="Japonés",
            nivel="Básico", cupo=10,
            descripcion="Curso básico", cuota_mensual=17000.00,
            profesor=profesor,
        )
        self.inscripcion = Inscripcion.objects.create(
            alumno=self.alumno,
            curso=self.curso,
            fecha_inscripcion=date(2025, 3, 1),
            anio_lectivo=2025,
            regularidad=True,
        )

    def test_reabrir_inscripcion_cerrada_pasa(self):
        """Caso válido: reabrir inscripción cerrada."""
        registrar_nota_final(inscripcion=self.inscripcion, nota=6)
        self.assertFalse(self.inscripcion.regularidad)
        resultado = reabrir_inscripcion(inscripcion=self.inscripcion)
        self.assertTrue(resultado.regularidad)
        self.assertIsNone(resultado.nota_final)

    def test_reabrir_inscripcion_no_supera_cupo(self):
        self.curso.cupo = 1
        self.curso.save()
        registrar_nota_final(inscripcion=self.inscripcion, nota=6)
        otro_alumno = Alumno.objects.create(
            nombre="Pedro",
            apellido="García",
            dni="30303030",
            telefono="1130000030",
            fecha_nacimiento=date(1990, 1, 1),
            estado=True,
        )
        crear_inscripcion(
            alumno=otro_alumno,
            curso=self.curso,
            fecha_inscripcion=date(2025, 3, 2),
            anio_lectivo=2025,
            regularidad=True,
        )

        with self.assertRaises(ValidationError) as ctx:
            reabrir_inscripcion(inscripcion=self.inscripcion)

        self.assertIn("curso", ctx.exception.message_dict)

    def test_reabrir_inscripcion_ya_activa_no_valida(self):
        """Caso inválido: reabrir inscripción que ya está activa."""
        with self.assertRaises(ValidationError) as ctx:
            reabrir_inscripcion(inscripcion=self.inscripcion)
        self.assertIn("regularidad", ctx.exception.message_dict)
