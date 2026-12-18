from django.core.exceptions import ValidationError
from django.db import models
from .validaciones import (validar_codigo_postal,
                           validar_extension_nombre,
                           validar_extension_texto,
                           validar_nombre_no_se_repite)

class Sede(models.Model):
    nombre = models.CharField(max_length=100,
                                help_text="Campo obligatorio. Nombre de la sede",
                                validators=[validar_extension_nombre])
    direccion = models.CharField(max_length=200,
                                help_text="Campo obligatorio. Dirección de la sede",
                                validators=[validar_extension_texto])
    ciudad = models.ForeignKey('Ciudad', on_delete=models.PROTECT, related_name='sedes')

    class Meta:
        verbose_name = "Sede"
        verbose_name_plural = "Sedes"
        ordering = ['nombre']

    def __str__(self):
        return self.nombre


class Ciudad(models.Model):
    nombre = models.CharField(max_length=100,
                                help_text="Campo obligatorio. Nombre de la ciudad",
                                validators=[validar_extension_nombre])
    cod_postal = models.CharField(max_length=10,
                                help_text="Código postal de la ciudad. Ejemplo: 1234 o 1234-5678",
                                validators=[validar_codigo_postal])
    provincia = models.ForeignKey('Provincia', on_delete=models.PROTECT, related_name='ciudades')

    class Meta:
        verbose_name = "Ciudad"
        verbose_name_plural = "Ciudades"
        ordering = ['nombre']
        constraints = [
            models.UniqueConstraint(fields=['nombre', 'provincia'],
                                name='unique_ciudad_por_provincia')
        ]

    def __str__(self):
        return f'{self.nombre} - {self.provincia.nombre} ({self.provincia.pais.nombre})'


class Provincia(models.Model):
    nombre = models.CharField(max_length=100,
                                help_text="Campo obligatorio. Nombre de la provincia",
                                validators=[validar_extension_nombre])
    pais = models.ForeignKey('Pais', on_delete=models.PROTECT, related_name='provincias')
    
    class Meta:
        verbose_name = "Provincia"
        verbose_name_plural = "Provincias"
        ordering = ['nombre']
        constraints = [
            models.UniqueConstraint(fields=['nombre', 'pais'],
                                    name='unique_provincia_por_pais')
        ]

    def __str__(self):
        return f'{self.nombre} ({self.pais.nombre})'


class Pais(models.Model):
    nombre = models.CharField(max_length=100, unique=True,
                              help_text="Campo obligatorio. Nombre del país",
                              validators=[validar_extension_nombre])

    class Meta:
        verbose_name = "País"
        verbose_name_plural = "Países"
        ordering = ['nombre']

    def clean(self):
        if self.nombre:
            try:
                validar_nombre_no_se_repite(self.nombre, Pais, excluir_pk=self.pk)
            except ValidationError as e:
                raise ValidationError({'nombre': e.messages})

    def __str__(self):
        return self.nombre
