from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse


class Categoria(models.Model):
    """Tipo de problema que se atiende en la mesa de ayuda (hardware, red, etc.)."""

    PRIORIDAD_ALTA = 1
    PRIORIDAD_MEDIA = 2
    PRIORIDAD_BAJA = 3
    PRIORIDADES = [
        (PRIORIDAD_ALTA, "Alta"),
        (PRIORIDAD_MEDIA, "Media"),
        (PRIORIDAD_BAJA, "Baja"),
    ]

    nombre = models.CharField(max_length=60, unique=True)
    prioridad = models.PositiveSmallIntegerField(
        choices=PRIORIDADES,
        default=PRIORIDAD_MEDIA,
        validators=[
            MinValueValidator(1, "La prioridad mínima es 1 (Alta)."),
            MaxValueValidator(3, "La prioridad máxima es 3 (Baja)."),
        ],
    )
    descripcion = models.TextField(blank=True)

    class Meta:
        verbose_name = "Categoría"
        verbose_name_plural = "Categorías"
        ordering = ["prioridad", "nombre"]

    def __str__(self):
        return f"{self.nombre} (prioridad {self.get_prioridad_display().lower()})"

    @property
    def color(self):
        """Color de Bootstrap para mostrar la prioridad."""
        return {1: "danger", 2: "warning", 3: "success"}.get(self.prioridad, "secondary")

    def get_absolute_url(self):
        return reverse("categorias:detalle", args=[self.pk])

    def clean(self):
        self.nombre = (self.nombre or "").strip()
        if not self.nombre:
            raise ValidationError({"nombre": "El nombre es obligatorio."})
