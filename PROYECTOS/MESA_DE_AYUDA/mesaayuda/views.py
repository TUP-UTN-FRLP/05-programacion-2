from django.shortcuts import render

from tickets import servicios
from tickets.models import Ticket

from .permisos import perfil_requerido


@perfil_requerido
def inicio(request):
    perfil = request.perfil
    tickets = servicios.tickets_visibles(perfil)
    contexto = {
        "abiertos": tickets.filter(estado=Ticket.ABIERTO).count(),
        "en_curso": tickets.filter(estado=Ticket.EN_CURSO).count(),
        "cerrados": tickets.filter(estado=Ticket.CERRADO).count(),
        "ultimos": tickets[:5],
    }
    if perfil.es_interno:
        contexto["sin_asignar"] = tickets.filter(asignado_a__isnull=True).count()
        contexto["mis_asignados"] = tickets.filter(asignado_a=perfil, estado=Ticket.EN_CURSO).count()
    return render(request, "inicio.html", contexto)
