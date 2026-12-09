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
        if self.cantidad is not None and self.cantidad <= 0:
            raise ValidationError({"cantidad": "La cantidad debe ser mayor que cero."})
        if self.fecha and self.fecha > timezone.localdate():
            raise ValidationError({"fecha": "La fecha no puede ser futura."})

    def __str__(self):
        return f"Venta {self.pk}: {self.cliente} - {self.producto} x{self.cantidad}"