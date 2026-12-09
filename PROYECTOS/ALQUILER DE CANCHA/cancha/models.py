from django.db import models
from django.core.validators import MinValueValidator


class Cancha(models.Model):
    numero_cancha = models.IntegerField(validators=[MinValueValidator(0)])
    deporte = models.CharField(max_length=100)
    cantidad_jugadores = models.IntegerField(validators=[MinValueValidator(1)])
    precio = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    descripcion = models.CharField(max_length=255)
    sede = models.ForeignKey('geografia.Sede', on_delete=models.PROTECT, related_name='canchas')

    class Meta:
        ordering = ["numero_cancha"]
        verbose_name = "cancha"
        verbose_name_plural = "canchas"

    def __str__(self):
        return f"Cancha {self.numero_cancha} - {self.deporte}"
