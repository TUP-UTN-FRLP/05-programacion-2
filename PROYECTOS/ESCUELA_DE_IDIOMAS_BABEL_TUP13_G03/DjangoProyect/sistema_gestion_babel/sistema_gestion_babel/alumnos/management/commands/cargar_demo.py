from datetime import date
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from alumnos.models import Alumno
from cursos.models import Curso, Profesores
from inscripciones.models import Inscripcion
from inscripciones.servicios import crear_inscripcion, registrar_nota_final


def _obtener_o_crear(modelo, identidad, valores):
    objeto = modelo.objects.filter(**identidad).first()
    if objeto is not None:
        return objeto, False

    objeto = modelo(**{**valores, **identidad})
    objeto.full_clean()
    objeto.save()
    return objeto, True


class Command(BaseCommand):
    help = "Carga datos de ejemplo para alumnos, cursos e inscripciones."

    @transaction.atomic
    def handle(self, *args, **options):
        hoy = timezone.localdate()
        anio_lectivo = hoy.year
        creados = {
            "alumnos": 0,
            "profesores": 0,
            "cursos": 0,
            "inscripciones": 0,
        }

        profesores = []
        datos_profesores = [
            {
                "legajo": "DEMO01",
                "DNI": "20000101",
                "nombre": "María",
                "apellido": "Gómez",
                "telefono": "+5491120000001",
                "mail": "maria.gomez@example.com",
                "direccion": "Avenida Demo 101",
            },
            {
                "legajo": "DEMO02",
                "DNI": "20000102",
                "nombre": "Jorge",
                "apellido": "Pérez",
                "telefono": "+5491120000002",
                "mail": "jorge.perez@example.com",
                "direccion": "Avenida Demo 202",
            },
            {
                "legajo": "DEMO03",
                "DNI": "20000103",
                "nombre": "Lucía",
                "apellido": "Ruiz",
                "telefono": "+5491120000003",
                "mail": "lucia.ruiz@example.com",
                "direccion": "Avenida Demo 303",
            },
        ]
        for datos in datos_profesores:
            profesor, creado = _obtener_o_crear(
                Profesores,
                {"DNI": datos["DNI"]},
                datos,
            )
            profesores.append(profesor)
            creados["profesores"] += creado

        datos_cursos = [
            {
                "nombre": "Inglés Inicial",
                "idioma": "Inglés",
                "nivel": "A1",
                "horario": "09:00-11:00",
                "cupo": 20,
                "descripcion": "Curso inicial de inglés.",
                "cuota_mensual": Decimal("25000.00"),
            },
            {
                "nombre": "Francés Intermedio",
                "idioma": "Francés",
                "nivel": "B1",
                "horario": "11:00-13:00",
                "cupo": 20,
                "descripcion": "Curso intermedio de francés.",
                "cuota_mensual": Decimal("27000.00"),
            },
            {
                "nombre": "Portugués Inicial",
                "idioma": "Portugués",
                "nivel": "A1",
                "horario": "14:00-16:00",
                "cupo": 20,
                "descripcion": "Curso inicial de portugués.",
                "cuota_mensual": Decimal("26000.00"),
            },
        ]
        cursos = []
        for datos, profesor in zip(datos_cursos, profesores):
            identidad = {
                "nombre": datos["nombre"],
                "idioma": datos["idioma"],
                "nivel": datos["nivel"],
            }
            curso, creado = _obtener_o_crear(
                Curso,
                identidad,
                {**datos, "profesor": profesor},
            )
            cursos.append(curso)
            creados["cursos"] += creado

        datos_alumnos = [
            ("30000101", "Ana", "Demo", 25, "+5491130000001"),
            ("30000102", "Bruno", "Ejemplo", 31, "+5491130000002"),
            ("30000103", "Carla", "Muestra", 42, "+5491130000003"),
        ]
        alumnos = []
        for dni, nombre, apellido, edad, telefono in datos_alumnos:
            alumno, creado = _obtener_o_crear(
                Alumno,
                {"dni": dni},
                {
                    "nombre": nombre,
                    "apellido": apellido,
                    "telefono": telefono,
                    "fecha_nacimiento": date(hoy.year - edad, 1, 1),
                    "estado": True,
                },
            )
            alumnos.append(alumno)
            creados["alumnos"] += creado

        inscripciones_demo = [
            (alumnos[0], cursos[0], None),
            (alumnos[1], cursos[0], None),
            (alumnos[2], cursos[1], Decimal("8.50")),
            (alumnos[0], cursos[2], None),
        ]
        for alumno, curso, nota in inscripciones_demo:
            identidad = {
                "alumno": alumno,
                "curso": curso,
                "anio_lectivo": anio_lectivo,
            }
            inscripcion = Inscripcion.objects.filter(**identidad).first()
            if inscripcion is None:
                inscripcion = crear_inscripcion(
                    alumno=alumno,
                    curso=curso,
                    fecha_inscripcion=hoy,
                    anio_lectivo=anio_lectivo,
                    regularidad=True,
                )
                creados["inscripciones"] += 1

            if nota is not None and inscripcion.regularidad:
                registrar_nota_final(inscripcion=inscripcion, nota=nota)

        resumen = ", ".join(
            f"{cantidad} {entidad}"
            for entidad, cantidad in creados.items()
        )
        self.stdout.write(
            self.style.SUCCESS(f"Datos demo listos. Nuevos registros: {resumen}.")
        )
