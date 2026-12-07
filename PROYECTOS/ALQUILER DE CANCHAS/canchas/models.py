from django.db import models
from django.core.exceptions import ValidationError

from .validaciones import (
    validar_estado_cancha,
    validar_precio_hora,
    validar_texto_campo,
)


class Deporte(models.Model):
    nombre = models.CharField(
        max_length=50,
        unique=True,
        error_messages={
            "blank": "El nombre del deporte es obligatorio.",
            "unique": "Ya existe un deporte con ese nombre.",
        },
    )

    class Meta:
        ordering = ["nombre"]
        verbose_name = "deporte"
        verbose_name_plural = "deportes"

    def clean(self):
        super().clean()
        try:
            self.nombre = validar_texto_campo(self.nombre, "Nombre del deporte")
        except (TypeError, ValueError) as exc:
            raise ValidationError({"nombre": str(exc)}) from exc

        duplicados = Deporte.objects.filter(nombre__iexact=self.nombre)
        if self.pk:
            duplicados = duplicados.exclude(pk=self.pk)
        if duplicados.exists():
            raise ValidationError({"nombre": "Ya existe un deporte con ese nombre."})

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.nombre


class Cancha(models.Model):

    class Estado(models.TextChoices):
        HABILITADA = "Habilitada", "Habilitada"
        DESHABILITADA = "Deshabilitada", "Deshabilitada"

    id_cancha = models.AutoField(primary_key=True)

    deporte = models.ForeignKey(
        "canchas.Deporte",
        on_delete=models.PROTECT,
        related_name="canchas",
        db_column="deporte",
    )

    tipo = models.CharField(max_length=50)
    nombre = models.CharField(max_length=80)

    precio_hora = models.DecimalField(
        max_digits=10,
        decimal_places=2,
    )

    estado = models.CharField(
        max_length=20,
        choices=Estado.choices,
        default=Estado.HABILITADA,
    )

    class Meta:
        db_table = "canchas"
        ordering = ["nombre"]
        constraints = [
            models.UniqueConstraint(
                fields=["deporte", "tipo", "nombre"],
                name="unique_nombre_cancha",
            )
        ]

    def clean(self):
        super().clean()

        try:
            self.nombre = validar_texto_campo(
                self.nombre, "Nombre de la cancha"
            ).title()

            self.tipo = validar_texto_campo(
                self.tipo, "Tipo de cancha"
            )

            self.precio_hora = validar_precio_hora(
                self.precio_hora
            )

            self.estado = validar_estado_cancha(
                self.estado
            )

        except (TypeError, ValueError) as exc:
            raise ValidationError(str(exc)) from exc

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.nombre} ({self.tipo})"
