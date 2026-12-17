from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from clientes.models import Cliente
from productos.models import Producto


class Venta(models.Model):
    cliente = models.ForeignKey(Cliente, on_delete=models.PROTECT, related_name="ventas")
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT, related_name="ventas")
    cantidad = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    fecha = models.DateField(default=timezone.localdate)

    class Meta:
        ordering = ["-fecha", "-id"]

    def subtotal(self):
        return self.producto.precio * self.cantidad

    def stock_disponible(self):
        """Stock que esta venta puede usar: el del producto, más lo que ya descontó."""
        disponible = self.producto.stock
        if not self._state.adding:
            original = Venta.objects.filter(pk=self.pk).first()
            if original and original.producto_id == self.producto_id:
                disponible += original.cantidad
        return disponible

    def clean(self):
        errores = {}
        if self.cantidad is not None and self.cantidad <= 0:
            errores["cantidad"] = "La cantidad debe ser mayor que cero."
        elif self.producto_id and self.cantidad:
            disponible = self.stock_disponible()
            if self.cantidad > disponible:
                errores["cantidad"] = f"No hay stock suficiente (quedan {disponible})."
        if self.fecha and self.fecha > timezone.localdate():
            errores["fecha"] = "La fecha no puede ser futura."
        if errores:
            raise ValidationError(errores)

    def __str__(self):
        return f"Venta {self.pk}: {self.cliente} - {self.producto} x{self.cantidad}"
