import secrets
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from propietarios.validadores import validar_dni

# Sin caracteres que se confunden al dictarlos o copiarlos a mano: 0/O, 1/I/L.
ALFABETO_CODIGO = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'
LARGO_CODIGO = 8
DIAS_VIGENCIA = 7


def generar_codigo():
    """Código aleatorio criptográficamente seguro (secrets, no random)."""
    return ''.join(secrets.choice(ALFABETO_CODIGO) for _ in range(LARGO_CODIGO))


class Inquilino(models.Model):
    # ForeignKey (no OneToOne): un mismo usuario puede tener varios alquileres a lo
    # largo del tiempo (historial); la restricción de abajo deja uno solo activo.
    # PROTECT: no se borra un usuario con historial de alquileres (se lo desactiva).
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='inquilinos'
    )
    unidad = models.ForeignKey(
        'unidades.Unidad', on_delete=models.PROTECT, related_name='inquilinos'
    )
    nombre = models.CharField('nombre y apellido', max_length=100)
    dni = models.CharField('DNI', max_length=8, validators=[validar_dni])
    email = models.EmailField()
    telefono = models.CharField('teléfono', max_length=30, blank=True)
    activo = models.BooleanField(default=True)
    fecha_alta = models.DateTimeField('fecha de alta', auto_now_add=True)

    class Meta:
        verbose_name = 'inquilino'
        verbose_name_plural = 'inquilinos'
        ordering = ['-activo', 'nombre']
        constraints = [
            # Índice único parcial: solo cuenta las filas con activo=True, así una
            # unidad puede tener muchos inquilinos históricos pero uno solo activo.
            models.UniqueConstraint(
                fields=['unidad'],
                condition=Q(activo=True),
                name='un_inquilino_activo_por_unidad',
                violation_error_message='La unidad ya tiene un inquilino activo.',
            ),
            models.UniqueConstraint(
                fields=['usuario'],
                condition=Q(activo=True),
                name='un_inquilino_activo_por_usuario',
                violation_error_message='El usuario ya es inquilino activo de una unidad.',
            ),
        ]

    def __str__(self):
        return f'{self.nombre} ({self.unidad})'


class Invitacion(models.Model):
    unidad = models.ForeignKey(
        'unidades.Unidad', on_delete=models.CASCADE, related_name='invitaciones'
    )
    codigo = models.CharField(
        'código', max_length=LARGO_CODIGO, unique=True, default=generar_codigo, editable=False
    )
    creada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
        related_name='invitaciones_creadas',
    )
    creada = models.DateTimeField(default=timezone.now, editable=False)
    vence = models.DateTimeField(editable=False)
    # ForeignKey: un inquilino que se vuelve a registrar usa una segunda invitación
    # con el mismo usuario (con OneToOne, la base lo rechazaría).
    usada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='invitaciones_usadas',
    )

    class Meta:
        verbose_name = 'invitación'
        verbose_name_plural = 'invitaciones'
        ordering = ['-creada']

    def save(self, *args, **kwargs):
        if self.vence is None:
            self.vence = self.creada + timedelta(days=DIAS_VIGENCIA)
        super().save(*args, **kwargs)

    @property
    def vigente(self):
        """Sin usar y sin vencer."""
        return self.usada_por_id is None and timezone.now() < self.vence

    def __str__(self):
        return f'{self.codigo} ({self.unidad})'
