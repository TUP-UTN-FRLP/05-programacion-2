from django.db import models
from canchas.validaciones import (
    validar_cantidad_jugadores_futbol,
    validar_nombre_cancha,
    validar_precio_hora,
)


class Cancha(models.Model):
    nombre = models.CharField(
        max_length=100,
        unique=True,
        validators=[validar_nombre_cancha],
    )
    precio_hora = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[validar_precio_hora],
    )
    estado = models.BooleanField(
        default=True,
        help_text="Indica si la cancha está disponible para ser reservada.",
    )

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
    def capacidad_jugadores(self):
        if hasattr(self, "canchabasquet"):
            return self.canchabasquet.JUGADORES_FIJOS
        if hasattr(self, "canchafutbol"):
            return self.canchafutbol.cantidad_jugadores
        return None

    @property
    def es_techada(self):
        if hasattr(self, "canchabasquet"):
            return self.canchabasquet.es_techada
        if hasattr(self, "canchafutbol"):
            return self.canchafutbol.es_techada
        return None

    def __str__(self):
        disponibilidad = "Disponible" if self.estado else "No disponible"
        return (
            f"{self.nombre} ({self.tipo_deporte} - "
            f"${self.precio_hora}/h - {disponibilidad})"
        )


class CanchaBasquet(Cancha):
    JUGADORES_FIJOS = 10
    es_techada = models.BooleanField(
        default=True,
        help_text="Indica si la cancha de básquet es techada.",
    )

    class Meta:
        verbose_name = "Cancha de Básquet"
        verbose_name_plural = "Canchas de Básquet"


class CanchaFutbol(Cancha):
    cantidad_jugadores = models.PositiveIntegerField(
        validators=[validar_cantidad_jugadores_futbol],
        help_text="Cantidad total de jugadores en cancha (ej: 10 para "
        "Fútbol 5, 14 para Fútbol 7, 22 para Fútbol 11).",
    )
    es_techada = models.BooleanField(
        default=False,
        help_text="Indica si la cancha de fútbol es techada o descubierta.",
    )

    class Meta:
        verbose_name = "Cancha de Fútbol"
        verbose_name_plural = "Canchas de Fútbol"
