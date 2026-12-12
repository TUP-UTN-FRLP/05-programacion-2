from datetime import timedelta

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone

from habitaciones.models import Habitacion
from huespedes.models import Huesped


class Reserva(models.Model):
    """Operación que une a un huésped con una habitación entre dos fechas."""

    CONFIRMADA = "confirmada"
    CANCELADA = "cancelada"
    ESTADOS = [
        (CONFIRMADA, "Confirmada"),
        (CANCELADA, "Cancelada"),
    ]
    ESTADIA_MAXIMA_NOCHES = 30      # RV-09: tope de una estadía
    ANTICIPACION_MAXIMA_DIAS = 365  # RV-09: hasta cuánto antes se puede reservar

    huesped = models.ForeignKey(
        Huesped, on_delete=models.PROTECT, related_name="reservas", verbose_name="huésped"
    )
    habitacion = models.ForeignKey(
        Habitacion, on_delete=models.PROTECT, related_name="reservas", verbose_name="habitación"
    )
    ingreso = models.DateField()
    egreso = models.DateField()
    personas = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)])
    total = models.DecimalField(max_digits=12, decimal_places=2, editable=False)
    estado = models.CharField(max_length=12, choices=ESTADOS, default=CONFIRMADA)
    creada = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "reserva"
        verbose_name_plural = "reservas"
        ordering = ["-ingreso"]

    def __str__(self):
        return (
            f"{self.huesped.nombre} · Habitación {self.habitacion.numero} · "
            f"{self.ingreso:%d/%m/%Y} al {self.egreso:%d/%m/%Y}"
        )

    def clean(self):
        """Valida lo que la reserva puede saber de sí misma (RN-01, RV-07, RV-09, D-05)."""
        errores = {}
        if self.ingreso and self.egreso and self.egreso <= self.ingreso:
            errores["egreso"] = "El egreso tiene que ser posterior al ingreso."
        elif (
            self.ingreso and self.egreso
            and (self.egreso - self.ingreso).days > self.ESTADIA_MAXIMA_NOCHES
        ):
            errores["egreso"] = f"La estadía máxima es de {self.ESTADIA_MAXIMA_NOCHES} noches."
        if self.pk is None:  # solo al crear: una reserva vieja sigue siendo válida
            hoy = timezone.localdate()
            if self.ingreso and self.ingreso < hoy:
                errores["ingreso"] = "La fecha de ingreso no puede estar en el pasado."
            elif self.ingreso and self.ingreso > hoy + timedelta(days=self.ANTICIPACION_MAXIMA_DIAS):
                errores["ingreso"] = "Se puede reservar con hasta un año de anticipación."
            if self.huesped_id and not self.huesped.activo:
                errores["huesped"] = "El huésped está dado de baja: reactivalo para reservar."
            if self.habitacion_id and not self.habitacion.activo:
                errores["habitacion"] = "La habitación está dada de baja: reactivala para reservar."
        if errores:
            raise ValidationError(errores)

    @property
    def noches(self):
        """Cantidad de noches de la estadía."""
        return (self.egreso - self.ingreso).days

    @property
    def etapa(self):
        """Etapa calculada a partir de las fechas (no se guarda)."""
        if self.estado == self.CANCELADA:
            return "Cancelada"
        hoy = timezone.localdate()
        if hoy < self.ingreso:
            return "Próxima"
        if hoy < self.egreso:
            return "En curso"
        return "Finalizada"

    @property
    def puede_cancelarse(self):
        """True si está confirmada y todavía no terminó."""
        return self.estado == self.CONFIRMADA and timezone.localdate() < self.egreso

    def cancelar(self):
        """Baja lógica: pasa el estado a cancelada y conserva el historial."""
        if not self.puede_cancelarse:
            raise ValidationError("Esta reserva ya está cancelada o ya terminó.")
        self.estado = self.CANCELADA
        self.save()

    def get_absolute_url(self):
        return reverse("reservas:detalle_reserva", args=[self.pk])
