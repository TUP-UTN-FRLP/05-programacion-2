from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from peluqueria.validadores import validar_nombre, validar_telefono

DURACION_MINIMA = 10
DURACION_MAXIMA = 240


class Servicio(models.Model):
    """Lo que ofrece la peluquería: corte, color, peinado... (app 2: recursos)."""

    nombre = models.CharField(max_length=80, unique=True)
    descripcion = models.TextField('descripción', blank=True)
    duracion = models.PositiveSmallIntegerField(
        'duración (minutos)',
        validators=[
            MinValueValidator(DURACION_MINIMA, f'La duración mínima es de {DURACION_MINIMA} minutos.'),
            MaxValueValidator(DURACION_MAXIMA, f'La duración máxima es de {DURACION_MAXIMA} minutos.'),
        ],
    )
    precio = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'), 'El precio debe ser mayor que 0.')],
    )
    activo = models.BooleanField(default=True, help_text='Los servicios inactivos no se ofrecen en nuevos turnos.')

    class Meta:
        verbose_name = 'servicio'
        verbose_name_plural = 'servicios'
        ordering = ['nombre']

    def clean(self):
        self.nombre = (self.nombre or '').strip().capitalize()

    def __str__(self):
        return f'{self.nombre} ({self.duracion} min - ${self.precio})'


class Estilista(models.Model):
    """Profesional que atiende los turnos. Realiza uno o varios servicios."""

    nombre = models.CharField(max_length=60, validators=[validar_nombre])
    apellido = models.CharField(max_length=60, validators=[validar_nombre])
    telefono = models.CharField('teléfono', max_length=20, validators=[validar_telefono])
    servicios = models.ManyToManyField(
        Servicio,
        related_name='estilistas',
        help_text='Servicios que este estilista sabe realizar.',
    )
    activo = models.BooleanField(default=True, help_text='Los estilistas inactivos no reciben turnos nuevos.')

    class Meta:
        verbose_name = 'estilista'
        verbose_name_plural = 'estilistas'
        ordering = ['apellido', 'nombre']

    def clean(self):
        self.nombre = (self.nombre or '').strip().title()
        self.apellido = (self.apellido or '').strip().title()

    @property
    def nombre_completo(self):
        return f'{self.nombre} {self.apellido}'

    def realiza(self, servicio):
        """True si el estilista ofrece ese servicio."""
        return self.servicios.filter(pk=servicio.pk).exists()

    def __str__(self):
        return self.nombre_completo
