from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils import timezone


class Ticket(models.Model):
    """Pedido de ayuda: lo abre un usuario externo y lo resuelve un interno."""

    ABIERTO = "abierto"
    EN_CURSO = "en_curso"
    CERRADO = "cerrado"
    ESTADOS = [
        (ABIERTO, "Abierto"),
        (EN_CURSO, "En curso"),
        (CERRADO, "Cerrado"),
    ]
    # Orden fijo de los estados: solo se puede avanzar al siguiente.
    ORDEN_ESTADOS = [ABIERTO, EN_CURSO, CERRADO]

    usuario = models.ForeignKey(
        "usuarios.Usuario",
        on_delete=models.PROTECT,
        related_name="tickets",
        verbose_name="solicitante",
    )
    categoria = models.ForeignKey(
        "categorias.Categoria", on_delete=models.PROTECT, related_name="tickets"
    )
    asignado_a = models.ForeignKey(
        "usuarios.Usuario",
        on_delete=models.PROTECT,
        related_name="tickets_asignados",
        null=True,
        blank=True,
        verbose_name="asignado a",
    )
    asunto = models.CharField(max_length=120)
    descripcion = models.TextField()
    estado = models.CharField(max_length=10, choices=ESTADOS, default=ABIERTO)
    respuesta = models.TextField(blank=True, help_text="Solución que se informa al cerrar el ticket.")
    fecha = models.DateTimeField(default=timezone.now)
    fecha_asignacion = models.DateTimeField(null=True, blank=True)
    fecha_cierre = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Ticket"
        verbose_name_plural = "Tickets"
        ordering = ["-fecha"]

    def __str__(self):
        return f"#{self.pk} - {self.asunto}"

    def get_absolute_url(self):
        return reverse("tickets:detalle", args=[self.pk])

    def clean(self):
        errores = {}

        self.asunto = (self.asunto or "").strip()
        self.descripcion = (self.descripcion or "").strip()
        self.respuesta = (self.respuesta or "").strip()

        if not self.asunto:
            errores["asunto"] = "El asunto es obligatorio."
        if len(self.descripcion) < 10:
            errores["descripcion"] = "La descripción debe tener al menos 10 caracteres."

        # Solo un usuario interno puede tener tickets asignados.
        if self.asignado_a_id and not self.asignado_a.es_interno:
            errores["asignado_a"] = "Solo se puede asignar a un usuario interno."
        # Un ticket en curso o cerrado siempre tiene a alguien asignado.
        if self.estado != self.ABIERTO and not self.asignado_a_id:
            errores["asignado_a"] = "Un ticket en curso o cerrado tiene que estar asignado."

        # Un ticket cerrado siempre tiene que tener respuesta.
        if self.estado == self.CERRADO and not self.respuesta:
            errores["respuesta"] = "No se puede cerrar un ticket sin respuesta."

        # Fechas coherentes.
        if self.fecha and self.fecha > timezone.now() + timedelta(minutes=1):
            errores["fecha"] = "La fecha del ticket no puede ser futura."
        if self.fecha_asignacion and self.fecha and self.fecha_asignacion < self.fecha:
            errores["fecha_asignacion"] = "La fecha de asignación no puede ser anterior a la de apertura."
        if self.fecha_cierre and self.fecha and self.fecha_cierre < self.fecha:
            errores["fecha_cierre"] = "La fecha de cierre no puede ser anterior a la de apertura."

        if errores:
            raise ValidationError(errores)


class Comentario(models.Model):
    """Mensaje dentro de un ticket: lo escriben los internos o el solicitante."""

    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="comentarios")
    autor = models.ForeignKey("usuarios.Usuario", on_delete=models.PROTECT, related_name="comentarios")
    texto = models.TextField()
    fecha = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "Comentario"
        verbose_name_plural = "Comentarios"
        ordering = ["fecha"]

    def __str__(self):
        return f"Comentario de {self.autor.nombre} en {self.ticket}"

    def clean(self):
        self.texto = (self.texto or "").strip()
        if not self.texto:
            raise ValidationError({"texto": "El comentario no puede estar vacío."})


class Asignacion(models.Model):
    """Historial de asignaciones: cada vez que un ticket se asigna o se deriva
    a otra persona (y a otra área) queda un registro."""

    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="asignaciones")
    asignado = models.ForeignKey("usuarios.Usuario", on_delete=models.PROTECT, related_name="+")
    area = models.ForeignKey(
        "usuarios.Rol", on_delete=models.PROTECT, related_name="+",
        help_text="Área del asignado en ese momento.",
    )
    por = models.ForeignKey("usuarios.Usuario", on_delete=models.PROTECT, related_name="+", null=True, blank=True)
    fecha = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "Asignación"
        verbose_name_plural = "Asignaciones"
        ordering = ["fecha", "pk"]

    def __str__(self):
        return f"{self.ticket} → {self.asignado.nombre} ({self.area})"

    def clean(self):
        if self.asignado_id and not self.asignado.es_interno:
            raise ValidationError({"asignado": "Solo se puede asignar a un usuario interno."})
