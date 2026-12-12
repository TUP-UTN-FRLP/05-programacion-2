"""Vistas de reservas (FBV). Las reglas viven en servicios.py y en el modelo."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.formats import number_format

from . import servicios
from .forms import FiltroReservasForm, ReservaForm
from .models import Reserva


def mostrar_errores(request, error):
    """Pasa cada mensaje de un ValidationError de las reglas a messages.error (D-09)."""
    for mensaje in error.messages:
        messages.error(request, mensaje)


@login_required
def listar_reservas(request):
    """Listado paginado con filtros validados por FiltroReservasForm."""
    reservas = Reserva.objects.select_related("huesped", "habitacion")
    form = FiltroReservasForm(request.GET)
    form.is_valid()  # los campos inválidos quedan fuera de cleaned_data
    datos = form.cleaned_data
    if datos.get("estado"):
        reservas = reservas.filter(estado=datos["estado"])
    if datos.get("habitacion"):
        reservas = reservas.filter(habitacion=datos["habitacion"])
    if datos.get("huesped"):
        reservas = reservas.filter(huesped=datos["huesped"])
    if datos.get("q"):
        reservas = reservas.filter(
            Q(huesped__nombre__icontains=datos["q"]) | Q(huesped__documento__icontains=datos["q"])
        )
    page_obj = Paginator(reservas, 10).get_page(request.GET.get("page"))
    filtrando = any(datos.get(campo) for campo in ("estado", "habitacion", "huesped", "q"))
    return render(request, "reservas/listar_reservas.html", {
        "page_obj": page_obj,
        "form": form,
        "huesped_filtrado": datos.get("huesped"),
        "filtrando": filtrando,
    })


@login_required
def crear_reserva(request):
    """Alta de reserva: el form valida campos y el servicio aplica las reglas."""
    if request.method == "POST":
        form = ReservaForm(request.POST)
        if form.is_valid():
            datos = form.cleaned_data
            try:
                reserva = servicios.crear_reserva(
                    huesped=datos["huesped"], habitacion=datos["habitacion"],
                    ingreso=datos["ingreso"], egreso=datos["egreso"],
                    personas=datos["personas"],
                )
                total = number_format(reserva.total, 2, use_l10n=True, force_grouping=True)
                messages.success(
                    request, f"Listo, la reserva #{reserva.pk} quedó confirmada. Total: $ {total}."
                )
                return redirect(reserva)
            except ValidationError as error:
                mostrar_errores(request, error)
    else:
        initial = {}
        for campo in ("huesped", "habitacion"):
            if request.GET.get(campo):
                initial[campo] = request.GET[campo]
        form = ReservaForm(initial=initial)
    return render(request, "formulario.html", {
        "titulo": "Nueva reserva",
        "form": form,
        "texto_boton": "Confirmar reserva",
        "url_volver": reverse("reservas:listar_reservas"),
    })


@login_required
def detalle_reserva(request, pk):
    """Muestra una reserva."""
    reserva = get_object_or_404(Reserva.objects.select_related("huesped", "habitacion"), pk=pk)
    return render(request, "reservas/detalle_reserva.html", {"reserva": reserva})


@login_required
def cancelar_reserva(request, pk):
    """Cancela una reserva (cambio de estado) tras confirmar por GET y ejecutar por POST."""
    reserva = get_object_or_404(Reserva, pk=pk)
    if not reserva.puede_cancelarse:
        messages.info(request, f"La reserva #{reserva.pk} ya estaba cancelada o ya terminó.")
        return redirect(reserva)
    if request.method == "POST":
        try:
            reserva.cancelar()
            messages.success(request, f"La reserva #{reserva.pk} quedó cancelada.")
        except ValidationError as error:
            mostrar_errores(request, error)
        return redirect(reserva)
    return render(request, "confirmar_accion.html", {
        "titulo": f"¿Cancelar la reserva #{reserva.pk}?",
        "objeto": reserva,
        "mensaje": "Queda en el historial como cancelada y libera las fechas.",
        "texto_boton": "Cancelar reserva",
        "url_volver": reserva.get_absolute_url(),
    })
