from django.db import models


class Cliente(models.Model):
    nombre = models.CharField(max_length=100)
    telefono = models.CharField(max_length=25)
    dni = models.CharField(max_length=8, unique=True)

    class Meta():
        verbose_name = "Cliente"
        verbose_name_plural = "Clientes"
        ordering = ["nombre"]

    def __str__(self):
        return f"Cliente: {self.nombre} (DNI {self.dni})"
