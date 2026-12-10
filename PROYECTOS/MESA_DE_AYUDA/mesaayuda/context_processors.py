from tickets.models import Ticket


def _base(request):
    """Las pantallas de alta, edición, detalle y baja se pueden pedir desde el modal
    (js/modal-tickets.js manda el encabezado "X-Modal"): en ese caso se dibujan con base_modal.html."""
    es_modal = bool(request.headers.get("X-Modal"))
    return {"es_modal": es_modal, "base_plantilla": "base_modal.html" if es_modal else "base.html"}


def perfil(request):
    """Deja disponibles en todas las plantillas el perfil del usuario que ingresó
    y la cantidad de avisos que muestra la campanita del menú.

    - Soporte: tickets sin asignar.
    - Usuario externo: sus tickets que todavía no se cerraron.
    """
    base = _base(request)
    if not request.user.is_authenticated:
        return {"perfil": None, **base}
    perfil = getattr(request.user, "usuario", None)
    if perfil is None:
        return {"perfil": None, **base}

    if perfil.es_interno:
        avisos = Ticket.objects.filter(asignado_a__isnull=True).count()
        avisos_texto = "Tickets sin asignar"
    else:
        avisos = Ticket.objects.filter(usuario=perfil).exclude(estado=Ticket.CERRADO).count()
        avisos_texto = "Tus tickets pendientes"
    return {"perfil": perfil, "avisos": avisos, "avisos_texto": avisos_texto, **base}
