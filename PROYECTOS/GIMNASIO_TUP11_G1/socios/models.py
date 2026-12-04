from django.db import models


class Socio(models.Model):
    nombre = models.CharField(max_length=100)
    apellido = models.CharField(max_length=100)
    dni = models.CharField(max_length=10, unique=True)
    fecha_alta = models.DateField(auto_now_add=True)

    def __str__(self):
        return f"{self.apellido}, {self.nombre}"
