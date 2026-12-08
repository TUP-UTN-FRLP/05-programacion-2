from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone

from clases.models import Clase
from socios.models import Socio


class Inscripcion(models.Model):
    # El socio no se puede eliminar si tiene inscripciones
    socio = models.ForeignKey(
        Socio, on_delete=models.PROTECT,
        related_name='inscripciones'
        )
    # La clase no se puede eliminar si tiene inscripciones
    clase = models.ForeignKey(
        Clase, on_delete=models.PROTECT,
        related_name='inscripciones'
        )
    fecha_inscripcion = models.DateField(
        'Fecha de inscripcion',
        default=timezone.localdate, editable=False,)

    class Meta:
        verbose_name = 'Inscripción'
        verbose_name_plural = 'Inscripciones'
        ordering = ['-fecha_inscripcion', '-id']
# Prevee que el socio pueda inscribirse a una clase mas de una vez.
        constraints = [
            models.UniqueConstraint(fields=['socio', 'clase'],
                                    name='unica_inscripcion')
        ]

    def clean(self):
        super().clean()
        if self.fecha_inscripcion and self.fecha_inscripcion > timezone.localdate():
            raise ValidationError({
                'fecha_inscripcion': 'La fecha de inscripción no puede ser posterior a la fecha actual.'
            })
        if self.socio_id and self.fecha_inscripcion and self.fecha_inscripcion < self.socio.fecha_alta:
            raise ValidationError({
                'fecha_inscripcion': 'La fecha de inscripción no puede ser anterior a la fecha de alta del socio.'
            })
        if self.clase_id:
            if self.clase.inscripciones.exclude(pk=self.pk).count() >= self.clase.cupo_maximo:
                raise ValidationError({
                    'clase': 'La clase no tiene cupos disponibles.'
                })
        if self.socio_id and not self.socio.activo:
            raise ValidationError({
                'socio': 'El socio está dado de baja.'
            })

    def __str__(self):
        return f"{self.socio} - {self.clase} - {self.fecha_inscripcion:%d/%m/%Y}"
