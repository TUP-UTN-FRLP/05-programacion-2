from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse

from .validaciones import validar_documento


class Huesped(models.Model):
    """Persona que se aloja en el hostel; se identifica por su documento."""

    nombre = models.CharField("nombre y apellido", max_length=100)
    documento = models.CharField(
        max_length=15,
        unique=True,
        validators=[validar_documento],
        help_text="DNI o pasaporte, sin puntos ni espacios",
    )
    pais = models.CharField("país", max_length=60)
    email = models.EmailField(blank=True)
    activo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "huésped"
        verbose_name_plural = "huéspedes"
        ordering = ["nombre"]

    def __str__(self):
        return f"{self.nombre} ({self.documento})"

    def clean(self):
        """Rechaza textos de solo espacios y normaliza nombre y documento."""
        errores = {}
        # El "obligatorio" lo informa Django; acá solo el caso "solo espacios".
        if self.nombre and not self.nombre.strip():
            errores["nombre"] = "Escribí el nombre y apellido."
        if self.pais and not self.pais.strip():
            errores["pais"] = "Indicá el país."
        if errores:
            raise ValidationError(errores)
        self.nombre = (self.nombre or "").strip()
        self.pais = (self.pais or "").strip()
        self.documento = (self.documento or "").upper()

    def get_absolute_url(self):
        """URL del detalle del huésped."""
        return reverse("huespedes:detalle_huesped", args=[self.pk])

    def dar_de_baja(self):
        """Baja lógica: el huésped se conserva con su historial."""
        self.activo = False
        self.save()

    def reactivar(self):
        """Vuelve a dejar activo al huésped."""
        self.activo = True
        self.save()
