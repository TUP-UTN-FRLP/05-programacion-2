from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone

from clases.models import Clase, clases_superpuestas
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
        if (
            self.fecha_inscripcion
            and self.fecha_inscripcion > timezone.localdate()
        ):
            raise ValidationError({
                'fecha_inscripcion': 'La fecha de inscripción no puede '
                                     'ser posterior a la fecha actual.'
            })
        if (
            self.socio_id
            and self.fecha_inscripcion
            and self.fecha_inscripcion < self.socio.fecha_alta
        ):
            raise ValidationError({
                'fecha_inscripcion': 'La fecha de inscripción no puede '
                                     'ser anterior a la fecha de alta '
                                     'del socio.'
            })
        if self.clase_id:
            ocupados = self.clase.inscripciones.exclude(pk=self.pk).count()
            if ocupados >= self.clase.cupo_maximo:
                raise ValidationError({
                    'clase': 'La clase no tiene cupos disponibles.'
                })
        if self.socio_id and not self.socio.activo:
            raise ValidationError({
                'socio': 'El socio está dado de baja.'
            })
        if self.socio_id and self.clase_id:
            otras = Clase.objects.filter(
                inscripciones__socio=self.socio
            ).exclude(pk=self.clase_id)
            choques = clases_superpuestas(
                otras, self.clase.dias.all(), self.clase.horario
            )
            if choques:
                otra = choques[0]
                dias_choque = ', '.join(
                    str(dia) for dia in otra.dias.all()
                    if dia in self.clase.dias.all()
                )
                raise ValidationError({
                    'clase': f'El {dias_choque.lower()} se superpone con '
                             f'{otra.actividad} de las {otra.horario:%H:%M}, '
                             f'a la que ya está inscripto.'
                })

    def __str__(self):
        return (
            f'{self.socio} - {self.clase} - '
            f'{self.fecha_inscripcion:%d/%m/%Y}'
        )
