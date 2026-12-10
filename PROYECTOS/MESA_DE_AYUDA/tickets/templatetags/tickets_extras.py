from django import template

from tickets.models import Ticket

register = template.Library()

# Ícono de Bootstrap Icons y nombre del grupo para cada estado.
ESTADOS = {
    Ticket.ABIERTO: ("bi-envelope-open", "Abiertos"),
    Ticket.EN_CURSO: ("bi-tools", "En curso"),
    Ticket.CERRADO: ("bi-check-lg", "Cerrados"),
}


@register.filter
def por_estado(tickets):
    """Agrupa los tickets en Abiertos, En curso y Cerrados (en ese orden), sin grupos vacíos.
    Dentro de cada grupo se respeta el orden que ya traían (los más nuevos primero)."""
    grupos = []
    for estado in Ticket.ORDEN_ESTADOS:
        lista = [t for t in tickets if t.estado == estado]
        if lista:
            icono, nombre = ESTADOS[estado]
            grupos.append({"estado": estado, "nombre": nombre, "icono": icono, "tickets": lista})
    return grupos


@register.filter
def icono_estado(estado):
    """Ícono de Bootstrap Icons que corresponde al estado."""
    return ESTADOS.get(estado, ("bi-circle", ""))[0]
