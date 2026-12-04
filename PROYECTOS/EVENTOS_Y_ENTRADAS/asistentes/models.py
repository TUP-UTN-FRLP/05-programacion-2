from django.db import models

from .validadores import (
    validador_dni,
    validador_nombre,
)


class Asistente(models.Model):
    nombre = models.CharField(max_length=100, validators=[validador_nombre])
    apellido = models.CharField(max_length=100, validators=[validador_nombre])
    dni = models.CharField(max_length=8, unique=True, validators=[validador_dni])
    email = models.EmailField(max_length=50, blank=True)

    def __str__(self):
        return f'{self.apellido} {self.nombre}, {self.email}'


class AsistenteRegular(Asistente):
    pass


class AsistenteVip(Asistente):
    codigo = models.CharField(max_length=7, unique=True)
