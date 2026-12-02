"""
Modelo de Peticiones y Consultas (`Peticion`) para el espacio de coworking.

Los Usuarios Comunes (Nivel 1) generan peticiones desde su panel personal.
Los Administradores (Nivel 2) y Superadministradores (Nivel 3) las evalúan
desde el Dashboard Administrativo pudiendo Aceptarlas o Denegarlas.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import (
    MaxLengthValidator,
    MaxValueValidator,
    MinLengthValidator,
    MinValueValidator,
)
from django.db import models
from django.utils import timezone
from espacios.models import EspacioTrabajo
from .validadores import (
    validador_asunto_peticion,
    validar_cupo_espacio,
    validar_evaluador_autorizado,
)


class Peticion(models.Model):
    """
    Representa una petición o consulta formal generada por un Usuario Común
    y gestionada por un Administrador (Nivel 2) o Superadministrador (Nivel 3).
    """

    class TipoPeticion(models.TextChoices):
        """Categorías de petición o consulta disponibles para el usuario."""

        RESERVA_ESPACIO = 'RESERVA_ESPACIO', 'Solicitud de Reserva de Espacio'
        MEMBRESIA_MENSUAL = 'MEMBRESIA_MENSUAL', 'Consulta por Plan / Membresía Mensual'
        EQUIPAMIENTO_SOPORTE = 'EQUIPAMIENTO_SOPORTE', 'Requerimiento Técnico o Equipamiento'
        EVENTO_CORPORATIVO = 'EVENTO_CORPORATIVO', 'Organización de Evento / Jornada'
        CONSULTA_GENERAL = 'CONSULTA_GENERAL', 'Consulta Administrativa General'

    class EstadoPeticion(models.TextChoices):
        """Estados del ciclo de vida de la petición."""

        PENDIENTE = 'PENDIENTE', 'Pendiente de Revisión'
        ACEPTADA = 'ACEPTADA', 'Aceptada'
        DENEGADA = 'DENEGADA', 'Denegada'

    solicitante = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='peticiones_realizadas',
        verbose_name='usuario solicitante'
    )
    espacio = models.ForeignKey(
        EspacioTrabajo,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='peticiones_asociadas',
        verbose_name='espacio de interés (opcional)'
    )
    tipo = models.CharField(
        max_length=25,
        choices=TipoPeticion.choices,
        default=TipoPeticion.RESERVA_ESPACIO,
        verbose_name='categoría de petición'
    )
    asunto = models.CharField(
        max_length=120,
        validators=[MinLengthValidator(5), MaxLengthValidator(120), validador_asunto_peticion],
        verbose_name='asunto de la petición'
    )
    descripcion = models.TextField(
        validators=[
            MinLengthValidator(
                15,
                message='Describa su petición o consulta con al menos 15 caracteres.'
            ),
            MaxLengthValidator(1500),
        ],
        verbose_name='detalle de la petición o consulta'
    )
    fecha_solicitada = models.DateField(
        default=timezone.localdate,
        verbose_name='fecha estimada de uso / referencia'
    )
    cantidad_personas = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(150)],
        verbose_name='cantidad de personas'
    )
    estado = models.CharField(
        max_length=15,
        choices=EstadoPeticion.choices,
        default=EstadoPeticion.PENDIENTE,
        verbose_name='estado de resolución'
    )
    evaluado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='peticiones_evaluadas',
        verbose_name='evaluado por (Staff)'
    )
    observacion_resolucion = models.CharField(
        max_length=300,
        blank=True,
        validators=[MaxLengthValidator(300)],
        verbose_name='observación o motivo de resolución'
    )
    fecha_creacion = models.DateTimeField(
        auto_now_add=True,
        verbose_name='fecha de envío'
    )
    fecha_resolucion = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='fecha de dictamen administrativo'
    )

    class Meta:
        verbose_name = 'petición de coworking'
        verbose_name_plural = 'peticiones de coworking'
        ordering = ['-fecha_creacion']

    def clean(self):
        """
        Sobrescribe clean() para validar reglas de negocio multi-campo:
        1. Coherencia entre cantidad de asistentes y capacidad del espacio elegido.
        2. Si el estado es ACEPTADA o DENEGADA, exige que `evaluado_por` sea un
           Administrador (Nivel 2) o Superadministrador (Nivel 3).
        3. Si el estado es PENDIENTE, limpia los datos de resolución.
        """
        super().clean()

        validar_cupo_espacio(self.espacio, self.cantidad_personas)

        if self.estado in (self.EstadoPeticion.ACEPTADA, self.EstadoPeticion.DENEGADA):
            validar_evaluador_autorizado(self.evaluado_por)
            if not self.fecha_resolucion:
                self.fecha_resolucion = timezone.now()
        elif self.estado == self.EstadoPeticion.PENDIENTE:
            if self.evaluado_por is not None:
                raise ValidationError(
                    'Una petición en estado PENDIENTE no puede tener asignado un evaluador.'
                )

    def resolver(self, operador_staff, nuevo_estado, observacion=''):
        """
        Método de dominio para que un Administrador (Nivel 2) o Superadministrador
        (Nivel 3) acepte o deniegue la petición de forma transaccional y validada.
        """
        if nuevo_estado not in (self.EstadoPeticion.ACEPTADA, self.EstadoPeticion.DENEGADA):
            raise ValidationError('El estado de resolución debe ser ACEPTADA o DENEGADA.')

        self.evaluado_por = operador_staff
        self.estado = nuevo_estado
        self.observacion_resolucion = observacion.strip() or (
            'Solicitud aprobada por la administración.'
            if nuevo_estado == self.EstadoPeticion.ACEPTADA
            else 'Solicitud denegada por disponibilidad o criterios operativos.'
        )
        self.fecha_resolucion = timezone.now()
        self.save()

    def save(self, *args, **kwargs):
        """Garantiza la ejecución de self.full_clean() antes de guardar en la BD."""
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f'Petición #{self.pk or "Nueva"} - {self.asunto} '
            f'({self.solicitante.username} | {self.get_estado_display()})'
        )
