from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from canchas.forms import CanchaForm
from canchas.models import Cancha

from django.contrib.auth.decorators import login_required


@login_required
def cancha_lista(request):
    canchas = Cancha.objects.select_related("canchabasquet",
                                            "canchafutbol").all()
    return render(request, "canchas/lista.html", {"canchas": canchas})


@login_required
def cancha_detalle(request, pk):
    cancha = get_object_or_404(
        Cancha.objects.select_related("canchabasquet", "canchafutbol"),
        pk=pk,
    )
    return render(request, "canchas/detalle.html", {"cancha": cancha})


@login_required
def cancha_crear(request):
    if request.method == "POST":
        form = CanchaForm(request.POST)
        if form.is_valid():
            cancha = form.save()
            messages.success(
                request,
                f"Cancha '{cancha.nombre}' creada correctamente.",
            )
            return redirect("canchas:detalle", pk=cancha.pk)
        messages.error(
            request,
            "Por favor corregí los errores del formulario.",
        )
    else:
        form = CanchaForm()

    return render(
        request,
        "canchas/formulario.html",
        {
            "form": form,
            "titulo_pagina": "Nueva cancha",
            "texto_boton": "Guardar cancha",
        },
    )


@login_required
def cancha_editar(request, pk):
    cancha = get_object_or_404(
        Cancha.objects.select_related("canchabasquet", "canchafutbol"),
        pk=pk,
    )

    if request.method == "POST":
        form = CanchaForm(request.POST, instance=cancha)
        if form.is_valid():
            cancha_actualizada = form.save()
            messages.success(
                request,
                f"Cancha '{cancha_actualizada.nombre}'"
                " actualizada correctamente.",
            )
            return redirect("canchas:detalle", pk=cancha_actualizada.pk)
        messages.error(
            request,
            "Por favor corregí los errores del formulario.",
        )
    else:
        form = CanchaForm(instance=cancha)

    return render(
        request,
        "canchas/formulario.html",
        {
            "form": form,
            "cancha": cancha,
            "titulo_pagina": f"Editar cancha: {cancha.nombre}",
            "texto_boton": "Guardar cambios",
        },
    )


@login_required
def cancha_eliminar(request, pk):
    cancha = get_object_or_404(Cancha, pk=pk)

    if request.method == "POST":
        nombre_cancha = cancha.nombre
        cancha.delete()
        messages.success(
            request,
            f"Cancha '{nombre_cancha}' eliminada correctamente.",
        )
        return redirect("canchas:lista")

    return render(
        request,
        "canchas/confirmar_eliminar.html",
        {"cancha": cancha},
    )
