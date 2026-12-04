from django.core.validators import MinValueValidator
from django.db import models


class Evento(models.Model):
    nombre = models.CharField(max_length=100, unique=True)
    lugar = models.CharField(max_length=50)
    fecha = models.DateField()
    capacidad = models.IntegerField(validators=[MinValueValidator(1)])
    precio = models.DecimalField(max_digits=7, decimal_places=2,
        default=0, validators=[MinValueValidator(0)])

    def __str__(self):
        return f'{self.nombre}, {self.lugar}, {self.fecha}'



class Provincia(models.Model):
    codigo_georef = models.CharField(max_length=2, unique=True)
    categoria = models.CharField(max_length=100, blank=True)
    nombre = models.CharField(max_length=100)

    class Meta:
        verbose_name = 'provincia'
        verbose_name_plural = 'provincias'
        ordering = ['nombre']

    def __str__(self):
        return self.nombre


class Departamento(models.Model):
    codigo_georef = models.CharField(max_length=2, unique=True)
    categoria = models.CharField(max_length=100, blank=True) # partido / comuna
    nombre = models.CharField(max_length=100)
    provincia = models.ForeignKey(Provincia, on_delete=models.PROTECT, related_name='departamentos')

    class Meta:
        verbose_name = 'departamento'
        verbose_name_plural = 'departamentos'
        ordering = ['nombre']

    def __str__(self):
        return f'{self.nombre} ({self.provincia})'


class Localidad(models.Model):
    codigo_georef = models.CharField(max_length=20, unique=True)
    categoria = models.CharField(max_length=100, blank=True)
    nombre = models.CharField(max_length=100)
    provincia = models.ForeignKey(Provincia, on_delete=models.PROTECT)
    departamento = models.ForeignKey(Departamento, on_delete=models.PROTECT, related_name='localidades')
    # acá tal vez iría un models.OneToOneField() con lugar de evento.
    # y es acá porque un lugar tiene muchos eventos, y no al revés

    class Meta:
        verbose_name = 'localidad'
        verbose_name_plural = 'localidades'
        ordering = ['nombre']

    def __str__(self):
        return f'{self.nombre}, {self.departamento.categoria} de {self.departamento.nombre}'
