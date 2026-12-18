from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from mesaayuda.permisos import perfil_requerido

from . import servicios
from .forms import AsignarForm, ComentarioForm, ResolverForm, TicketForm
from .models import Ticket


def _mostrar_errores(request, error):
    """Pasa los mensajes de un ValidationError al framework de messages."""
    for mensaje in error.messages:
        messages.error(request, mensaje)


def _plantilla(request, completa, modal):
    """Elige la plantilla: el modal (modal-tickets.js) manda el encabezado "X-Modal"."""
    return modal if request.headers.get("X-Modal") else completa


def _armar_hilo(comentarios, perfil):
    """Agrupa los comentarios como en un chat: un separador por día y, dentro del día,
    los mensajes seguidos de la misma persona en una sola tanda. Marca cuáles son míos."""
    hilo = []
    dia_anterior = None
    for comentario in comentarios:
        dia = timezone.localtime(comentario.fecha).date()
        if dia != dia_anterior:
            hilo.append({"dia": comentario.fecha})
            dia_anterior = dia
        ultimo = hilo[-1]
        if ultimo.get("autor") == comentario.autor:
            ultimo["mensajes"].append(comentario)
        else:
            hilo.append({"autor": comentario.autor, "mio": comentario.autor == perfil, "mensajes": [comentario]})
    return hilo


def _ticket_visible(request, pk):
    """Devuelve el ticket si el usuario puede verlo; si no, 404."""
    ticket = get_object_or_404(Ticket.objects.select_related("usuario", "categoria", "asignado_a__rol"), pk=pk)
    if not servicios.puede_ver(ticket, request.perfil):
        raise Http404("Ticket inexistente.")
    return ticket


@perfil_requerido
def listado(request):
    perfil = request.perfil
    tickets = servicios.tickets_visibles(perfil)

    estado = request.GET.get("estado", "")
    if estado in Ticket.ORDEN_ESTADOS:
        tickets = tickets.filter(estado=estado)

    asignacion = request.GET.get("asignacion", "") if perfil.es_interno else ""
    if asignacion == "mios":
        tickets = tickets.filter(asignado_a=perfil)
    elif asignacion == "mi_area":
        tickets = tickets.filter(asignado_a__rol=perfil.rol)
    elif asignacion == "sin_asignar":
        tickets = tickets.filter(asignado_a__isnull=True)

    return render(request, "tickets/listado.html", {
        "tickets": tickets,
        "estados": Ticket.ESTADOS,
        "estado_actual": estado,
        "asignacion_actual": asignacion,
    })


@perfil_requerido
def detalle(request, pk):
    ticket = _ticket_visible(request, pk)
    perfil = request.perfil
    abierto_o_en_curso = ticket.estado != Ticket.CERRADO
    contexto = {
        "ticket": ticket,
        "hilo": _armar_hilo(ticket.comentarios.select_related("autor__rol"), perfil),
        "asignaciones": ticket.asignaciones.select_related("asignado", "area", "por"),
        "form_comentario": ComentarioForm() if abierto_o_en_curso else None,
    }
    if perfil.es_interno and abierto_o_en_curso:
        contexto["form_asignar"] = AsignarForm(initial={"asignado": None if ticket.asignado_a_id else perfil.pk})
        if ticket.estado == Ticket.EN_CURSO:
            contexto["form_resolver"] = ResolverForm()
    return render(request, _plantilla(request, "tickets/detalle.html", "tickets/modal_detalle.html"), contexto)


@perfil_requerido
def alta(request):
    if request.perfil.es_interno:
        messages.error(request, "Los tickets los abren los usuarios externos.")
        return redirect("tickets:listado")

    if request.method == "POST":
        form = TicketForm(request.POST)
        if form.is_valid():
            try:
                ticket = servicios.crear_ticket(usuario=request.perfil, **form.cleaned_data)
            except ValidationError as error:
                _mostrar_errores(request, error)
            else:
                messages.success(request, f"Se abrió el ticket {ticket}. Te vamos a avisar acá cuando lo asignen y lo resuelvan.")
                return redirect(ticket)
    else:
        form = TicketForm()
    plantilla = _plantilla(request, "tickets/form.html", "tickets/modal_form.html")
    return render(request, plantilla, {"form": form, "titulo": "Nuevo ticket"})


@require_POST
@perfil_requerido
def comentar(request, pk):
    ticket = _ticket_visible(request, pk)
    form = ComentarioForm(request.POST)
    if not form.is_valid():
        messages.error(request, "El comentario no puede estar vacío.")
        return redirect(ticket)
    try:
        servicios.comentar(ticket, request.perfil, form.cleaned_data["texto"])
    except ValidationError as error:
        _mostrar_errores(request, error)
    else:
        messages.success(request, "Se agregó el comentario.")
    return redirect(ticket)


@require_POST
@perfil_requerido
def asignar(request, pk):
    ticket = _ticket_visible(request, pk)
    form = AsignarForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Elegí a quién asignar el ticket.")
        return redirect(ticket)
    try:
        servicios.asignar_ticket(ticket, form.cleaned_data["asignado"], por=request.perfil)
    except ValidationError as error:
        _mostrar_errores(request, error)
    else:
        messages.success(request, f"Ticket asignado a {ticket.asignado_a.nombre} ({ticket.asignado_a.rol}).")
    return redirect(ticket)


@require_POST
@perfil_requerido
def resolver(request, pk):
    ticket = _ticket_visible(request, pk)
    form = ResolverForm(request.POST)
    respuesta = form.cleaned_data["respuesta"] if form.is_valid() else ""
    try:
        servicios.resolver_ticket(ticket, respuesta, por=request.perfil)
    except ValidationError as error:
        _mostrar_errores(request, error)
    else:
        messages.success(request, "El ticket quedó resuelto y cerrado.")
    return redirect(ticket)
