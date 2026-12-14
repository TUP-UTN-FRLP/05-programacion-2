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

    def clean(self):
        errores = {}
        if self.cantidad is not None and self.cantidad <= 0:
            errores["cantidad"] = "La cantidad debe ser mayor que cero."
        elif self._state.adding and self.producto_id and self.cantidad:
            if self.cantidad > self.producto.stock:
                errores["cantidad"] = f"No hay stock suficiente (quedan {self.producto.stock})."
        if self.fecha and self.fecha > timezone.localdate():
            errores["fecha"] = "La fecha no puede ser futura."
        if errores:
            raise ValidationError(errores)

    def __str__(self):
        return f"Venta {self.pk}: {self.cliente} - {self.producto} x{self.cantidad}"
