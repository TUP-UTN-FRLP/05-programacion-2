from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Venta(models.Model):
    class MedioPago(models.TextChoices):
        EFECTIVO = 'efectivo', 'Efectivo'
        TRANSFERENCIA = 'transferencia', 'Transferencia'
        DEBITO = 'debito', 'Tarjeta de débito'
        CREDITO = 'credito', 'Tarjeta de crédito'

    fecha = models.DateTimeField(auto_now_add=True)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='ventas_registradas',
    )
    medio_pago = models.CharField(max_length=20, choices=MedioPago.choices)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))

    class Meta:
        ordering = ('-fecha', '-pk')
        verbose_name = 'venta'
        verbose_name_plural = 'ventas'

    def __str__(self):
        return f'Venta #{self.pk}'

    def recalcular_total(self):
        self.total = sum(
            (detalle.subtotal for detalle in self.detalles.all()), Decimal('0.00')
        )
        self.save(update_fields=['total'])


class DetalleVenta(models.Model):
    venta = models.ForeignKey(Venta, on_delete=models.CASCADE, related_name='detalles')
    variante = models.ForeignKey(
        'productos.VarianteProducto', on_delete=models.PROTECT, related_name='detalles_venta'
    )
    cantidad = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    precio_unitario = models.DecimalField(max_digits=10, decimal_places=2)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        ordering = ('pk',)
        constraints = [
            models.CheckConstraint(condition=models.Q(cantidad__gt=0), name='detalle_venta_cantidad_positiva'),
        ]

    def __str__(self):
        return f'{self.variante} × {self.cantidad}'

    def save(self, *args, **kwargs):
        self.subtotal = self.precio_unitario * self.cantidad
        super().save(*args, **kwargs)
