from datetime import time

from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.core.exceptions import ValidationError

HORA_MIN = time(6, 0)
HORA_MAX = time(22, 0)
DURACION_MINUTOS = 60


def _minutos(hora):
    """Pasa una hora a minutos desde las 00:00 (10:30 -> 630)."""
    return hora.hour * 60 + hora.minute


def se_pisan(horario_a, horario_b):
    """True si dos clases que empiezan a esas horas se superponen."""
    return abs(_minutos(horario_a) - _minutos(horario_b)) < DURACION_MINUTOS


def clases_superpuestas(clases, dias, horario):
    """Devuelve las clases que se pisan con esos días y horario."""
    candidatas = (
        clases.filter(dias__in=dias).distinct().prefetch_related('dias')
    )
    return [clase for clase in candidatas if se_pisan(clase.horario, horario)]


class DiaSemana(models.IntegerChoices):
    LUNES = 1, 'Lunes'
    MARTES = 2, 'Martes'
    MIERCOLES = 3, 'Miércoles'
    JUEVES = 4, 'Jueves'
    VIERNES = 5, 'Viernes'
    SABADO = 6, 'Sábado'
    DOMINGO = 7, 'Domingo'


class Actividad(models.TextChoices):
    BOXEO = 'Boxeo', 'Boxeo'
    CROSSFIT = 'Crossfit', 'Crossfit'
    PILATES = 'Pilates', 'Pilates'
    SPINNING = 'Spinning', 'Spinning'
    YOGA = 'Yoga', 'Yoga'
    ZUMBA = 'Zumba', 'Zumba'


class Dia(models.Model):
    numero = models.IntegerField('día', choices=DiaSemana.choices, unique=True)

    class Meta:
        verbose_name = 'Día'
        verbose_name_plural = 'Días'
        ordering = ['numero']

    def __str__(self):
        return self.get_numero_display()


class Clase(models.Model):
    actividad = models.CharField(
        'actividad', max_length=20, choices=Actividad.choices
    )
    dias = models.ManyToManyField(
        Dia, related_name='clases', verbose_name='días'
    )
    horario = models.TimeField()
    cupo_maximo = models.PositiveIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(20)],
    )
    entrenador = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True, blank=True,
        related_name='clases',
        limit_choices_to={'groups__name': 'Entrenadores'},
    )

    class Meta:
        verbose_name = 'Clase'
        verbose_name_plural = 'Clases'
        ordering = ['actividad', 'horario']
        permissions = [
            ('elegir_entrenador',
             'Puede elegir el entrenador y manejar todas las clases'),
        ]

    def get_dias_display(self):
        """Devuelve los días ordenados de lunes a domingo."""
        if not self.pk:
            return ''
        return ', '.join(str(dia) for dia in self.dias.all())

    def nombre_entrenador(self):
        """Nombre del entrenador para mostrar, o el usuario si no lo cargó."""
        if not self.entrenador:
            return 'Sin asignar'
        return self.entrenador.get_full_name() or self.entrenador.username

    @property
    def inscriptos(self):
        """Devuelve la cantidad de inscriptos a la clase."""
        return self.inscripciones.count()

    def cupos_disponibles(self):
        """Devuelve la cantidad de cupos disponibles para la clase."""
        return self.cupo_maximo - self.inscriptos

    def clean(self):
        super().clean()

        if self.horario and not (HORA_MIN <= self.horario <= HORA_MAX):
            raise ValidationError({
                'horario': f'El horario debe estar entre {HORA_MIN:%H:%M}'
                           f' y {HORA_MAX:%H:%M}.'
            })
        if (
            self.pk
            and self.cupo_maximo is not None
            and self.cupo_maximo < self.inscriptos
        ):
            raise ValidationError({
                'cupo_maximo': f'Ya hay {self.inscriptos} inscriptos a la '
                f'clase, no se puede reducir el cupo máximo a '
                f'{self.cupo_maximo}.'
                f'no se puede reducir el cupo máximo a {self.cupo_maximo}.'
            })

    def delete(self, *args, **kwargs):
        if self.pk and self.inscriptos > 0:
            raise ValidationError(
                f'No se puede eliminar la clase ya que tiene {self.inscriptos}'
                f' inscripto(s). Primero debés dar de baja sus inscripciones.'
            )
        return super().delete(*args, **kwargs)

    def __str__(self):
        return (
            f'{self.actividad} - {self.get_dias_display()} '
            f'{self.horario:%H:%M} - Cupos disponibles: '
            f'{self.cupos_disponibles()}'
        )
