from django.db import models

# Create your models here.

#nombre, lugar, fecha, capacidad y precio

class Evento(models.Model):
    nombre = models.CharField(max_length=100, unique=True)
    lugar = models.CharField(max_length=50)
    fecha = models.DateField()
    capacidad = models.IntegerField()
    precio = models.DecimalField(max_digits=7, decimal_places=2, default=0)


class Provincia(models.Model):
    codigo_georef = models.CharField(max_length=20, unique=True)
    nombre = models.CharField(max_length=100)
    categoria = models.CharField(max_length=100, blank=True)


class Departamento(models.Model):
    cogigo_georef = models.CharField(max_length=20, unique=True)
    provincia = models.ForeignKey(Provincia, on_delete=models.PROTECT)


class Localidad(models.Model):
    codigo_georef = models.CharField(max_length=20, unique=True)
    departamento = models.ForeignKey(Departamento, on_delete=models.PROTECT)
    nombre = models.CharField(max_length=100)
    categoria = models.CharField(max_length=100, blank=True)
    # acá tal vez iría un models.OneToOneField() con lugar de evento.
    # y es acá porque un lugar tiene muchos eventos, y no al revés