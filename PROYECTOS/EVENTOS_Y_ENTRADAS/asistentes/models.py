from django.core.exceptions import ValidationError
from django.db import models

from .validadores import (
    validador_dni,
    validador_nombre,
)


class Asistente(models.Model):
    TIPO_CHOICES = [
        ('regular', 'Regular'),
        ('vip', 'VIP'),
    ]

    nombre = models.CharField(max_length=100, validators=[validador_nombre])
    apellido = models.CharField(max_length=100, validators=[validador_nombre])
    dni = models.CharField(max_length=8, unique=True, validators=[validador_dni])
    email = models.EmailField(max_length=50, blank=True)
    tipo = models.CharField(max_length=10, choices=TIPO_CHOICES, default='regular')
    codigo_vip = models.CharField(max_length=7, unique=True, null=True, blank=True)

    def __str__(self):
        return f'{self.apellido.upper()} {self.nombre.title()} {self.email}'

    def clean(self):
        super().clean()
        if self.tipo == 'vip' and not self.codigo_vip:
            raise ValidationError({'codigo_vip': 'Los asistentes VIP necesitan un código.'})
        if self.tipo == 'regular' and self.codigo_vip:
            raise ValidationError({'codigo_vip': 'Solo los asistentes VIP pueden tener código.'})
