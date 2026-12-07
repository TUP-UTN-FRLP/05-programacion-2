from django.db import models

class Cancha(models.Model):
    numero_cancha = models.IntegerField()
    deporte = models.CharField(max_length=100)
    cantidad_jugadores = models.IntegerField()
    precio = models.DecimalField(max_digits=10, decimal_places=2)
    descripcion = models.CharField(max_length=255)

    def __str__(self):
        return f"Cancha {self.numero_cancha} - {self.deporte}"
