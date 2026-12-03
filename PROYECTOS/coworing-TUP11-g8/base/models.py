"""
Modelos de datos de la aplicación base.

Almacena la información institucional de la empresa propietaria del espacio de coworking.
"""

from datetime import time
from django.core.validators import MinLengthValidator, MaxLengthValidator
from django.db import models
from .validadores import (
    validador_cuit_empresa,
    validador_telefono_institucional,
    validar_horario_apertura_cierre,
)


class ConfiguracionEmpresa(models.Model):
    """
    Representa los datos institucionales de la empresa de coworking mostrados
    en la página principal (Landing Page).
    """

    nombre_comercial = models.CharField(
        max_length=120,
        validators=[MinLengthValidator(3), MaxLengthValidator(120)],
        verbose_name='nombre comercial'
    )
    razon_social = models.CharField(
        max_length=150,
        validators=[MinLengthValidator(5), MaxLengthValidator(150)],
        verbose_name='razón social'
    )
    cuit = models.CharField(
        max_length=13,
        unique=True,
        validators=[validador_cuit_empresa],
        verbose_name='CUIT'
    )
    eslogan_bienvenida = models.CharField(
        max_length=200,
        validators=[MinLengthValidator(10), MaxLengthValidator(200)],
        verbose_name='mensaje de bienvenida'
    )
    descripcion_institucional = models.TextField(
        validators=[MinLengthValidator(40)],
        verbose_name='descripción explicativa de la empresa'
    )
    direccion_sede = models.CharField(
        max_length=180,
        validators=[MinLengthValidator(5)],
        verbose_name='dirección de la sede central'
    )
    telefono_contacto = models.CharField(
        max_length=20,
        validators=[validador_telefono_institucional],
        verbose_name='teléfono de contacto'
    )
    email_institucional = models.EmailField(
        verbose_name='correo electrónico institucional'
    )
    hora_apertura = models.TimeField(
        default=time(8, 0),
        verbose_name='horario de apertura'
    )
    hora_cierre = models.TimeField(
        default=time(20, 0),
        verbose_name='horario de cierre'
    )
    activa = models.BooleanField(
        default=True,
        verbose_name='configuración activa'
    )

    class Meta:
        verbose_name = 'configuración de la empresa'
        verbose_name_plural = 'configuraciones de la empresa'
        ordering = ['nombre_comercial']

    @classmethod
    def vigente(cls):
        """Retorna la configuración activa de la empresa, o None si aún no se cargó."""
        return cls.objects.filter(activa=True).first()

    def clean(self):
        """Valida las reglas de negocio multi-campo de la sede institucional."""
        super().clean()
        validar_horario_apertura_cierre(self.hora_apertura, self.hora_cierre)

    def save(self, *args, **kwargs):
        """Garantiza la ejecución de full_clean antes de persistir en la base de datos."""
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.nombre_comercial} ({self.razon_social} - CUIT {self.cuit})'
