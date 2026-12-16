from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render

from .forms import ElegirMovimientoForm, MovimientoForm
from .models import MovimientoStock
from .servicios import registrar_entrada, registrar_salida


def movimiento_lista(request):
    movimientos = MovimientoStock.objects.select_related("medicamento", "proveedor")
    return render(request, "movimientos/movimiento_lista.html", {"movimientos": movimientos})


def movimiento_detalle(request, pk):
    movimiento = get_object_or_404(MovimientoStock, pk=pk)
    return render(request, "movimientos/movimiento_detalle.html", {"movimiento": movimiento})


def movimiento_crear(request):
    # Paso 2 enviado: se valida y se registra con los servicios.
    if request.method == "POST":
        form = MovimientoForm(request.POST)
        if form.is_valid():
            datos = form.cleaned_data
            try:
                if datos["tipo"] == MovimientoStock.Tipo.ENTRADA:
                    movimiento = registrar_entrada(
                        datos["medicamento"], datos["cantidad"], datos["proveedor"]
                    )
                    messages.success(request, "Entrada registrada correctamente.")
                else:
                    movimiento, stock_bajo = registrar_salida(
                        datos["medicamento"], datos["cantidad"]
                    )
                    messages.success(request, "Salida registrada correctamente.")
                    if stock_bajo:
                        messages.warning(
                            request,
                            f"Atención: {movimiento.medicamento} quedó por debajo del stock mínimo.",
                        )
                return redirect("movimientos:detalle", pk=movimiento.pk)
            except ValidationError as error:
                form.add_error(None, error.messages)
        return render(request, "movimientos/movimiento_form.html", {"form": form})

    # Paso 1: elegir tipo y medicamento (se envía con GET al tocar "Continuar").
    eleccion = ElegirMovimientoForm(request.GET or None)
    if eleccion.is_valid():
        form = MovimientoForm(initial={
            "tipo": eleccion.cleaned_data["tipo"],
            "medicamento": eleccion.cleaned_data["medicamento"].pk,
        })
        return render(request, "movimientos/movimiento_form.html", {"form": form})

    return render(request, "movimientos/movimiento_elegir.html", {"form": eleccion})
