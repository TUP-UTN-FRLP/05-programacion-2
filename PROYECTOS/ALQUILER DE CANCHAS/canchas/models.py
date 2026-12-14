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

    imagen_url_legacy = models.URLField(
        'URL de imagen anterior',
        blank=True,
        help_text='Se conserva para no perder fotografías registradas anteriormente.',
    )

    imagen = models.ImageField(
        'Fotografía de la cancha',
        upload_to='canchas/',
        blank=True,
    )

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
        imagen_anterior = None
        if self.pk:
            imagen_anterior = Cancha.objects.filter(pk=self.pk).values_list(
                "imagen", flat=True
            ).first()
        self.full_clean()
        super().save(*args, **kwargs)
        imagen_actual = self.imagen.name if self.imagen else ""
        if imagen_anterior and imagen_anterior != imagen_actual:
            self._meta.get_field("imagen").storage.delete(imagen_anterior)

    def __str__(self):
        return f"{self.nombre} ({self.tipo})"


class Reserva(models.Model):
    class Estado(models.TextChoices):
        PENDIENTE = "Pendiente", "Pendiente"
        CONFIRMADA = "Confirmada", "Confirmada"
        CANCELADA = "Cancelada", "Cancelada"

    id_reserva = models.AutoField(primary_key=True)

    cancha = models.ForeignKey(
        "canchas.Cancha",
        on_delete=models.PROTECT,
        related_name="reservas",
        db_column="cancha",
    )

    usuario = models.ForeignKey(
        "usuarios.Usuario",
        on_delete=models.CASCADE,
        related_name="reservas",
        null=True,
        blank=True,
    )

    cliente = models.CharField(max_length=100)
    fecha = models.DateField()
    hora_inicio = models.TimeField()
    hora_fin = models.TimeField()
    estado = models.CharField(
        max_length=20,
        choices=Estado.choices,
        default=Estado.PENDIENTE,
    )

    class Meta:
        db_table = "reservas"
        ordering = ["-fecha", "hora_inicio"]

    def clean(self):
        super().clean()

        # Si el formulario ya rechazó un valor de cancha, fecha u horario, no
        # hay datos suficientes para buscar solapamientos.
        if not all((self.cancha_id, self.fecha, self.hora_inicio, self.hora_fin)):
            return

        if self.hora_inicio >= self.hora_fin:
            raise ValidationError("La hora de inicio debe ser anterior a la hora de fin.")

        reservas_conflictivas = Reserva.objects.filter(
            cancha=self.cancha,
            fecha=self.fecha,
            estado__in=[self.Estado.PENDIENTE, self.Estado.CONFIRMADA],
        ).exclude(id_reserva=self.pk)

        for reserva in reservas_conflictivas:
            if (
                (self.hora_inicio >= reserva.hora_inicio and self.hora_inicio < reserva.hora_fin)
                or (self.hora_fin > reserva.hora_inicio and self.hora_fin <= reserva.hora_fin)
                or (self.hora_inicio <= reserva.hora_inicio and self.hora_fin >= reserva.hora_fin)
            ):
                raise ValidationError("La cancha ya está reservada en ese horario.")

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Reserva {self.id_reserva} - {self.cancha} - {self.fecha} {self.hora_inicio}-{self.hora_fin}"
