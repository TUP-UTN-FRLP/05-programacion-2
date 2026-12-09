from django.core.exceptions import ValidationError
from django.db import models

from .validators import validar_dni


class Cliente(models.Model):
    nombre = models.CharField(max_length=100)
    dni = models.CharField(max_length=8, unique=True, validators=[validar_dni])
    email = models.EmailField()

    def clean(self):
        if not self.nombre or not self.nombre.strip():
            raise ValidationError({"nombre": "El nombre es obligatorio."})

    def __str__(self):
        return f"{self.nombre} ({self.dni})"
