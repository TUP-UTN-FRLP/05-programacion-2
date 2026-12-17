"""
Modelo de datos para los espacios físicos del coworking (`EspacioTrabajo`).

Permite vincular las peticiones/consultas de los usuarios con oficinas privadas,
salas de directorio, puestos flexibles o auditorios específicos.
"""

from decimal import Decimal
from django.core.validators import MinLengthValidator, MinValueValidator, MaxValueValidator
from django.db import models
from .validadores import (
    validador_codigo_espacio,
    validar_capacidad_segun_tipo,
    validar_tarifa_positiva,
)


class EspacioTrabajo(models.Model):
    """Representa una sala, oficina o puesto disponible en la sede de coworking."""

    class TipoEspacio(models.TextChoices):
        """Categorías de espacios disponibles en el coworking."""

        PUESTO_FLEX = 'PUESTO_FLEX', 'Puesto Individual / Hot Desk'
        OFICINA_PRIVADA = 'OFICINA_PRIVADA', 'Oficina Privada Equipada'
        SALA_REUNIONES = 'SALA_REUNIONES', 'Sala de Directorio y Reuniones'
        AUDITORIO = 'AUDITORIO', 'Auditorio de Conferencias'

    codigo = models.CharField(
        max_length=10,
        unique=True,
        validators=[validador_codigo_espacio],
        verbose_name='código de espacio'
    )
    nombre = models.CharField(
        max_length=100,
        validators=[MinLengthValidator(4)],
        verbose_name='nombre del espacio'
    )
    tipo = models.CharField(
        max_length=20,
        choices=TipoEspacio.choices,
        default=TipoEspacio.SALA_REUNIONES,
        verbose_name='categoría del espacio'
    )
    piso = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(20)],
        verbose_name='piso / nivel'
    )
    capacidad = models.PositiveSmallIntegerField(
        default=6,
        validators=[MinValueValidator(1), MaxValueValidator(150)],
        verbose_name='capacidad máxima (personas)'
    )
    tarifa_hora = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('4500.00'),
        validators=[validar_tarifa_positiva],
        verbose_name='tarifa referencial por hora ($)'
    )
    equipamiento = models.CharField(
        max_length=220,
        validators=[MinLengthValidator(5)],
        verbose_name='equipamiento incluido'
    )
    disponible = models.BooleanField(
        default=True,
        verbose_name='disponible para peticiones'
    )

    class Meta:
        verbose_name = 'espacio de trabajo'
        verbose_name_plural = 'espacios de trabajo'
        ordering = ['piso', 'codigo']

    def clean(self):
        """Ejecuta validaciones cruzadas entre el tipo de espacio y su capacidad."""
        super().clean()
        validar_capacidad_segun_tipo(self.tipo, self.capacidad)
        validar_tarifa_positiva(self.tarifa_hora)

    def save(self, *args, **kwargs):
        """Invoca self.full_clean() antes de guardar en la base de datos."""
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f'[{self.codigo}] {self.nombre} ({self.get_tipo_display()} - Cap. {self.capacidad} pers.)'
