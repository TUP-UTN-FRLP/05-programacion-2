from django.db import models
from geografia.models import Ciudad
from django.conf import settings

from .validaciones import validar_cliente, validar_dni, validar_nombre, validar_telefono


class Cliente(models.Model):
    nombre = models.CharField(max_length=100, validators=[validar_nombre])
    apellido = models.CharField(max_length=100, validators=[validar_nombre])
    telefono = models.CharField(max_length=20, validators=[validar_telefono])
    dni = models.CharField(max_length=8, validators=[validar_dni], unique=True)

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True,
        related_name='cliente', verbose_name='usuario', help_text='Cuenta de acceso vinculada (opcional).',
    )

    ciudad = models.ForeignKey(
        Ciudad, on_delete=models.PROTECT, null=True, blank=True,
        related_name='clientes_residentes', verbose_name='ciudad de residencia',
        help_text='Ciudad donde vive el cliente.',
    )
    ciudad_actual = models.ForeignKey(
        Ciudad, on_delete=models.PROTECT, null=True, blank=True,
        related_name='clientes_presentes', verbose_name='ciudad donde está ahora',
        help_text='Dónde está ahora (si es distinta de donde vive).',
    )

    class Meta:
        verbose_name = 'Cliente'
        verbose_name_plural = 'Clientes'
        ordering = ['apellido', 'nombre']

    def clean(self):
        validar_cliente(self)

    def save(self, *args, **kwargs):
        self.full_clean()  # Llama al método clean() antes de guardar
        super().save(*args, **kwargs)

    @property
    def zona_de_busqueda(self):
        """Ciudad usada por defecto para buscar canchas: la actual si la
        hay, si no la de residencia."""
        return self.ciudad_actual or self.ciudad

    def __str__(self):
        return f'{self.nombre} {self.apellido} (DNI: {self.dni})'
