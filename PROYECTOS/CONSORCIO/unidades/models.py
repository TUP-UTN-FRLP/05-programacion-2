from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Sum

PORCENTAJE_MAXIMO = Decimal('100')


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

    @classmethod
    def porcentaje_asignado(cls, excluir_pk=None):
        """Suma de los porcentajes de todas las unidades (menos la excluida)."""
        unidades = cls.objects.all()
        if excluir_pk is not None:
            unidades = unidades.exclude(pk=excluir_pk)
        return unidades.aggregate(total=Sum('porcentaje'))['total'] or Decimal('0')

    @property
    def inquilino_activo(self):
        """
        El inquilino activo o None. Si la consulta vino con
        inquilinos.servicios.con_inquilino_activo() usa lo ya cargado (sin una
        consulta por fila en los listados).
        """
        if hasattr(self, 'inquilinos_activos'):
            return self.inquilinos_activos[0] if self.inquilinos_activos else None
        return self.inquilinos.filter(activo=True).first()

    def clean(self):
        """Regla: la suma de los porcentajes de todas las unidades no puede superar el 100%."""
        if self.porcentaje is None:
            return  # el error de campo obligatorio ya lo informa el propio campo
        asignado = Unidad.porcentaje_asignado(excluir_pk=self.pk)
        if asignado + self.porcentaje > PORCENTAJE_MAXIMO:
            disponible = PORCENTAJE_MAXIMO - asignado
            raise ValidationError({
                'porcentaje': (
                    f'Las unidades ya suman {asignado:.2f}%. '
                    f'Como máximo podés asignar {disponible:.2f}%.'
                )
            })

    def __str__(self):
        piso = 'PB' if self.piso == 0 else f'{self.piso}°'
        return f'{piso} {self.depto}'