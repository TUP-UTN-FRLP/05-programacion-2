from django.db import models
from clientes.validaciones import (
    validar_nombre,
    validar_telefono,
    validar_dni,
)


class Cliente(models.Model):
    nombre = models.CharField(max_length=100, validators=[validar_nombre])
    telefono = models.CharField(max_length=25, validators=[validar_telefono])
    dni = models.CharField(max_length=8, unique=True, validators=[validar_dni])

    class Meta:
        verbose_name = "Cliente"
        verbose_name_plural = "Clientes"
        ordering = ["nombre"]

    def __str__(self):
        return f"Cliente: {self.nombre} (DNI {self.dni})"
