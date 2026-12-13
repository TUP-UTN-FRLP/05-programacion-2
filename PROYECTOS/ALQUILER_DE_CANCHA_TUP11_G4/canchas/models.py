from django.db import models
from canchas.validaciones import (
    validar_cantidad_jugadores_futbol,
    validar_nombre_cancha,
    validar_precio_hora,
)


class Cancha(models.Model):
    nombre = models.CharField(max_length=100, unique=True)
    capacidad_jugadores = models.PositiveSmallIntegerField(default=10)
    precio_hora = models.DecimalField(max_digits=10, decimal_places=2)
    monto_sena = models.PositiveIntegerField(
        default=10000,
        help_text="Monto fijo en pesos que se pide como seña para esta cancha.",
    )
    es_techada = models.BooleanField(default=False)
    estado = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Cancha"
        verbose_name_plural = "Canchas"
        ordering = ["nombre"]

    @property
    def tipo_deporte(self):
        if hasattr(self, "canchabasquet"):
            return "Básquet"
        if hasattr(self, "canchafutbol"):
            return "Fútbol"
        return "General"

    @property
    def monto_sena_formateado(self):
        return f"{int(self.monto_sena):,}".replace(",", ".")

    def __str__(self):
        return f"{self.nombre} ({self.tipo_deporte} - ${self.precio_hora}/h)"


class CanchaBasquet(Cancha):
    JUGADORES_FIJOS = 10

    class Meta:
        verbose_name = "Cancha de Básquet"
        verbose_name_plural = "Canchas de Básquet"

    def __init__(self, *args, **kwargs):
        if not args:
            kwargs.setdefault("es_techada", True)
            kwargs.setdefault("capacidad_jugadores", self.JUGADORES_FIJOS)
        super().__init__(*args, **kwargs)

    def save(self, *args, **kwargs):
        self.capacidad_jugadores = self.JUGADORES_FIJOS
        super().save(*args, **kwargs)


class CanchaFutbol(Cancha):
    cantidad_jugadores = models.PositiveIntegerField(
        validators=[validar_cantidad_jugadores_futbol],
        help_text="Cantidad total de jugadores en cancha (ej: 10 para "
        "Fútbol 5, 14 para Fútbol 7, 22 para Fútbol 11).",
    )

    class Meta:
        verbose_name = "Cancha de Fútbol"
        verbose_name_plural = "Canchas de Fútbol"

    def save(self, *args, **kwargs):
        self.capacidad_jugadores = self.cantidad_jugadores
        super().save(*args, **kwargs)
