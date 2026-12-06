#models de /asistentes
from django.db import models


class Asistente(models.Model):
    nombre = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    dni = models.CharField(max_length=8, unique=True)

    def __str__(self):
        return f"{self.email}, {self.nombre} ({self.dni})"
