from tickets.models import Ticket


def perfil(request):
    """Deja disponibles en todas las plantillas el perfil del usuario que ingresó
    y la cantidad de avisos que muestra la campanita del menú.

    - Soporte: tickets sin asignar.
    - Usuario externo: sus tickets que todavía no se cerraron.
    """
    if not request.user.is_authenticated:
        return {"perfil": None}
    perfil = getattr(request.user, "usuario", None)
    if perfil is None:
        return {"perfil": None}

    if perfil.es_interno:
        avisos = Ticket.objects.filter(asignado_a__isnull=True).count()
        avisos_texto = "Tickets sin asignar"
    else:
        avisos = Ticket.objects.filter(usuario=perfil).exclude(estado=Ticket.CERRADO).count()
        avisos_texto = "Tus tickets pendientes"
    return {"perfil": perfil, "avisos": avisos, "avisos_texto": avisos_texto}
