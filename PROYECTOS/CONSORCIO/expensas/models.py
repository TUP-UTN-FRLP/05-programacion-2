from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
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