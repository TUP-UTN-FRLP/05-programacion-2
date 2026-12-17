from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from clientes.forms import ClienteForm
from clientes.models import Cliente
from django.db.models import Count


@login_required
def cliente_lista(request):
    clientes = Cliente.objects.annotate(cantidad_reservas=Count("reservas"))
    return render(request, "clientes/lista.html", {"clientes": clientes})


@login_required
def cliente_detalle(request, pk):
    cliente = get_object_or_404(Cliente, pk=pk)
    return render(request, "clientes/detalle.html", {"cliente": cliente})


@login_required
def cliente_crear(request):
    if request.method == "POST":
        form = ClienteForm(request.POST)
        if form.is_valid():
            cliente = form.save()
            messages.success(
                request,
                f"Cliente '{cliente.nombre}' creado correctamente.")
            return redirect("clientes:detalle", pk=cliente.pk)
        messages.error(
            request,
            "Por favor corregí los errores del formulario.")
    else:
        form = ClienteForm()

    return render(
        request,
        "clientes/formulario.html",
        {
            "form": form,
            "titulo_pagina": "Nuevo cliente",
            "texto_boton": "Guardar cliente",
        },
    )


@login_required
def cliente_editar(request, pk):
    cliente = get_object_or_404(Cliente, pk=pk)

    if request.method == "POST":
        form = ClienteForm(request.POST, instance=cliente)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                f"Cliente '{cliente.nombre}' actualizado correctamente."
                )
            return redirect("clientes:detalle", pk=cliente.pk)
        messages.error(
            request,
            "Por favor corregí los errores del formulario."
            )
    else:
        form = ClienteForm(instance=cliente)

    return render(
        request,
        "clientes/formulario.html",
        {
            "form": form,
            "cliente": cliente,
            "titulo_pagina": f"Editar cliente: {cliente.nombre}",
            "texto_boton": "Guardar cambios",
        },
    )


@login_required
def cliente_eliminar(request, pk):
    cliente = get_object_or_404(Cliente, pk=pk)
    hoy = timezone.localdate()

    reservas_activas = cliente.reservas.filter(fecha__gte=hoy).select_related(
        "cancha"
    ).order_by("fecha", "hora_inicio")
    reservas_historicas = cliente.reservas.filter(
        fecha__lt=hoy
        ).select_related(
        "cancha"
    ).order_by("-fecha", "-hora_inicio")

    cantidad_activas = reservas_activas.count()
    cantidad_historicas = reservas_historicas.count()

    if request.method == "POST":
        nombre_cliente = cliente.nombre
        with transaction.atomic():
            reservas_activas.delete()
            cliente.delete()

        messages.success(
            request,
            f"Cliente '{nombre_cliente}' eliminado. Se eliminaron "
            f"{cantidad_activas} reserva(s) activa(s) y se conservaron "
            f"{cantidad_historicas} reserva(s) histórica(s).",
        )
        return redirect("clientes:lista")

    return render(
        request,
        "clientes/confirmar_eliminar.html",
        {
            "cliente": cliente,
            "reservas_activas": reservas_activas,
            "reservas_historicas": reservas_historicas,
            "cantidad_activas": cantidad_activas,
            "cantidad_historicas": cantidad_historicas,
            "cantidad_reservas": cantidad_activas + cantidad_historicas,
        },
    )
