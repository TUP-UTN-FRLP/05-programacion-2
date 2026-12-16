"""Modelos de habitaciones: Comodidad y Habitacion."""

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse

from .validaciones import validar_precio_positivo


class Comodidad(models.Model):
    """Algo que ofrece una habitación (wifi, lockers). Es la N:M del filtro del catálogo."""

    nombre = models.CharField(max_length=50, unique=True)

    class Meta:
        verbose_name = "comodidad"
        verbose_name_plural = "comodidades"
        ordering = ["nombre"]

    def __str__(self):
        return f"{self.nombre}"

    def clean(self):
        """Quita espacios y evita repetidas sin distinguir mayúsculas (Wifi / WiFi)."""
        self.nombre = (self.nombre or "").strip()
        if not self.nombre:
            raise ValidationError({"nombre": "Escribí el nombre de la comodidad."})
        repetida = Comodidad.objects.filter(nombre__iexact=self.nombre).exclude(pk=self.pk)
        if repetida.exists():
            raise ValidationError({"nombre": "Ya existe esa comodidad."})


class Habitacion(models.Model):
    """Recurso que se reserva: sus camas limitan las personas y su precio da el total."""

    numero = models.PositiveSmallIntegerField(
        "número", unique=True,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(999, "El número de habitación no puede superar 999."),
        ],
    )
    camas = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(12)]
    )
    precio_noche = models.DecimalField(
        "precio por noche", max_digits=10, decimal_places=2,
        validators=[validar_precio_positivo],
    )
    descripcion = models.TextField("descripción", blank=True)
    comodidades = models.ManyToManyField(
        Comodidad, blank=True, related_name="habitaciones"
    )
    activo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "habitación"
        verbose_name_plural = "habitaciones"
        ordering = ["numero"]

    def __str__(self):
        palabra = "cama" if self.camas == 1 else "camas"
        return f"Habitación {self.numero} ({self.camas} {palabra})"

    def get_absolute_url(self):
        return reverse("habitaciones:detalle_habitacion", args=[self.pk])

    def dar_de_baja(self):
        """Baja lógica: sale del catálogo, las reservas existentes se conservan."""
        self.activo = False
        self.save()

    def reactivar(self):
        """Vuelve a dejar la habitación activa."""
        self.activo = True
        self.save()
