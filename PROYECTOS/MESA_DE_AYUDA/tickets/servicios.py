"""Capa de servicios: reglas de negocio de la mesa de ayuda.

Las vistas no deciden nada: llaman a estas funciones y muestran el
resultado. Si algo no se puede hacer se lanza ``ValidationError``.

Reglas de negocio (consigna del proyecto):
1. Los estados tienen un orden fijo: abierto -> en curso -> cerrado.
   No se puede saltear un estado ni volver atrás.
2. No se cierra un ticket sin respuesta.

Permisos (extra, por el ingreso con usuario y clave):
- Los tickets los abren los usuarios externos, siempre a su nombre.
- Solo los internos (de cualquier área) asignan, derivan y resuelven tickets.
  Cada asignación o derivación queda registrada en el historial (Asignacion).
- Comentan los internos y el solicitante del ticket.
- Un usuario externo solo ve sus propios tickets.
"""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import Asignacion, Comentario, Ticket


# ---------------------------------------------------------------- permisos
def puede_ver(ticket, usuario):
    return usuario.es_interno or ticket.usuario_id == usuario.pk


def tickets_visibles(usuario):
    """Tickets que puede ver el usuario: todos si es interno, los propios si es externo."""
    tickets = Ticket.objects.select_related("usuario", "categoria", "asignado_a", "asignado_a__rol")
    if usuario.es_interno:
        return tickets
    return tickets.filter(usuario=usuario)


def _exigir_interno(usuario, accion):
    if not usuario.es_interno:
        raise ValidationError(f"Solo el personal de soporte puede {accion}.")


# ------------------------------------------------------- reglas de negocio
@transaction.atomic
def cambiar_estado(ticket, nuevo_estado):
    """Cambia el estado respetando el orden fijo y la regla de cierre."""
    estados = Ticket.ORDEN_ESTADOS
    if nuevo_estado not in estados:
        raise ValidationError(f"Estado inexistente: {nuevo_estado}.")

    actual = estados.index(ticket.estado)
    destino = estados.index(nuevo_estado)
    if destino != actual + 1:
        raise ValidationError(
            f"No se puede pasar de '{ticket.get_estado_display()}' a "
            f"'{dict(Ticket.ESTADOS)[nuevo_estado]}'. "
            "Los estados siguen el orden abierto → en curso → cerrado."
        )

    if nuevo_estado == Ticket.CERRADO:
        if not ticket.respuesta.strip():
            raise ValidationError("No se puede cerrar un ticket sin respuesta.")
        ticket.fecha_cierre = timezone.now()

    ticket.estado = nuevo_estado
    ticket.full_clean()
    ticket.save()
    return ticket


# ---------------------------------------------------------------- acciones
@transaction.atomic
def crear_ticket(usuario, categoria, asunto, descripcion):
    """El usuario externo abre un ticket a su nombre. Arranca 'abierto' y sin asignar."""
    if usuario.es_interno:
        raise ValidationError("Los tickets los abren los usuarios externos.")

    ticket = Ticket(
        usuario=usuario,
        categoria=categoria,
        asunto=asunto,
        descripcion=descripcion,
        estado=Ticket.ABIERTO,
    )
    ticket.full_clean()
    ticket.save()
    return ticket


@transaction.atomic
def asignar_ticket(ticket, asignado, por):
    """Un interno asigna el ticket a sí mismo o lo deriva a otra persona,
    de su área o de otra.

    Si el ticket estaba abierto pasa a 'en curso'. Si ya estaba en curso,
    se deriva. Cada paso queda en el historial de asignaciones.
    """
    _exigir_interno(por, "asignar tickets")
    if ticket.estado == Ticket.CERRADO:
        raise ValidationError("El ticket está cerrado; no se puede derivar.")
    if not asignado.es_interno:
        raise ValidationError("Solo se puede asignar a un usuario interno.")
    if ticket.asignado_a_id == asignado.pk:
        raise ValidationError(f"El ticket ya está asignado a {asignado.nombre}.")

    ahora = timezone.now()
    ticket.asignado_a = asignado
    ticket.fecha_asignacion = ahora
    if ticket.estado == Ticket.ABIERTO:
        cambiar_estado(ticket, Ticket.EN_CURSO)
    else:
        ticket.full_clean()
        ticket.save()

    asignacion = Asignacion(ticket=ticket, asignado=asignado, area=asignado.rol, por=por, fecha=ahora)
    asignacion.full_clean()
    asignacion.save()
    return ticket


@transaction.atomic
def resolver_ticket(ticket, respuesta, por):
    """Un interno informa la solución y cierra el ticket."""
    _exigir_interno(por, "resolver tickets")
    respuesta = (respuesta or "").strip()
    if not respuesta:
        raise ValidationError("No se puede cerrar un ticket sin respuesta.")

    ticket.respuesta = respuesta
    return cambiar_estado(ticket, Ticket.CERRADO)


@transaction.atomic
def comentar(ticket, autor, texto):
    """Agrega un comentario. Comentan los internos y el solicitante del ticket."""
    if ticket.estado == Ticket.CERRADO:
        raise ValidationError("El ticket está cerrado; ya no admite comentarios.")
    if not puede_ver(ticket, autor):
        raise ValidationError("No podés comentar en un ticket que no es tuyo.")

    comentario = Comentario(ticket=ticket, autor=autor, texto=texto)
    comentario.full_clean()
    comentario.save()
    return comentario
