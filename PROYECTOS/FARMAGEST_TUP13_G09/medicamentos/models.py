from django.db import models
from django.core.exceptions import ValidationError


class Medicamento(models.Model):
    nombre = models.CharField(max_length=120)
    laboratorio = models.CharField(max_length=120)
    stock = models.PositiveBigIntegerField(default=0)
    stock_minimo = models.PositiveBigIntegerField()

    stock_objetivo = models.PositiveBigIntegerField(
        null=True,
        blank=True
    )

    proveedores = models.ManyToManyField(
        "proveedores.Proveedor",
        related_name="medicamentos",
        blank=True
    )

    def __str__(self):
        return f"{self.nombre} - {self.laboratorio}"

    def clean(self):
        super().clean()

        errores = {}

        if self.stock_minimo is not None and self.stock_minimo <= 0:
            errores["stock_minimo"] = (
                "El stock mínimo debe ser mayor a cero."
            )

        if (
            self.stock_objetivo is not None
            and self.stock_minimo is not None
            and self.stock_objetivo < self.stock_minimo
        ):
            errores["stock_objetivo"] = (
                "El stock objetivo debe ser mayor o igual al stock mínimo."
            )

        if errores:
            raise ValidationError(errores)

    @property
    def stock_bajo(self):
        return self.stock < self.stock_minimo

    @property
    def compra_sugerida(self):
        if not self.stock_bajo:
            return 0

        if self.stock_objetivo is None:
            return None

        return self.stock_objetivo - self.stock