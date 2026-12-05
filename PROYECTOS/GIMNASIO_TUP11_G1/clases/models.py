from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.core.exceptions import ValidationError


class DiaSemana(models.IntegerChoices):
    LUNES = 1, 'Lunes'
    MARTES = 2, 'Martes'
    MIERCOLES = 3, 'Miércoles'
    JUEVES = 4, 'Jueves'
    VIERNES = 5, 'Viernes'
    SABADO = 6, 'Sábado'
    DOMINGO = 7, 'Domingo'


class actividad(models.TextChoices):
    BOXEO = 'Boxeo', 'Boxeo'
    CROSSFIT = 'Crossfit', 'Crossfit'
    PILATES = 'Pilates', 'Pilates'
    SPINNING = 'Spinning', 'Spinning'
    YOGA = 'Yoga', 'Yoga'
    ZUMBA = 'Zumba', 'Zumba'


class Clase(models.Model):
    actividad = models.CharField('actividad', max_length=20, choices=actividad.choices)
    dia = models.IntegerField('dia', choices=DiaSemana.choices)
    horario = models.TimeField()
    cupo_maximo = models.PositiveIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(20)],
    )

    class Meta:
        verbose_name = 'Clase'
        verbose_name_plural = 'Clases'
        ordering = ['actividad', 'dia', 'horario']
