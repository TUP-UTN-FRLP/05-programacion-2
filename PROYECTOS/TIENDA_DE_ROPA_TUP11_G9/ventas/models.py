from django.db import models
from django.db import models
from django.core.exceptions import ValidationError

from clientes.models import Cliente
from productos.models import Producto


class Venta(models.Model):
    cliente = models.ForeignKey(Cliente, on_delete=models.PROTECT, related_name="ventas")
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT, related_name="ventas")
    cantidad = models.PositiveIntegerField()
    fecha = models.DateTimeField(auto_now_add=True)

    def clean(self):
        if self.cantidad is not None and self.cantidad <= 0:
            raise ValidationError({"cantidad": "La cantidad debe ser mayor que cero."})

    def __str__(self):
        return f"Venta {self.pk}: {self.cliente} - {self.producto} x{self.cantidad}"