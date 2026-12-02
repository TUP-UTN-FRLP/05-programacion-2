from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Unidad(models.Model):
    piso = models.PositiveSmallIntegerField(help_text='0 = planta baja')
    depto = models.CharField(max_length=5)
    porcentaje = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    titular = models.ForeignKey(
        'propietarios.Propietario',
        on_delete=models.PROTECT,
        related_name='unidades',
    )

    class Meta:
        verbose_name = 'unidad'
        verbose_name_plural = 'unidades'
        ordering = ['piso', 'depto']
        constraints = [
            models.UniqueConstraint(fields=['piso', 'depto'], name='unidad_unica'),
        ]

    def __str__(self):
        piso = 'PB' if self.piso == 0 else f'{self.piso}°'
        return f'{piso} {self.depto}'