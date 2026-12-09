from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from canchas.models import Cancha
from reservas.forms import (
    ConfiguracionHorarioForm,
    ReservaForm,
    ReservaPublicaForm,
)
from reservas.models import ConfiguracionHorario, Reserva


@login_required
def reserva_lista(request):
    reservas = Reserva.objects.select_related(
        "cliente",
        "cancha",
        "cancha__canchabasquet",
        "cancha__canchafutbol",
    ).all()
    config_horario = ConfiguracionHorario.obtener_activa()
    return render(
        request,
        "reservas/lista.html",
        {
            "reservas": reservas,
            "config_horario": config_horario,
        },
    )


@login_required
def configurar_horarios(request):
    config = ConfiguracionHorario.obtener_activa()

    if request.method == "POST":
        form = ConfiguracionHorarioForm(request.POST, instance=config)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                "Configuración de horarios actualizada correctamente.",
            )
            return redirect("reservas:horarios")
        messages.error(
            request,
            "Por favor corregí los errores en la configuración horaria.",
        )
    else:
        form = ConfiguracionHorarioForm(instance=config)

    return render(
        request,
        "reservas/horarios.html",
        {
            "form": form,
            "config_horario": config,
        },
    )


@login_required
def reserva_detalle(request, pk):
    reserva = get_object_or_404(
        Reserva.objects.select_related(
            "cliente",
            "cancha",
            "cancha__canchabasquet",
            "cancha__canchafutbol",
        ),
        pk=pk,
    )
    return render(request, "reservas/detalle.html", {"reserva": reserva})


@login_required
def reserva_crear(request):
    if request.method == "POST":
        form = ReservaForm(request.POST)
        if form.is_valid():
            reserva = form.save()
            messages.success(
                request,
                f"Reserva para '{reserva.cancha.nombre}' creada "
                "correctamente.",
            )
            return redirect("reservas:detalle", pk=reserva.pk)
        messages.error(
            request,
            "Por favor corregí los errores del formulario.",
        )
    else:
        form = ReservaForm()

    return render(
        request,
        "reservas/formulario.html",
        {
            "form": form,
            "titulo_pagina": "Nueva reserva",
            "texto_boton": "Guardar reserva",
        },
    )


@login_required
def reserva_editar(request, pk):
    reserva = get_object_or_404(
        Reserva.objects.select_related("cliente", "cancha"),
        pk=pk,
    )

    if request.method == "POST":
        form = ReservaForm(request.POST, instance=reserva)
        if form.is_valid():
            reserva_actualizada = form.save()
            messages.success(
                request,
                f"Reserva #{reserva_actualizada.pk} actualizada "
                "correctamente.",
            )
            return redirect("reservas:detalle", pk=reserva_actualizada.pk)
        messages.error(
            request,
            "Por favor corregí los errores del formulario.",
        )
    else:
        form = ReservaForm(instance=reserva)

    return render(
        request,
        "reservas/formulario.html",
        {
            "form": form,
            "reserva": reserva,
            "titulo_pagina": f"Editar reserva #{reserva.pk}",
            "texto_boton": "Guardar cambios",
        },
    )


@login_required
def reserva_eliminar(request, pk):
    reserva = get_object_or_404(
        Reserva.objects.select_related("cliente", "cancha"),
        pk=pk,
    )

    if request.method == "POST":
        reserva_id = reserva.pk
        reserva.delete()
        messages.success(
            request,
            f"Reserva #{reserva_id} eliminada correctamente.",
        )
        return redirect("reservas:lista")

    return render(
        request,
        "reservas/confirmar_eliminar.html",
        {"reserva": reserva},
    )


def reserva_publica(request):
    canchas_disponibles = Cancha.objects.select_related(
        "canchabasquet",
        "canchafutbol",
    ).filter(estado=True)
    config_horario = ConfiguracionHorario.obtener_activa()

    reserva_confirmada = None

    if request.method == "POST":
        form = ReservaPublicaForm(request.POST)
        if form.is_valid():
            reserva_confirmada = form.guardar_reserva()
            messages.success(
                request,
                "¡Tu reserva fue registrada correctamente!",
            )
            form = ReservaPublicaForm()
        else:
            messages.error(
                request,
                "No pudimos confirmar la reserva. Revisá los datos "
                "ingresados.",
            )
    else:
        form = ReservaPublicaForm()

    return render(
        request,
        "reservas/publica.html",
        {
            "form": form,
            "canchas_disponibles": canchas_disponibles,
            "reserva_confirmada": reserva_confirmada,
            "config_horario": config_horario,
        },
    )
