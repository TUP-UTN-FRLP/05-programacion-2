from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class MovimientoStock(models.Model):
    class Tipo(models.TextChoices):
        ENTRADA = "ENTRADA", "Entrada"
        SALIDA = "SALIDA", "Salida"

    medicamento = models.ForeignKey(
        "medicamentos.Medicamento",
        on_delete=models.PROTECT,
        related_name="movimientos",
    )
    proveedor = models.ForeignKey(
        "proveedores.Proveedor",
        on_delete=models.PROTECT,
        related_name="movimientos",
        null=True,
        blank=True,
    )
    tipo = models.CharField(max_length=7, choices=Tipo.choices)
    cantidad = models.PositiveIntegerField(
        validators=[MinValueValidator(1, "La cantidad debe ser al menos 1.")]
    )
    fecha = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "movimiento de stock"
        verbose_name_plural = "movimientos de stock"
        ordering = ["-fecha"]

    def __str__(self):
        return f"{self.get_tipo_display()} de {self.cantidad} - {self.medicamento}"

    def clean(self):
        super().clean()
        errores = {}

        if self.fecha and self.fecha > timezone.now():
            errores["fecha"] = "La fecha no puede ser futura."

        if self.tipo == self.Tipo.ENTRADA:
            if not self.proveedor_id:
                errores["proveedor"] = "Una entrada debe indicar qué proveedor la entregó."
            elif not self.proveedor.activo:
                errores["proveedor"] = "No se pueden registrar entradas de un proveedor inactivo."
            elif self.medicamento_id and not self.medicamento.proveedores.filter(
                pk=self.proveedor_id
            ).exists():
                errores["proveedor"] = "Ese proveedor no está asociado a este medicamento."

        if errores:
            raise ValidationError(errores)
