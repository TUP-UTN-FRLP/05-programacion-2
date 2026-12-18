from django.conf import settings
from django.db import models

from .validadores import validar_dni


class Propietario(models.Model):
    nombre = models.CharField(max_length=100)
    dni = models.CharField('DNI', max_length=8, unique=True, validators=[validar_dni])
    email = models.EmailField()
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='propietario',
        help_text='Usuario con el que el propietario entra a "Mi cuenta".',
    )

    class Meta:
        verbose_name = 'propietario'
        verbose_name_plural = 'propietarios'
        ordering = ['nombre']

    def __str__(self):
        return f'{self.nombre} (DNI {self.dni})'