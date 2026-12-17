from django.core.validators import MinValueValidator
from django.db import models


class Evento(models.Model):
    CATEGORIAS = [
        ('recitales', 'Recitales'),
        ('fiesta', 'Fiesta/Disco'),
        ('teatro', 'Teatro'),
        ('standup', 'Stand Up'),
        ('festivales', 'Festivales'),
        ('otros', 'Otros'),
    ]

    nombre = models.CharField(max_length=100, unique=True)
    descripcion = models.TextField(blank=True, default='')
    lugar = models.CharField(max_length=100)
    categoria = models.CharField(max_length=20, choices=CATEGORIAS, default='otros')
    fecha = models.DateField()
    hora = models.TimeField()
    capacidad = models.IntegerField(validators=[MinValueValidator(1)])
    precio = models.DecimalField(max_digits=10, decimal_places=2,
        default=0, validators=[MinValueValidator(0)])
    imagen = models.ImageField(upload_to='eventos/', blank=True)

    def __str__(self):
        return f'{self.nombre.title()}, {self.lugar.title()}, {self.fecha}'
