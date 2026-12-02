from django.db import models
from django.core.exceptions import ValidationError

import re

class Deporte(models.Model):
    nombre = models.CharField(
        max_length=50,
        unique=True,
        error_messages={
            'blank': 'El nombre del deporte es obligatorio.',
            'unique': 'Ya existe un deporte con ese nombre.',
        },
    )

    class Meta:
        verbose_name = 'deporte'
        verbose_name_plural = 'deportes'
        ordering = ['nombre']

    def __str__(self):
        return self.nombre

    def clean_fields(self, exclude=None):
        """Normaliza el nombre antes de que Django valide los campos
        deja un solo espacio entre palabras y saca los de los bordes
        """
        self.nombre = re.sub(r'\s+', ' ', self.nombre or '').strip()
        super().clean_fields(exclude=exclude)

    def clean(self):
        """Rechaza un nombre repetido aunque cambien las mayusculas."""
        repetido = Deporte.objects.filter(nombre__iexact=self.nombre).exclude(pk=self.pk)
        if repetido.exists():
            raise ValidationError({'nombre': 'Ya existe un deporte con ese nombre.'})