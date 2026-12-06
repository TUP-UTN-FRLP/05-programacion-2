#models de /eventos
from django.db import models

class Evento(models.Model):
    nombre = models.CharField(max_length=100, unique=True)
    lugar = models.CharField(max_length=50)
    fecha = models.DateField()
    capacidad = models.IntegerField()
    precio = models.DecimalField(max_digits=7, decimal_places=2, default=0)

    def __str__(self):
        return f"{self.nombre} ({self.fecha})"

    def lugares_disponibles(self):
        return self.capacidad - self.ticket_set.filter(estado=True).count()

    def esta_disponible(self):
        return self.lugares_disponibles() > 0


class Provincia(models.Model):
    codigo_georef = models.CharField(max_length=20, unique=True)
    nombre = models.CharField(max_length=100)
    categoria = models.CharField(max_length=100, blank=True)

    def __str__(self):
        return self.nombre


class Departamento(models.Model):
    cogigo_georef = models.CharField(max_length=20, unique=True)
    provincia = models.ForeignKey(Provincia, on_delete=models.PROTECT)

    def __str__(self):
        return f"Dpto. {self.cogigo_georef} ({self.provincia})"


class Localidad(models.Model):
    codigo_georef = models.CharField(max_length=20, unique=True)
    departamento = models.ForeignKey(Departamento, on_delete=models.PROTECT)
    nombre = models.CharField(max_length=100)
    categoria = models.CharField(max_length=100, blank=True)

    def __str__(self):
        return f"{self.nombre} ({self.departamento})"
