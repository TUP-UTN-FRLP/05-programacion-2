from django.db import models
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone


class Inscripcion(models.Model):
    id_inscripcion = models.AutoField(primary_key=True)
    alumno = models.ForeignKey(
        "alumnos.Alumno",
        on_delete=models.PROTECT,
        db_column="id_alumno",
    )
    curso = models.ForeignKey(
        "cursos.Curso",
        on_delete=models.PROTECT,
        db_column="id_curso",
    )
    fecha_inscripcion = models.DateField()
    nota_final = models.DecimalField(
        max_digits=4, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(10)],

    )
    anio_lectivo = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(2000), MaxValueValidator(2100)],)
    regularidad = models.BooleanField(default=True)

    class Meta:
        db_table = "INSCRIPCIONES"
        verbose_name = "inscripción"
        verbose_name_plural = "inscripciones"
        constraints = [
            models.UniqueConstraint(
                fields=["alumno", "curso", "anio_lectivo"],
                name="unique_alumno_curso_anio",
            )
        ]

    def __str__(self):
        return f"{self.alumno} - {self.curso} ({self.anio_lectivo})"

    def clean(self):
        super().clean()
        errores = {}
        hoy = timezone.now().date()
        if self.fecha_inscripcion and self.fecha_inscripcion > hoy:
            errores["fecha_inscripcion"] = (
                "La fecha de inscripción no puede ser futura."
            )

        # La fecha de inscripción debe corresponder al año lectivo indicado.
        if self.fecha_inscripcion and self.anio_lectivo:
            if self.anio_lectivo < self.fecha_inscripcion.year:
                errores["fecha_inscripcion"] = (
                    f"El año lectivo ({self.anio_lectivo}) no puede ser anterior " # noqa
                    f"al año de la fecha de inscripción "
                    f"({self.fecha_inscripcion.year})."
                )

        if errores:
            raise ValidationError(errores)
