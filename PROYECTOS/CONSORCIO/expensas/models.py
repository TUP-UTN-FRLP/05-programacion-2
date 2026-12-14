import secrets
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

MESES = [
    (1, 'Enero'), (2, 'Febrero'), (3, 'Marzo'), (4, 'Abril'),
    (5, 'Mayo'), (6, 'Junio'), (7, 'Julio'), (8, 'Agosto'),
    (9, 'Septiembre'), (10, 'Octubre'), (11, 'Noviembre'), (12, 'Diciembre'),
]


class Expensa(models.Model):
    unidad = models.ForeignKey(
        'unidades.Unidad',
        on_delete=models.PROTECT,
        related_name='expensas',
    )
    mes = models.PositiveSmallIntegerField(
        choices=MESES,
        validators=[MinValueValidator(1), MaxValueValidator(12)],
    )
    anio = models.PositiveSmallIntegerField(validators=[MinValueValidator(2000)])
    monto = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    pagada = models.BooleanField(default=False)
    fecha_pago = models.DateField(null=True, blank=True)

    class Meta:
        verbose_name = 'expensa'
        verbose_name_plural = 'expensas'
        ordering = ['-anio', '-mes']
        constraints = [
            models.UniqueConstraint(
                fields=['unidad', 'mes', 'anio'],
                name='expensa_unica_por_periodo',
            ),
        ]

    def clean(self):
        if self.pagada and not self.fecha_pago:
            raise ValidationError({'fecha_pago': 'Una expensa pagada necesita fecha de pago.'})
        if not self.pagada and self.fecha_pago:
            raise ValidationError({'fecha_pago': 'Una expensa impaga no lleva fecha de pago.'})
        if self.fecha_pago and self.fecha_pago > timezone.localdate():
            raise ValidationError({'fecha_pago': 'La fecha de pago no puede ser futura.'})

    @property
    def periodo(self):
        """'03/2026'. Se arma acá porque con separador de miles el año saldría '2.026'."""
        return f'{self.mes:02d}/{self.anio}'

    @property
    def estado(self):
        return 'Pagada' if self.pagada else 'Impaga'

    def registrar_pago(self):
        self.pagada = True
        self.fecha_pago = timezone.localdate()
        self.save()

    def __str__(self):
        return f'{self.unidad} - {self.periodo}'


PREFIJO_CUPON = 'CS-'
DIGITOS_CUPON = 10
DIAS_VIGENCIA_CUPON = 7


def generar_codigo_cupon():
    """'CS-' + 10 dígitos al azar (secrets: no se puede adivinar el siguiente)."""
    return PREFIJO_CUPON + ''.join(secrets.choice('0123456789') for _ in range(DIGITOS_CUPON))


class CuponPago(models.Model):
    """
    Cupón de pago SIMULADO: no hay pasarela real. El vecino lo genera desde el
    portal y "lo paga" con un botón; eso registra el pago de la expensa.
    """

    class Estado(models.TextChoices):
        PENDIENTE = 'pendiente', 'Pendiente'
        PAGADO = 'pagado', 'Pagado'
        ANULADO = 'anulado', 'Anulado'

    # PROTECT: una expensa con cupones no se borra sin decidir qué pasa con ellos
    # (servicios.eliminar_expensa los borra antes, solo si la expensa está impaga).
    expensa = models.ForeignKey(Expensa, on_delete=models.PROTECT, related_name='cupones')
    codigo = models.CharField(
        'código', max_length=len(PREFIJO_CUPON) + DIGITOS_CUPON, unique=True,
        default=generar_codigo_cupon, editable=False,
    )
    # Copia del monto al generarlo: el cupón dice lo que se cobra aunque la expensa
    # cambie después (y si cambia, el cupón se anula).
    monto = models.DecimalField(max_digits=10, decimal_places=2)
    generado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
        related_name='cupones_generados',
    )
    creado = models.DateTimeField(default=timezone.now, editable=False)
    vence = models.DateTimeField(editable=False)
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.PENDIENTE)
    pagado_en = models.DateTimeField('pagado el', null=True, blank=True)
    pagado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='cupones_pagados',
    )

    class Meta:
        verbose_name = 'cupón de pago'
        verbose_name_plural = 'cupones de pago'
        ordering = ['-creado']
        constraints = [
            # Como máximo un cupón pendiente por expensa (la base lo garantiza).
            models.UniqueConstraint(
                fields=['expensa'],
                condition=Q(estado='pendiente'),
                name='un_cupon_pendiente_por_expensa',
                violation_error_message='La expensa ya tiene un cupón pendiente.',
            ),
        ]

    def save(self, *args, **kwargs):
        if self.vence is None:
            self.vence = self.creado + timedelta(days=DIAS_VIGENCIA_CUPON)
        super().save(*args, **kwargs)

    @property
    def vencido(self):
        return timezone.now() >= self.vence

    @property
    def vigente(self):
        """Pendiente y sin vencer: se puede pagar."""
        return self.estado == self.Estado.PENDIENTE and not self.vencido

    def __str__(self):
        return self.codigo
