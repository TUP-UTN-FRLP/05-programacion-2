from django.db import models

from peluqueria.validadores import validar_dni, validar_nombre, validar_telefono


class Cliente(models.Model):
    """Persona que saca turnos en la peluquería (app 1: personas)."""

    nombre = models.CharField(max_length=60, validators=[validar_nombre])
    apellido = models.CharField(max_length=60, validators=[validar_nombre])
    dni = models.CharField('DNI', max_length=8, unique=True, validators=[validar_dni])
    telefono = models.CharField('teléfono', max_length=20, validators=[validar_telefono])
    email = models.EmailField('correo electrónico', blank=True)
    fecha_alta = models.DateField('fecha de alta', auto_now_add=True)

    class Meta:
        verbose_name = 'cliente'
        verbose_name_plural = 'clientes'
        ordering = ['apellido', 'nombre']

    def clean(self):
        # Normalizamos antes de validar unicidad y guardar.
        self.nombre = (self.nombre or '').strip().title()
        self.apellido = (self.apellido or '').strip().title()
        self.dni = (self.dni or '').strip()

    @property
    def nombre_completo(self):
        return f'{self.nombre} {self.apellido}'

    def __str__(self):
        return f'{self.apellido}, {self.nombre} (DNI {self.dni})'
