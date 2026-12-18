from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render

from .forms import VentaForm
from .models import Venta
from .servicios import eliminar_venta, modificar_venta, registrar_venta


def inicio(request):
    return render(request, "inicio.html")


def venta_lista(request):
    ventas = Venta.objects.select_related("cliente", "producto")
    total = sum(v.subtotal() for v in ventas)
    return render(request, "ventas/listar.html", {"ventas": ventas, "total": total})


def venta_detalle(request, pk):
    venta = get_object_or_404(Venta, pk=pk)
    return render(request, "ventas/detalle.html", {"venta": venta})


def venta_crear(request):
    form = VentaForm(request.POST or None)
    if form.is_valid():
        try:
            venta = registrar_venta(**form.cleaned_data)
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(request, "Venta registrada.")
            return redirect("ventas:detalle", pk=venta.pk)
    return render(request, "ventas/form.html", {"form": form, "titulo": "Registrar venta"})


def venta_editar(request, pk):
    venta = get_object_or_404(Venta, pk=pk)
    form = VentaForm(request.POST or None, instance=venta)
    if form.is_valid():
        try:
            venta = modificar_venta(venta, **form.cleaned_data)
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(request, "Venta actualizada.")
            return redirect("ventas:detalle", pk=venta.pk)
    return render(request, "ventas/form.html", {"form": form, "titulo": "Editar venta"})


def venta_borrar(request, pk):
    venta = get_object_or_404(Venta, pk=pk)
    if request.method == "POST":
        eliminar_venta(venta)
        messages.success(request, "Venta eliminada. El stock fue devuelto.")
        return redirect("ventas:listar")
    return render(request, "ventas/confirmar_borrar.html", {"venta": venta})
