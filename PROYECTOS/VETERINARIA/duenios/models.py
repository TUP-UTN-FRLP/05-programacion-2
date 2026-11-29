from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import models

from .validators import validar_cuit_cuil, validar_dni


class Duenio(models.Model):
    """Tabla base: una persona fisica o una organizacion (persona juridica).

    Ser duenio de una mascota no es un campo: es figurar en MascotaDuenio
    (app mascotas).
    """

    class MotivoSuspension(models.TextChoices):
        BAJA_VOLUNTARIA = 'BAJA', 'Baja voluntaria'
        FALLECIMIENTO = 'FALLECIMIENTO', 'Fallecimiento'
        DUPLICADO = 'DUPLICADO', 'Duplicado'
        OTRO = 'OTRO', 'Otro'

    nombre = models.CharField(max_length=100)
    cuit_cuil = models.CharField(
        'CUIT/CUIL',
        max_length=11,
        unique=True,
        validators=[validar_cuit_cuil],
    )
    email = models.EmailField(blank=True)
    telefono = models.CharField(max_length=30, blank=True)
    direccion = models.CharField('direccion', max_length=200, blank=True)
    activo = models.BooleanField(default=True)
    fecha_suspension = models.DateTimeField(null=True, blank=True)
    motivo_suspension = models.CharField(
        max_length=15,
        blank=True,
        choices=MotivoSuspension.choices,
    )

    class Meta:
        verbose_name = 'duenio'
        verbose_name_plural = 'duenios'
        ordering = ['nombre']

    def clean(self):
        # Activo: los datos de suspension van vacios. Suspendido: van los dos.
        if self.activo and (self.fecha_suspension or self.motivo_suspension):
            raise ValidationError('Un duenio activo no tiene fecha ni motivo de suspension.')
        if not self.activo and not (self.fecha_suspension and self.motivo_suspension):
            raise ValidationError('Para suspender hay que completar la fecha y el motivo.')

    def __str__(self):
        # Si es fisica o juridica, muestra el detalle (asi se ve en los desplegables).
        for relacion in ('personafisica', 'personajuridica'):
            try:
                return str(getattr(self, relacion))
            except ObjectDoesNotExist:
                continue
        return self.nombre


class PersonaFisica(Duenio):
    apellido = models.CharField(max_length=100)
    dni = models.CharField('DNI', max_length=8, unique=True, validators=[validar_dni])
    fecha_nacimiento = models.DateField()
    # Cuenta del portal (usuario de Django). Opcional: alguien que llega a la
    # veterinaria sin cuenta se carga igual. El nombre de usuario es el DNI.
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='persona_fisica',
    )

    class Meta:
        verbose_name = 'persona fisica'
        verbose_name_plural = 'personas fisicas'
        ordering = ['apellido', 'nombre']

    def __str__(self):
        return f'{self.apellido}, {self.nombre} (DNI {self.dni})'


class PersonaJuridica(Duenio):
    # Sin campos propios: el nombre de la organizacion va en Duenio.nombre.
    # No tiene usuario, asi que las organizaciones no entran al portal.

    class Meta:
        verbose_name = 'persona juridica'
        verbose_name_plural = 'personas juridicas'
        ordering = ['nombre']

    def __str__(self):
        return f'{self.nombre} (CUIT {self.cuit_cuil})'

